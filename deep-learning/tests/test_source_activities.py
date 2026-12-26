"""Coverage claims must remain bound to a source page and an authored choice question."""

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from source_activities import load_activities


class SourceActivityTests(unittest.TestCase):
    def test_lesson_five_repeated_digit_and_unknown_grid(self):
        document = load_activities(ROOT, "spring-2026", "s05")
        questions = {question["id"]: question for question in document["questions"]}
        self.assertIn("translated-digit", document["pages"][9]["question_ids"])
        digit = questions["translated-digit"]["answer"]
        self.assertEqual(digit["options_fa"][digit["correct_index"]], "3")
        self.assertIn("source-complex-unknown-row-16", document["pages"][15]["question_ids"])
        grid = questions["source-complex-unknown-row-16"]["answer"]
        self.assertIn("مشخص نیست", grid["options_fa"][grid["correct_index"]])

    def test_neocognitron_questions_cover_all_five_source_rows(self):
        document = load_activities(ROOT, "spring-2026", "s05")
        questions = {question["id"]: question for question in document["questions"]}
        for number, kind in ((19, "pattern"), (20, "complex")):
            page = document["pages"][number - 1]
            self.assertEqual(page["question_coverage"], "complete")
            self.assertEqual(page["question_ids"], [f"neo-k{k}-{kind}-{number}" for k in range(1, 6)])
            for identity in page["question_ids"]:
                self.assertEqual(questions[identity]["source_page"], number)
                self.assertTrue(questions[identity]["reviewed"])
        for k in range(1, 6):
            question = questions[f"neo-k{k}-complex-20"]
            answer = question["answer"]
            correct = answer["options_fa"][answer["correct_index"]]
            self.assertIn("درون" if k <= 3 else "بیرون", correct)
            self.assertIn("پاسخ عددی قطعی نیست", correct)
            self.assertIn("وزن", question["solution_fa"])
            self.assertIn("آستانه", question["solution_fa"])
        for k, side in ((2, "چپ"), (3, "راست"), (4, "چپ"), (5, "راست")):
            answer = questions[f"neo-k{k}-pattern-19"]["answer"]
            self.assertIn(side, answer["options_fa"][answer["correct_index"]])

    def test_neocognitron_page_20_does_not_claim_unavailable_numeric_answer(self):
        document = load_activities(ROOT, "spring-2026", "s05")
        question = next(q for q in document["questions"] if q["id"] == "neo-k1-complex-20")
        self.assertIn(question["id"], document["pages"][19]["question_ids"])
        self.assertEqual(question["source_page"], 20)
        correct = question["answer"]["options_fa"][question["answer"]["correct_index"]]
        self.assertIn("پاسخ عددی قطعی نیست", correct)
        self.assertIn("وزن", question["solution_fa"])
        self.assertIn("آستانه", question["solution_fa"])
        self.assertIn("نمیتوان پاسخ عددی", question["solution_fa"])

    def test_lesson_four_sequence_input_question_is_linked_to_source_page(self):
        document = load_activities(ROOT, "spring-2026", "s04")
        page = document["pages"][40]
        by_id = {question["id"]: question for question in document["questions"]}
        self.assertIn("bptt-sequence-input", page["question_ids"])
        question = by_id["bptt-sequence-input"]
        self.assertEqual(question["source_page"], 41)
        self.assertEqual(question["answer"]["kind"], "choice")
        self.assertIn("پارامترهای مشترک", question["answer"]["options_fa"][question["answer"]["correct_index"]])

    def test_lesson_five_lenet_question_matches_iterations_axis(self):
        document = load_activities(ROOT, "spring-2026", "s05")
        page = document["pages"][70]
        question = next(item for item in document["questions"] if item["id"] == "lenet-training-convergence-71")
        translated = json.loads((ROOT / "content/translations/spring-2026/s05.json").read_text())
        text = " ".join(block["fa"] for block in translated["pages"][70]["blocks"])
        self.assertEqual(page["question_coverage"], "complete")
        # The prompt asks for epochs. The plot labels whole training-set iterations.
        source = json.loads((ROOT / "content/source-slides/spring-2026/s05.json").read_text())
        self.assertIn("How many epochs", " ".join(source["pages"][70]["lines"]))
        self.assertIn("دوره (Epoch)", text)
        axis = translated["pages"][70]["image_text"][0]
        self.assertIn("Training set Iterations", axis["en"])
        self.assertIn("تکرارهای مجموعه آموزش", axis["fa"])
        self.assertIn("Training-set iterations", question["solution_fa"])
        self.assertIn("تقریبی", question["solution_fa"])
        self.assertIn("۱۴ تا ۲۰", question["answer"]["options_fa"][question["answer"]["correct_index"]])

    def test_every_source_page_has_an_explicit_hash_bound_review_state(self):
        total = 0
        for path in sorted((ROOT / "content/activities/spring-2026").glob("*.json")):
            document = load_activities(ROOT, "spring-2026", path.stem)
            total += len(document["pages"])
            by_id = {q["id"]: q for q in document["questions"]}
            for page in document["pages"]:
                if page["question_coverage"] in {"complete", "partial"}:
                    self.assertTrue(page["question_ids"])
                for identity in page["question_ids"]:
                    self.assertIn(page["number"], by_id[identity]["pages"])
                    self.assertEqual(by_id[identity]["answer"]["kind"], "choice")
        self.assertEqual(total, 1303)

    def test_forward_and_loss_frames_do_not_inherit_future_weight_update_questions(self):
        document = load_activities(ROOT, "spring-2026", "s03")
        by_id = {q["id"]:q for q in document["questions"]}
        self.assertFalse(document["pages"][67]["question_ids"])
        self.assertEqual(document["pages"][70]["question_ids"], ["forward-o5"])
        loss_ids = document["pages"][74]["question_ids"]
        self.assertTrue(loss_ids)
        self.assertTrue(all(by_id[i]["source_page"] in (74,75) for i in loss_ids))
        self.assertFalse(any("direction" in i or "update-symbolic" in i for i in loss_ids))

    def test_stale_source_text_or_unsupported_completion_is_rejected(self):
        source = json.loads((ROOT / "content/source-slides/spring-2026/s01.json").read_text())
        document = load_activities(ROOT, "spring-2026", "s01")
        for corrupt in ("hash", "claim"):
            with self.subTest(corrupt=corrupt), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                target = root / "content/activities/spring-2026/s01.json"
                original = root / "content/source-slides/spring-2026/s01.json"
                target.parent.mkdir(parents=True)
                original.parent.mkdir(parents=True)
                altered = copy.deepcopy(document)
                if corrupt == "hash":
                    altered["pages"][0]["source_text_sha256"] = "0" * 64
                else:
                    altered["pages"][0].update(review_status="reviewed", question_coverage="complete", question_ids=[])
                target.write_text(json.dumps(altered))
                original.write_text(json.dumps(source))
                with self.assertRaises(ValueError):
                    load_activities(root, "spring-2026", "s01")
