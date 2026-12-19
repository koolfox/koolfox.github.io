"""Offline evidence, typography, and portability checks for the public short talk."""

import json
import re
import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DATA = ROOT / "data" / "processed"
PAGE = (ASSETS / "research-teaser.fa.html").read_text(encoding="utf-8")
SLIDES = re.findall(r"<article\b.*?</article>", PAGE, flags=re.S)
RECORD = json.loads((ASSETS / "research-teaser-record.json").read_bytes())["records"]


class TeaserChecks(unittest.TestCase):
    def test_vancouver_and_text(self):
        self.assertEqual(len(SLIDES), 13)
        self.assertNotIn("<footer>", SLIDES[0])
        for i, slide in enumerate(SLIDES, 1):
            self.assertIn(f'id="s{i}"', slide)
            self.assertEqual(slide.count('class="deck-number"'), int(i > 1))
            self.assertIn("حسام شینی", slide)
            self.assertNotRegex(slide, r"[\u200c\u064b-\u065f\u0670]")
            self.assertNotRegex(slide, r"کردیم|می خواهیم|داریم|راهنمای گوینده")
        ids = re.findall(r'href="#ref-(\d+)"', PAGE)
        refs = re.findall(r'<li id="ref-(\d+)">', PAGE)
        self.assertEqual(list(dict.fromkeys(ids)), refs)
        self.assertEqual(refs, list("12345678"))
        self.assertEqual(PAGE.count("</sup>"), PAGE.count("</sup>.</span>"))
        self.assertEqual(len(ids), len(re.findall(r'href="#ref-(\d+)"[^>]*>\[\1\]', PAGE)))
        self.assertIn("LoRA", SLIDES[-1])
        self.assertIn("[dataset]", SLIDES[-1])
        self.assertEqual(PAGE.count("[Internet]"), PAGE.count("[cited 2026 Dec "))
        self.assertEqual(PAGE.count("[Internet]"), PAGE.count("Available from:"))

    def test_structure_and_share(self):
        project = runpy.run_path(str(ROOT / "scripts/teaser_art.py"))["projection"]
        self.assertEqual(
            project((ASSETS / "3wd5.pdb").read_bytes()),
            (ASSETS / "teaser-structure.svg").read_text(encoding="utf-8"),
        )
        interface = json.loads((DATA / "full-epitope.json").read_bytes())
        by_region = interface["fab_contacts_by_region"]
        total = sum(by_region.values())
        loops = sum(v for k, v in by_region.items() if k.startswith("CDR-"))
        self.assertEqual(RECORD["interface"]["total"], total)
        self.assertEqual(RECORD["interface"]["loops"], loops)
        self.assertEqual(RECORD["interface"]["framework"], total - loops)
        self.assertEqual(
            sum(p["heavy_atom_contact_count"] for p in interface["per_protomer"].values()), total
        )

    def test_archived_runs(self):
        initial = json.loads((DATA / "manual-adalimumab-docking/report.json").read_bytes())
        self.assertEqual(
            RECORD["separate_replay"]["original"],
            {"passed": initial["geometry_clean_pose_count"], "total": len(initial["pose_qc"])},
        )

    def test_method_not_previous_results(self):
        for slide in SLIDES[1:]:
            self.assertEqual(slide.count('class="take"'), 1)
            for label in ("ورودی", "خروجی"):
                self.assertIn(f"<b>{label}</b>", slide)
            self.assertIn("مدل", slide)
        self.assertIn("فرضیه پژوهش", SLIDES[0])
        self.assertIn("پاسخ پنهان", SLIDES[7])
        self.assertIn("داوری بدون نام", SLIDES[11])
        for token in ("Qwen", "۹۵٫۶", "۱۳ از ۱۸", "Vina", "kcal/mol"):
            self.assertNotIn(token, PAGE)
        self.assertIn("پیشنهاد مستقل", SLIDES[8])
        self.assertIn("شکل فرضی", SLIDES[9])
        self.assertIn("پیشنهاد قابل آزمایش", SLIDES[12])

    def test_examples_in_the_proposal(self):
        trans = str.maketrans("0123456789.,", "۰۱۲۳۴۵۶۷۸۹٫٬")
        data = json.loads((DATA / "full-epitope.json").read_bytes())
        counts = data["fab_contacts_by_region"]
        areas = data["buried_surface"]["fab_by_region_angstrom2"]
        loops = [k for k in counts if k.startswith("CDR-")]
        subtotal = sum(counts[k] for k in sorted(loops, key=areas.get, reverse=True)[:3])
        total = sum(counts.values())
        area = data["buried_surface"]["full_epitope_total_delta_sasa_angstrom2"]
        share = f"{subtotal} / {total} = {100 * subtotal / total:.1f}٪"
        self.assertIn(share.translate(trans), SLIDES[5])
        self.assertIn(str(area).translate(trans), SLIDES[5])
        terms = re.search(r"(\d+) \+ (\d+) =", SLIDES[5]).groups()
        actual = [v["heavy_atom_contact_count"] for v in data["per_protomer"].values()]
        self.assertEqual(sorted(map(int, terms)), sorted(filter(None, actual)))
        for count in (sum(range(1, 8)), 8 * 19, sum(20**n for n in range(2, 9))):
            self.assertIn(f"<bdi>{count:,}</bdi>".translate(trans), SLIDES[8])
        self.assertIn("تعداد نظری", SLIDES[8])

    def test_export(self):
        standalone = runpy.run_path(str(ROOT / "scripts/export_research_teaser.py"))["standalone"]
        html = standalone()
        self.assertNotIn("<link ", html)
        self.assertNotIn("<script src=", html)
        self.assertEqual(html.count('src="data:image/'), 2)
        self.assertIn("data:font/woff2;base64,", html)
        self.assertIn("OPEN FONT LICENSE", html.upper())
        self.assertNotIn("file://", html)
        self.assertNotIn("speaker-notes", html)
        self.assertNotIn("third-run.json", html)
        self.assertNotIn("seed=", html)
