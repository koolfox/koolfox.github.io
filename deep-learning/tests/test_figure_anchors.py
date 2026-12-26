"""Only use reviewed, parallel caption fragments with matching source coordinates."""

from pathlib import Path
import sys
import unittest
import json
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from figure_anchors import anchors, generate
from render_review import collect, decide, digest, fingerprint, read_run


class FigureTests(unittest.TestCase):
    def setUp(self):
        self.page = {"images": [{"rect": [0.1, 0.1, 0.9, 0.9]}], "lines": []}
        self.label = {"en": "Input; Output", "fa": "ورودی؛ خروجی", "verified": True}
        self.record = {"image_text": [self.label]}
        self.box = {
            "bbox": [0.25, 0.6, 0.12, 0.08],
            "confidence": 0.95,
            "text": "Output",
        }

    def matched(self):
        return anchors(self.page, self.record, [self.box])

    def test_convert_from_bottom_origin_without_copying_ocr_text(self):
        self.assertEqual(
            self.matched(),
            [{"label": 0, "part": 1, "rows": 1, "rect": [0.25, 0.32, 0.37, 0.4]}],
        )

    def test_reject_wrong_location_and_native_text(self):
        self.page["lines"] = [{"rect": [0.32, 0.3, 0.38, 0.4]}]
        self.assertEqual(self.matched(), [])
        self.page["lines"].clear()
        self.box["bbox"][0] = 0.01
        self.assertEqual(self.matched(), [])

    def test_ambiguous_phrases_and_unverified_sources(self):
        self.record["image_text"].append(dict(self.label, fa="ورودی؛ نتیجه"))
        self.assertEqual(self.matched(), [])
        self.record["image_text"].pop()
        self.label["verified"] = False
        self.assertEqual(self.matched(), [])
        self.label.update(verified=True, fa="خروجی")
        self.assertEqual(self.matched(), [])

    def test_reviewed_region_supersedes_ocr_and_cannot_cover_another_region(self):
        region = {"part": 1, "rows": 1, "rect": [0.24, 0.31, 0.38, 0.41]}
        self.label["regions"] = [region]
        self.assertEqual(self.matched(), [{"label": 0, **region}])
        self.label["regions"].append(region)
        with self.assertRaisesRegex(ValueError, "Invalid caption"):
            self.matched()
        self.label["regions"] = [dict(region, part=3)]
        with self.assertRaisesRegex(ValueError, "Invalid caption"):
            self.matched()

    def test_keep_numbers_intact(self):
        self.label.update(en="Layer 12", fa="لایه ۱۳")
        self.box["text"] = "Layer 12"
        self.assertEqual(self.matched(), [])
        self.label["fa"] = "لایه ۱۲"
        self.assertEqual(len(self.matched()), 1)

    def test_low_confidence_and_mismatch(self):
        self.box["confidence"] = 0.45
        self.assertEqual(self.matched(), [])
        with self.assertRaisesRegex(ValueError, "Source mismatch"):
            generate({"source_sha256": "a"}, {"source_sha256": "b"}, {})


class RenderDecisions(unittest.TestCase):
    def test_partial_run_is_not_ready_and_preview_changes_are_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            meta = dict(
                rendered=1, fullCourse=False, viewport={}, browser="test", assets={}
            )
            row = dict(
                id=1,
                lesson="s01",
                page=1,
                png="screen",
                textHash="label",
                source="pdf",
                pageHash="version",
                text="source",
                preview=digest(b"image"),
                mode="source-canvas",
                policy="full_pdf",
                pdf=None,
                metrics={"blank": False},
                nodes=1,
                errors=[],
                review=[],
            )
            (root / "pages.jsonl").write_text(json.dumps(row))
            (root / "summary.json").write_text(json.dumps(meta))
            (root / "1.jpg").write_bytes(b"image")
            report = collect(root, [], None, root)
            self.assertFalse(report["ready"])
            self.assertFalse(report["complete"])
            self.assertEqual(report["counts"]["technical"], 1)
            with self.assertRaisesRegex(ValueError, "requires the final artifact"):
                collect(root, [], None, root, repairs=[root])
            retry = root / "again"
            retry.mkdir()
            (retry / "pages.jsonl").write_text(
                json.dumps(dict(row, pageHash="changed"))
            )
            (retry / "summary.json").write_text(json.dumps(meta))
            (retry / "1.jpg").write_bytes(b"image")
            with self.assertRaisesRegex(ValueError, "Changed payload"):
                collect(root, [retry], None, root)
            (root / "1.jpg").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "Changing preview"):
                read_run(root)

    def test_no_approval_override_of_broken_render_or_changed_artifact(self):
        meta = {"browser": "test", "viewport": {"width": 1920, "height": 1080}}
        row = {"id": 1, "errors": [], "review": ["picture"], "png": "before"}
        key = fingerprint(row, meta)
        votes = {"1": {"key": key, "state": "approve"}}
        self.assertEqual(decide(row, key, votes), "approved")
        row["errors"] = ["blank"]
        self.assertEqual(decide(row, key, votes), "failed")
        row.update(errors=[], png="after")
        self.assertEqual(decide(row, fingerprint(row, meta), votes), "review")
        row.update(review=[])
        self.assertEqual(decide(row, fingerprint(row, meta), votes), "review")
        row.update(png="before", review=["picture"], textHash="changed")
        self.assertEqual(decide(row, fingerprint(row, meta), votes), "review")
        row.update(review=[])
        self.assertEqual(decide(row, fingerprint(row, meta), {}), "technical")


if __name__ == "__main__":
    unittest.main()
