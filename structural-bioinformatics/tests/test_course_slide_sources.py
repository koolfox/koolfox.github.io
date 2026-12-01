"""Keep the source audit aligned with the current slide inputs and syllabus."""

import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
METADATA = PROJECT / "data/metadata"


def test_lesson_citations_and_sharif_coverage():
    syllabus = json.loads((METADATA / "course-syllabus.json").read_text())
    lessons = json.loads((METADATA / "learning-course.json").read_text())["sessions"]
    audit = json.loads((METADATA / "course-slide-sources.json").read_text())["sessions"]
    covered = {block["id"]: set() for block in syllabus["blocks"]}
    for lesson, entry in zip(lessons, audit, strict=True):
        assert entry["session"] == lesson["session"]
        slide_input = (PROJECT / lesson["path"]).read_text()
        source = entry["lesson_source"]
        assert f']({source["url"]})' in slide_input, lesson["path"]
        citations = [source]
        if "additional_source" in entry:
            citations.append(entry["additional_source"])
        for citation in citations:
            assert citation["supports"].strip()
            assert citation["url"].startswith("https://")
        covered[lesson["block"]].update(entry["syllabus_topic_numbers"])
    for block in syllabus["blocks"]:
        assert covered[block["id"]] == set(range(1, len(block["topics"]) + 1))
