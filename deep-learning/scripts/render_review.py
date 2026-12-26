"""Check render evidence and publish a local, offline comparison report."""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_run(directory):
    meta = json.loads((directory / "summary.json").read_text())
    rows = {}
    for line in (directory / "pages.jsonl").read_text().splitlines():
        item = json.loads(line)
        index = item["id"]
        if type(index) is not int or index in rows or not 1 <= index <= 1303:
            raise ValueError(f"Duplicate or invalid id {index}")
        if not item["errors"]:
            if not item.get("preview"):
                raise ValueError(f"Missing preview for {index}")
            if item.get("metrics", {}).get("blank", True) or not item.get(
                "mode", ""
            ).startswith("source-canvas"):
                raise ValueError(f"Missing render evidence for {index}")
            if not all(
                item.get(k)
                for k in ("png", "textHash", "pageHash", "source", "text", "nodes")
            ):
                raise ValueError(f"Incomplete evidence for {index}")
        if item.get("preview"):
            preview = directory / f"{index}.jpg"
            if digest(preview.read_bytes()) != item["preview"]:
                raise ValueError(f"Changing preview for {index}")
        rows[index] = item
    if len(rows) != meta["rendered"] + sum(not r.get("png") for r in rows.values()):
        raise ValueError("Run count mismatch")
    return meta, rows


def fingerprint(row, meta):
    values = [
        row.get(k)
        for k in (
            "id",
            "lesson",
            "page",
            "source",
            "text",
            "pdf",
            "pageHash",
            "png",
            "textHash",
            "review",
        )
    ]
    values.extend(
        [meta["viewport"], meta["browser"], meta.get("assets"), row.get("preview")]
    )
    return digest(json.dumps(values, sort_keys=True, separators=(",", ":")).encode())


def decide(row, key, decisions):
    if row["errors"]:
        return "failed"
    decision = decisions.get(str(row["id"]), {})
    if decision and decision.get("key") != key:
        return "review"
    if decision.get("key") == key:
        if decision.get("state") == "reject":
            return "failed"
        if decision.get("state") == "approve":
            return "approved"
    return "review" if row["review"] else "technical"


def verify_captions(page, row):
    """Bind each expected caption to a distinct rendered box, including repeats."""
    slots = page["source_layout"].get("caption_slots", [])
    if not slots or row["errors"]:
        return []
    x, y, right, bottom = row["fa"]
    available = list(row.get("references", []))
    evidence = []
    for index, slot in enumerate(slots):
        label = page["image_text"][slot["label"]]
        text = label["fa"][slice(*slot["range"])]
        expected = re.sub(r"[\u064b-\u0654]", "", text).strip()
        bounds = [
            origin + length * fraction
            for fraction, origin, length in zip(
                slot["rect"], (x, y, x, y), (right - x, bottom - y) * 2, strict=True
            )
        ]
        for j, (anchor, rect, size, rendered) in enumerate(available):
            if anchor is not None or expected.split() != rendered.split():
                continue
            if not all(abs(a - b) <= 1 for a, b in zip(bounds, rect, strict=True)):
                continue
            if not size >= 9 or not label.get("verified") or not expected:
                continue
            available.pop(j)
            evidence.append(dict(slot=index, label=slot["label"], text=rendered,
                                 rect=rect, font=size, vertical=slot.get("vertical", False)))
            break
        else:
            raise ValueError(f"Missing or displaced caption {index} at {row['lesson']}/{row['page']}")
    return evidence


def locate(row, build):
    """Resolve review evidence back to the exact source file captured by the browser."""
    if not row.get("pageHash") or not build:
        return {}
    lesson, number = row["lesson"], row["page"]
    if not re.fullmatch(r"s[0-9]{2}", lesson) or not re.fullmatch(
        r"[a-f0-9]{64}", row["pageHash"]
    ):
        raise ValueError("Invalid page identity")
    source = (
        build
        / "source-pages/spring-2026"
        / lesson
        / f"{number:03}-{row['pageHash']}.json"
    )
    raw = source.read_bytes()
    if digest(raw) != row["pageHash"]:
        raise ValueError(f"Changed page {lesson}/{number}")
    page = json.loads(raw)["page"]
    if page["number"] != number or page["source_text_sha256"] != row["text"]:
        raise ValueError(f"Wrong page {lesson}/{number}")
    evidence = verify_captions(page, row)
    if not (row["errors"] or row["review"]):
        return dict(measured=evidence)
    layout = page["source_layout"]
    codes = {r[0] for r in row["review"]}
    areas, phrases = [], []
    if codes.intersection({"picture", "image-word", "skipped"}):
        used = list(row.get("references", []))
        for a in layout.get("figure_anchors", []):
            anchor = f"{a['label']}-{a['part']}"
            x0, y0, x1, y1 = row["fa"]
            left, top, right, bottom = a["rect"]
            x, y = (
                x0 + (left + right) * (x1 - x0) / 2,
                y0 + (top + bottom) * (y1 - y0) / 2,
            )
            matched = next(
                (
                    m
                    for m in used
                    if m[0] == anchor
                    and m[1][0] <= x <= m[1][2]
                    and m[1][1] <= y <= m[1][3]
                ),
                None,
            )
            if matched:
                used.remove(matched)
            else:
                areas.append(a["rect"])
        if not areas:
            areas.extend(
                a["rect"]
                for a in layout["images"]
                if a["rect"][2] - a["rect"][0] > 0.03
            )
        phrases.extend([a["en"], a["fa"]] for a in page.get("image_text", []))
    words = [w for entry in row["review"] if entry[0] == "word" for w in entry[1]]
    if words:
        lines = {line["index"]: line["rect"] for line in layout["lines"]}
        for b in page["blocks"]:
            normalized = re.sub(r"[\u064b-\u065f\u200c\u200d]", "", b["fa"])
            if any(w in normalized for w in words):
                ids = b.get("source_lines", [])
                phrases.append([" ".join(page["lines"][i] for i in ids), b["fa"]])
                areas.extend(lines[i] for i in ids if i in lines)
    return dict(areas=areas, phrases=phrases, measured=evidence)


