"""Export the class teaser as one HTML file, without presenter material or run files."""

import argparse
from base64 import b64encode
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def standalone() -> str:
    page = (ASSETS / "research-teaser.fa.html").read_text(encoding="utf-8")
    style = (ASSETS / "research-teaser.css").read_text(encoding="utf-8")
    script = (ASSETS / "research-teaser.js").read_text(encoding="utf-8")
    license_text = (ASSETS / "vazirmatn-presentation-LICENSE.txt").read_text(encoding="utf-8")
    if "</script" in script.lower() or "-->" in license_text:
        raise ValueError("Check embedded resources for closing tags")
    embeds = {
        '<link rel="stylesheet" href="research-teaser.css">': (
            f"<!--\n{license_text}\n-->\n<style>\n{style}</style>"
        ),
        '<script src="research-teaser.js" defer></script>': "",
        "</body>": f"<script>\n{script}</script>\n</body>",
    }
    for name, mime in [
        ("vazirmatn-presentation.woff2", "font/woff2"),
        ("university-logo.png", "image/png"),
        ("teaser-structure.svg", "image/svg+xml"),
        ("teaser-fab-regions.png", "image/png"),
        ("teaser-design-overview.png", "image/png"),
        ("teaser-fragment-space.png", "image/png"),
    ]:
        data = b64encode((ASSETS / name).read_bytes()).decode("ascii")
        embeds[f'"{name}"'] = f'"data:{mime};base64,{data}"'
    for tag, replacement in embeds.items():
        if page.count(tag) != 1:
            raise ValueError(f"Missing or repeated asset in the teaser: {tag}")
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
