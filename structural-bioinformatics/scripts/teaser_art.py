"""Draw the deposited 3WD5 backbone for the short talk. Standard library only."""

from hashlib import sha256
from math import cos, sin
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
DIGEST = "fae6eee1b06b8cba0a466280dbc32563efaa54ec639afd921cb610d17debd216"


def projection(data: bytes) -> str:
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Review the 3WD5 figure before using another coordinate revision")
    points = []
    for line in data.decode("ascii").splitlines():
        if line[:6] != "ATOM  " or line[12:16].strip() != "CA" or float(line[54:60]) <= 0:
            continue
        if line[16] != " " or line[26] != " ":
            raise ValueError("Revisit author numbering and alternative positions")
        x, y, z = (float(line[k : k + 8]) for k in (30, 38, 46))
        x, z = x * cos(0.35) - z * sin(0.35), x * sin(0.35) + z * cos(0.35)
        y, z = y * cos(-0.26) - z * sin(-0.26), y * sin(-0.26) + z * cos(-0.26)
        x, y = x * cos(0.12) + y * sin(0.12), y * cos(0.12) - x * sin(0.12)
        points.append((line[21], int(line[22:26]), x, y, z))
    xs, ys = [p[2] for p in points], [p[3] for p in points]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    scale = min(684 / (max(xs) - min(xs)), 418 / (max(ys) - min(ys)))
    colors = {"A": "#102852", "H": "#225ee0", "L": "#78aafa"}
    lines = []
    prev = {}
    for chain, pos, x, y, z in points:
        x, y = 360 + (x - mx) * scale, 230 - (y - my) * scale
        last, x0, y0, z0 = prev.get(chain, (None, x, y, z))
        if last != pos - 1:
            x0, y0, z0 = x, y, z
        shape = f"M{x0:.1f} {y0:.1f}L{x:.1f} {y:.1f}"
        lines.append(((z0 + z) / 2, f'<path d="{shape}" stroke="{colors[chain]}"/>'))
        prev[chain] = (pos, x, y, z)
    return "\n".join(
        [
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 460" fill="none" '
            'stroke-width="5" stroke-linecap="round">',
            "<title>3WD5 | deposited C-alpha trace of TNF and adalimumab Fab</title>",
            *(item for _, item in sorted(lines)),
            "</svg>",
            "",
        ]
    )


if __name__ == "__main__":
    (ASSETS / "teaser-structure.svg").write_text(projection((ASSETS / "3wd5.pdb").read_bytes()))
