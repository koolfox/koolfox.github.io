"""Match existing bilingual labels to local Vision boxes. Never use OCR as lesson text."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata


def key(text):
    return re.sub(r"[\s.,!?;:()’'‘“”\"_\-–—•©]+", "", unicodedata.normalize("NFKC", text).casefold())


def pairs(labels):
    """Only use parallel lists, not prose with uncertain boundaries or formula operands."""
    for index, label in enumerate(labels):
        en, fa = label["en"].split(";"), label["fa"].split("؛")
        if label.get("verified") is not True or label.get("latex") or len(en) != len(fa):
            continue
        for part, (source, target) in enumerate(zip(en, fa, strict=True)):
            source, target = source.strip(), target.strip()
            if not re.search("[a-zA-Z]{3}", source) or not re.search("[آ-ی]", target):
                continue
            if re.search(r"[@=∑Σ×≥≤<>→∂^]|https?://|\d\s+\d|CC BY", source):
                continue
            if len(source) > 230 or len(target) > 275:
                continue
            if re.findall(r"\d+", source) != re.findall(r"\d+", target.translate(
                    str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))):
                continue
            yield index, part, key(source), target


def rect(candidate):
    x, y, w, h = candidate["bbox"]
    return [max(0, x), max(0, 1-y-h), min(1, x+w), min(1, 1-y)]


def overlaps(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def anchors(page, translated, candidates):
    terms = defaultdict(dict)
    for index, part, source, target in pairs(translated["image_text"]):
        terms[source][target] = (index, part)
    found = []
    for i, candidate in enumerate(candidates):
        box, text = rect(candidate), ""
        for j in range(i, min(len(candidates), i + 5)):
            row = candidates[j]
            if row["confidence"] < .8:
                break
            left, top, right, bottom = rect(row)
            if right <= left or bottom <= top:
                break
            if j != i:
                h = bottom - top
                if not (-.3*h <= top - box[3] < .85*h and
                        min(box[2], right) > max(box[0], left) and
                        min(abs(box[0]-left), abs(box[2]-right),
                            abs(box[0]+box[2]-left-right)/2) < h):
                    break
                box = [min(left, box[0]), box[1], max(right, box[2]), bottom]
            text += key(row["text"])
            if len(terms.get(text, {})) != 1:
                continue
            if any(overlaps(box, line["rect"]) for line in page["lines"]):
                continue
            if not any(x0 <= box[0]+.005 and t <= box[1]+.005 and
                       r >= box[2]-.005 and b >= box[3]-.005
                       for x0, t, r, b in (image["rect"] for image in page["images"])):
                continue
            index, part = next(iter(terms[text].values()))
            if j > i and any(overlaps(box, rect(other)) for k, other in enumerate(candidates)
                             if k < i or k > j):
                continue
            found.append((len(text), {"label": index, "part": part, "rows": j-i+1,
                                      "rect": [round(v, 7) for v in box]}))
    accepted = []
    for _, match in sorted(found, key=lambda entry: -entry[0]):
        if not any(overlaps(other["rect"], match["rect"]) for other in accepted):
            accepted.append(match)
    # Explicit figure regions are measured on the source slide. They take precedence
    # over overlapping OCR guesses (including multiple captions on the same line).
    regions = []
    for index, item in enumerate(translated["image_text"]):
        for area in item.get("regions", []):
            part, rows, box = area["part"], area["rows"], area["rect"]
            en, fa = item["en"].split(";"), item["fa"].split("؛")
            if not (item.get("verified") is True and not item.get("latex")
                    and type(part) is int and len(en) == len(fa) and 0 <= part < len(en)
                    and en[part].strip() and fa[part].strip()
                    and type(rows) is int and 1 <= rows <= 5 and len(box) == 4
                    and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1
                    and any(x0 <= box[0] and t <= box[1] and r >= box[2] and b >= box[3]
                            for x0, t, r, b in (i["rect"] for i in page["images"]))
                    and not any(overlaps(box, other["rect"]) for other in page["lines"] + regions)):
                raise ValueError("Invalid caption region")
            accepted = [a for a in accepted if not overlaps(box, a["rect"])]
            regions.append({"label": index, "part": part, "rows": rows, "rect": box})
    return accepted + regions


def generate(layout, translation, ocr):
    if not (layout["source_sha256"] == translation["source_sha256"] == ocr["source_sha256"]
            and layout["session_id"] == ocr["session_id"] == translation["session_id"]):
        raise ValueError("Source mismatch")
    for page, record, scan in zip(layout["pages"], translation["pages"], ocr["pages"], strict=True):
        body = {k: record.get(k, []) for k in ("blocks", "image_text", "tables")}
        digest = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True,
                                            separators=(",", ":")).encode()).hexdigest()
        if not (page["translation_sha256"] == digest and
                page["source_text_sha256"] == record["source_text_sha256"] and
                page["number"] == record["number"] == scan["number"]):
            raise ValueError("Page mismatch")
        page.pop("figure_anchors", None)
        matches = anchors(page, record, scan["candidates"])
        if matches:
            page["figure_anchors"] = matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ocr", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for file in sorted((args.root / "content/source-layout/spring-2026").glob("s??.json")):
        layout = json.loads(file.read_text())
        translation = args.root / "content/translations/spring-2026" / file.name
        generate(layout, json.loads(translation.read_text()), json.loads((args.ocr / file.name).read_text()))
        rows = [p["figure_anchors"] for p in layout["pages"] if "figure_anchors" in p]
        print(file.stem, len(rows), sum(map(len, rows)))
        (args.output / file.name).write_text(json.dumps(layout, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