def verify_build(rows, meta, build):
    """Reuse unchanged captures only when every affected page has been rerendered."""
    for name in ("source-reader.js", "source-reader.css", "slide-content.js"):
        if digest((build / "assets" / name).read_bytes()) != meta["assets"][name]:
            raise ValueError(f"{name} changed. Recheck the full build.")
    manifests = {}
    for row in rows.values():
        lesson = row["lesson"]
        if not re.fullmatch(r"s[0-9]{2}", lesson):
            raise ValueError("Invalid lesson")
        if lesson not in manifests:
            path = build / "source-pages/spring-2026" / lesson / "manifest.json"
            manifests[lesson] = json.loads(path.read_text())
        manifest = manifests[lesson]
        entry = manifest["pages"][row["page"] - 1]
        if (
            manifest["source"]["sha256"] != row["source"]
            or entry["number"] != row["page"]
        ):
            raise ValueError(f"Source changed at {lesson}/{row['page']}")
        if row.get("pageHash") and entry["sha256"] != row["pageHash"]:
            raise ValueError(f"Rerender changed page {lesson}/{row['page']}")


def collect(folder, retries, decisions, out, build=None, repairs=()):
    meta, rows = read_run(folder)
    dirs = dict.fromkeys(rows, folder)
    history = {}
    if repairs and not build:
        raise ValueError("Repair evidence requires the final artifact")
    for retry in [*retries, *repairs]:
        other, updates = read_run(retry)
        for key in ("assets", "browser", "viewport"):
            if other[key] != meta[key]:
                raise ValueError(f"{key} changed. Recheck the full build.")
        for index, item in updates.items():
            if index not in rows or any(
                rows[index][k] != item[k]
                for k in ("lesson", "page", "source", "text", "pdf")
            ):
                raise ValueError(f"Unrelated retry {index}")
            if (
                retry not in repairs
                and rows[index].get("pageHash")
                and rows[index]["pageHash"] != item.get("pageHash")
            ):
                raise ValueError(f"Changed payload on retry {index}")
            history.setdefault(index, []).append(
                {
                    "key": fingerprint(rows[index], meta),
                    "image": os.path.relpath(dirs[index] / f"{index}.jpg", out)
                    if rows[index].get("preview")
                    else None,
                    "errors": rows[index]["errors"],
                    "review": rows[index]["review"],
                }
            )
            rows[index], dirs[index] = item, retry
    if build:
        verify_build(rows, meta, build)
    decisions = json.loads(decisions.read_text()) if decisions else {}
    counts = dict.fromkeys(("failed", "review", "technical", "approved"), 0)
    data = []
    for index, row in sorted(rows.items()):
        key = fingerprint(row, meta)
        state = decide(row, key, decisions)
        stale = decisions.get(str(index), {}).get("key", key) != key
        counts[state] += 1
        preview = dirs[index] / f"{index}.jpg"
        data.append(
            dict(
                id=index,
                lesson=row["lesson"],
                page=row["page"],
                key=key,
                status=state,
                hardFailure=bool(row["errors"]),
                initial="review"
                if stale and not row["errors"]
                else decide(row, key, {}),
                image=os.path.relpath(preview, out) if row.get("preview") else None,
                reasons=row["errors"] + row["review"] + (["stale"] if stale else []),
                history=history.get(index, []),
                ms=row.get("loadedMs"),
                labels=row.get("labels", 0),
                nodes=row.get("nodes", 0),
                metrics=row.get("metrics"),
                cache=row.get("cache"),
                source=row["source"],
                fa=row.get("fa"),
                en=row.get("en"),
                pageHash=row.get("pageHash"),
                png=row.get("png"),
                policy=row["policy"],
                **locate(row, build),
            )
        )
    complete = set(rows) == set(range(1, 1304)) and meta["fullCourse"]
    ready = complete and not counts["failed"] and not counts["review"]
    return dict(
        counts=counts,
        measuredCaptions=sum(len(p.get("measured", [])) for p in data) if build else None,
        complete=complete,
        ready=ready,
        reviewedAll=counts["approved"] == 1303,
        viewport=meta["viewport"],
        browser=meta["browser"],
        assets=meta["assets"],
        retries=list(history),
        pages=data,
    )


