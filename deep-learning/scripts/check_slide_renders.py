"""Run the full Spring 2026 slide gate on an isolated local Pages build."""

import hashlib
import json
import re
import subprocess
import sys
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class LocalAssets(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)

    def send_head(self):
        path = unquote(urlsplit(self.path).path)
        source = Path(self.translate_path(self.path)).resolve()
        if (
            self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
            or not path.startswith(("/assets/", "/deep-learning/"))
            or ".." in path.split("/")
            or not source.is_relative_to(Path(self.directory))
        ):
            self.send_error(404)
            return None
        return super().send_head()


def check_payloads(build, root=ROOT):
    from source_page_payloads import encode
    from source_reader import load_source_translation

    for name in (
        "source-reader.js",
        "source-reader.css",
        "slide-content.js",
        "vazirmatn-slide.woff2",
    ):
        if (root / "assets" / name).read_bytes() != (
            build / "assets" / name
        ).read_bytes():
            raise ValueError(f"Stale reader asset {name}")
    term = "spring-2026"
    for record in json.loads(
        (root / "data/metadata/spring-2026-slide-identity.json").read_text()
    )["records"]:
        session = record["session_id"]
        current = load_source_translation(session, root=root, term_id=term)
        path = build / "source-pages" / term / session / "manifest.json"
        manifest = json.loads(path.read_text())
        for page, entry in zip(current["pages"], manifest["pages"], strict=True):
            expected = encode(
                dict(
                    schema_version=1,
                    term_id=term,
                    session_id=session,
                    source_sha256=current["source"]["sha256"],
                    page=page,
                )
            )
            if hashlib.sha256(expected).hexdigest() != entry["sha256"]:
                raise ValueError(f"Stale page data in {session}/{page['number']}")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument(
        "--artifact", type=Path, required=True, help="Built deep-learning directory"
    )
    cli.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Fresh directory outside the checkout",
    )
    cli.add_argument("--viewport", default="1920x1080")
    cli.add_argument(
        "--channel", help="Optional installed browser channel, e.g. chrome"
    )
    cli.add_argument(
        "--no-retry",
        action="store_true",
        help="Keep the first attempt as the only evidence",
    )
    cli.add_argument(
        "--only", help="Comma-separated global slide numbers for a separate retry run"
    )
    cli.add_argument(
        "--decisions", type=Path, help="Prior decisions exported by the review viewer"
    )
    args = cli.parse_args()
    build = args.artifact.resolve()
    dest = args.output.resolve()
    if (
        build.name != "deep-learning"
        or not (build / "terms/spring-2026/s01/slides/index.html").is_file()
    ):
        cli.error("Expected the built deep-learning directory")
    if (
        dest.is_relative_to(ROOT.parent)
        or dest.is_relative_to(build.parent)
        or dest.exists()
    ):
        cli.error("Use a fresh output path outside the checkout and Pages directory")
    if not re.fullmatch(r"[1-9]\d{2,3}x[1-9]\d{2,3}", args.viewport):
        cli.error("Expected width x height, e.g. 1920x1080")
    width, height = args.viewport.split("x")
    if int(width) < 1024 or int(height) < 600:
        cli.error("This gate requires the two-panel desktop view")
    check_payloads(build)
    inventory = dest / "inventory"
    subprocess.run(
        [
            sys.executable,
            ROOT / "scripts/inventory_spring_2026.py",
            "--artifact",
            build,
            "--output",
            inventory,
        ],
        check=True,
    )
    for line in (inventory / "pages.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["artifact_page_pdf_status"] != (
            "hash_match"
            if row["page_pdf_policy"] == "individual_pdf"
            else "full_pdf_manifest_fallback"
        ):
            raise RuntimeError(
                f"Invalid source artifact {row['session']}/{row['page']}"
            )
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(LocalAssets, directory=str(build.parent))
    ) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            cmd = [
                "node",
                ROOT / "browser-tests/audit-render.cjs",
                "--url",
                f"http://127.0.0.1:{server.server_port}",
                "--inventory",
                inventory / "pages.jsonl",
                "--out",
                dest / "rendered",
                "--width",
                width,
                "--height",
                height,
                "--save",
                "pairs",
            ]
            if args.channel:
                cmd += ["--channel", args.channel]
            if args.only:
                cmd += ["--only", args.only]
            result = subprocess.run(cmd)
            retry = None
            if (
                result.returncode == 1
                and (dest / "rendered/summary.json").is_file()
                and not args.no_retry
            ):
                rows = (
                    json.loads(s)
                    for s in (dest / "rendered/pages.jsonl").read_text().splitlines()
                )
                failed = [str(row["id"]) for row in rows if row["errors"]]
                if failed:
                    retry = dest / "retry"
                    cmd[cmd.index("--out") + 1] = retry
                    if "--only" in cmd:
                        cmd = cmd[: cmd.index("--only")]
                    second = subprocess.run(cmd + ["--only", ",".join(failed)])
                    if (
                        second.returncode not in (0, 1, 2)
                        or not (retry / "summary.json").is_file()
                    ):
                        return 1
        finally:
            server.shutdown()
            thread.join()
    if not (dest / "rendered/summary.json").exists():
        return result.returncode or 1
    report = [
        sys.executable,
        ROOT / "scripts/render_review.py",
        dest / "rendered",
        "--output",
        dest,
        "--artifact",
        build,
    ]
    if retry:
        report += ["--retry", retry]
    if args.decisions:
        report += ["--decisions", args.decisions]
    return subprocess.run(report).returncode


if __name__ == "__main__":
    sys.exit(main())
