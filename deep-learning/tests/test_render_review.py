"""A comparison is read-only evidence. It cannot authorize a new render."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from render_review import collect, compare_reports, digest, verify_captions


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.before = self.root / "before"
        self.after = self.root / "after"
        self.baseline = self.root / "baseline.json"
        self.old = self.snapshot(self.before, "old", [["picture", 1]])
        self.new = self.snapshot(self.after, "new", [])
        self.baseline.write_text(json.dumps(self.old))

    def snapshot(self, path, text, alerts):
        path.mkdir()
        image = text.encode()
        (path / "1.jpg").write_bytes(image)
        meta = dict(assets={}, viewport={"width": 1920, "height": 1080}, browser="test",
                    fullCourse=False, rendered=1)
        row = dict(id=1, lesson="s01", page=1, source="pdf", policy="individual_pdf",
                   errors=[], review=alerts, mode="source-canvas", nodes=1,
                   text="source", pageHash=text, textHash=text, png=digest(image),
                   metrics={"blank": False}, preview=digest(image))
        (path / "summary.json").write_text(json.dumps(meta))
        (path / "pages.jsonl").write_text(json.dumps(row) + "\n")
        return collect(path, [], None, self.root)

    def test_queue_and_image_changes_are_independent_of_approval(self):
        compare_reports(self.new, self.baseline, self.root)
        self.assertEqual(self.new["comparison"], dict(queued=1, changed=1, new=0, cleared=1))
        self.assertEqual(self.new["pages"][0]["status"], "technical")
        self.assertFalse(self.new["ready"])
        with (self.root / "comparison.csv").open(encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]["old_preview"], "before/1.jpg")
        self.assertEqual(rows[0]["preview"], "after/1.jpg")

    def test_modified_image_cannot_be_substituted(self):
        (self.before / "1.jpg").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Changing preview"):
            compare_reports(self.new, self.baseline, self.root)

    def test_wrong_source_or_size_cannot_be_compared(self):
        self.new["pages"][0]["source"] = "other"
        with self.assertRaisesRegex(ValueError, "Unrelated"):
            compare_reports(self.new, self.baseline, self.root)
        self.new["viewport"] = {"width": 800, "height": 600}
        with self.assertRaisesRegex(ValueError, "viewport"):
            compare_reports(self.new, self.baseline, self.root)


class CaptionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.slot = dict(label=0, range=[2, 6], rect=[0.1, 0.2, 0.3, 0.8], vertical=True)
        self.page = dict(image_text=[dict(verified=True, fa="۱ محور")],
                         source_layout=dict(caption_slots=[self.slot]))
        self.box = [None, [60, 30, 160, 90], 12, "محور"]
        self.row = dict(fa=[10, 10, 510, 110], errors=[], references=[self.box],
                        lesson="s01", page=4)

    def test_vertical_caption_preserves_the_rendered_bounds(self):
        result = verify_captions(self.page, self.row)
        self.assertEqual(result[0]["text"], "محور")
        self.assertEqual(result[0]["font"], 12)
        self.assertTrue(result[0]["vertical"])
        self.assertEqual(self.row["references"], [self.box])

    def test_missing_displaced_tiny_or_wrong_label_blocks_report(self):
        for refs in ([], [[None, [65, 30, 165, 90], 12, "محور"]],
                     [[None, self.box[1], 8, "محور"]], [[None, self.box[1], 12, "بردار"]],
                     [["0-0", self.box[1], 12, "محور"]]):
            with self.subTest(refs=refs), self.assertRaisesRegex(ValueError, "displaced"):
                verify_captions(self.page, {**self.row, "references": refs})

    def test_one_rendered_label_cannot_satisfy_two_slots(self):
        self.page["source_layout"]["caption_slots"].append(self.slot.copy())
        with self.assertRaisesRegex(ValueError, "caption 1"):
            verify_captions(self.page, self.row)


if __name__ == "__main__":
    unittest.main()
