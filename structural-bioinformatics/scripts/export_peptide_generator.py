"""Export the general peptide-generator roadmap as one offline HTML file."""

import argparse
from base64 import b64encode
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def standalone() -> str:
    page = (ASSETS / "peptide-generator-roadmap.fa.html").read_text(encoding="utf-8")
    style = (ASSETS / "peptide-generator-roadmap.css").read_text(encoding="utf-8")
    script = (ASSETS / "peptide-generator-roadmap.js").read_text(encoding="utf-8")
    license_text = (ASSETS / "vazirmatn-presentation-LICENSE.txt").read_text(encoding="utf-8")
    if "</script" in script.lower() or "-->" in license_text:
        raise ValueError("Check embedded resources for closing tags")
    embeds = {
        '<link rel="stylesheet" href="peptide-generator-roadmap.css">': (
            f"<!--\n{license_text}\n-->\n<style>\n{style}</style>"
        ),
        '<script src="peptide-generator-roadmap.js" defer></script>': "",
        "</body>": f"<script>\n{script}</script>\n</body>",
    }
    for name, mime in [
        ("vazirmatn-presentation.woff2", "font/woff2"),
        ("university-logo.png", "image/png"),
    ]:
        data = b64encode((ASSETS / name).read_bytes()).decode("ascii")
        embeds[f'"{name}"'] = f'"data:{mime};base64,{data}"'
    for tag, replacement in embeds.items():
        if page.count(tag) != 1:
            raise ValueError(f"Missing or repeated asset in the roadmap: {tag}")
        page = page.replace(tag, replacement)
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    destination = parser.parse_args().output
    if destination.suffix.lower() != ".html" or destination.resolve().is_relative_to(ASSETS):
        parser.error("Choose an HTML file outside the source assets directory.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(standalone(), encoding="utf-8")