def compare_reports(content, baseline, output):
    """Attach historical previews without carrying over verdicts or substituting captures."""
    old = json.loads(baseline.read_text())
    pages = content["pages"]
    if old["viewport"] != content["viewport"] or len(old["pages"]) != len(pages):
        raise ValueError("Different baseline viewport or page count")
    earlier = {}
    changed = returned = cleared = queued = 0
    for prev, page in zip(old["pages"], pages, strict=True):
        if any(prev[k] != page[k] for k in ("id", "lesson", "page", "source", "policy")):
            raise ValueError(f"Unrelated baseline at {page['id']}")
        if not prev.get("image"):
            raise ValueError(f"No baseline preview for {page['id']}")
        path = (baseline.parent / prev["image"]).resolve()
        if path.name != f"{page['id']}.jpg":
            raise ValueError("Baseline preview identity mismatch")
        if path.parent not in earlier:
            earlier[path.parent] = read_run(path.parent)
        meta, rows = earlier[path.parent]
        original = rows[page["id"]]
        if (fingerprint(original, meta) != prev["key"]
                or original.get("png") != prev["png"] or not original.get("preview")):
            raise ValueError(f"Stale baseline at {page['id']}")
        was_open = prev["status"] in ("review", "failed")
        now_open = page["status"] in ("review", "failed")
        page["baseline"] = dict(
            key=prev["key"], image=os.path.relpath(path, output.resolve()),
            status=prev["status"], labels=prev["labels"], queued=was_open,
            changed=prev["png"] != page["png"], reasons=prev["reasons"],
        )
        queued += was_open
        changed += page["baseline"]["changed"]
        returned += now_open and not was_open
        cleared += was_open and not now_open
    content["comparison"] = dict(queued=queued, changed=changed, new=returned, cleared=cleared)
    with (output / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "lesson", "page", "before", "after", "changed",
                         "labels_before", "labels_after", "old_preview", "preview",
                         "previous_findings", "current_findings"])
        for page in pages:
            base = page["baseline"]
            writer.writerow([page["id"], page["lesson"], page["page"], base["status"],
                             page["status"], base["changed"], base["labels"], page["labels"],
                             base["image"], page["image"],
                             json.dumps(base["reasons"], ensure_ascii=False),
                             json.dumps(page["reasons"], ensure_ascii=False)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument(
        "--repair",
        type=Path,
        action="append",
        default=[],
        help="Rerender of changed page data, same engine",
    )
    parser.add_argument("--retry", type=Path, action="append", default=[])
    parser.add_argument(
        "--artifact",
        type=Path,
        help="Attach source coordinates and bilingual label pairs",
    )
    parser.add_argument("--baseline", type=Path, help="Compare to an earlier render-review.json")
    parser.add_argument("--decisions", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    opt = parser.parse_args()
    opt.output.mkdir(parents=True, exist_ok=True)
    content = collect(
        opt.run, opt.retry, opt.decisions, opt.output, opt.artifact, opt.repair
    )
    if opt.baseline:
        compare_reports(content, opt.baseline, opt.output)
    if opt.artifact:
        font = opt.artifact / "assets/vazirmatn-slide.woff2"
        if font.is_file():
            shutil.copyfile(font, opt.output / "vazirmatn-slide.woff2")
    with (opt.output / "repair-queue.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "id",
                "lesson",
                "page",
                "status",
                "reasons",
                "regions",
                "preview",
                "evidence_key",
            ]
        )
        for page in content["pages"]:
            if page["status"] in ("failed", "review"):
                writer.writerow(
                    [
                        page["id"],
                        page["lesson"],
                        page["page"],
                        page["status"],
                        json.dumps(page["reasons"], ensure_ascii=False),
                        json.dumps(page.get("areas", [])),
                        page["image"],
                        page["key"],
                    ]
                )
    if opt.artifact:
        with (opt.output / "measured-captions.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(["id", "lesson", "page", "slot", "label", "text", "rect", "font", "vertical"])
            for page in content["pages"]:
                for item in page.get("measured", []):
                    writer.writerow([page["id"], page["lesson"], page["page"], item["slot"],
                                     item["label"], item["text"], item["rect"], item["font"], item["vertical"]])
    encoded = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
    template = (HERE / "render_review.html").read_text()
    (opt.output / "render-review.html").write_text(
        template.replace("/*EVIDENCE*/", encoded.replace("<", "\\u003c"))
    )
    (opt.output / "render-review.json").write_text(encoded + "\n")
    print(json.dumps({k: v for k, v in content.items() if k != "pages"}))
    if content["counts"]["failed"] or not content["complete"]:
        return 1
    return 0 if content["ready"] else 2


if __name__ == "__main__":
    sys.exit(main())
