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
        self.assertEqual(len(SLIDES), 40)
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
        self.assertIn("JSON encoder", SLIDES[-1])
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
        self.assertIn("فرضیه پژوهش", SLIDES[0])
        self.assertIn("پیشنهاد مستقل", SLIDES[37])
        self.assertIn("پاسخ مرجع", SLIDES[11])
        self.assertIn("هنگام آزمون پنهان", SLIDES[12])
        self.assertIn("۵۶ پرسش", SLIDES[11])
        self.assertIn("interface_comparison.csv", SLIDES[17])
        self.assertIn("۱۸۰ ردیف", SLIDES[20])
        self.assertIn("۲٬۰۰۰ ردیف", SLIDES[29])
        self.assertIn("۲۴ ردیف", SLIDES[29])
        self.assertIn("آموزش، ذخیره مدل و تولید پاسخ", PAGE)
        self.assertIn("۳۰ پرسش درباره", SLIDES[11])
        self.assertIn("دیتاست ورودی و نتیجه خروجی", SLIDES[12])
        self.assertNotIn("LoRA", PAGE)
        for role in ("مدل پیشنهاددهنده", "مدل ساختاری", "مدل زبانی"):
            self.assertIn(role, SLIDES[37])
        lines = (ASSETS / "3wd5.pdb").read_text().splitlines()
        title = lines[1]
        self.assertIn(lines[38].rstrip(), SLIDES[6])
        self.assertIn(title.rstrip(), SLIDES[6])
        self.assertIn(str(len(lines)), SLIDES[6])
        for number in (4, 10, 14):
            name = lines[number - 1].split("MOLECULE: ")[1].split(";")[0]
            chain = lines[number].split("CHAIN: ")[1].split(";")[0]
            self.assertIn(f"<bdi>{name}</bdi>", SLIDES[7])
            self.assertIn(f"<bdi>{chain}</bdi>", SLIDES[7])
        sample = json.loads(SLIDES[12].split('id="example-record">')[1].split("</code>")[0])
        self.assertEqual(sample["input"]["text"], title[10:].strip())
        self.assertEqual(sample["input"]["line"], 2)
        self.assertEqual(sample["target"]["label"], "Fab")
        i, j = sample["target"]["span"]
        self.assertEqual(sample["input"]["text"][i:j], "FAB FRAGMENT")
        self.assertNotIn("span", sample["input"])
        self.assertIn("داوری بدون نام", SLIDES[37])
        self.assertIn("شکل فرضی", SLIDES[37])
        self.assertIn("نتیجه مخالف فرضیه", SLIDES[37])
        self.assertIn("پیشنهاد قابل آزمایش", SLIDES[39])
        for token in ("Qwen", "۹۵٫۶", "۱۳ از ۱۸", "Vina", "kcal/mol", "۲۶٬۹۴۷", "۷۳٫۷"):
            self.assertNotIn(token, PAGE)

    def test_references_and_inputs(self):
        refs = re.findall(r'<li id="ref-\d+">.*?href="(https://[^"]+)"', SLIDES[-1])
        self.assertEqual(len(set(refs)), 8)
        self.assertIn("wwpdb", refs[3])
        self.assertIn("gkad376", refs[7])
        self.assertIn("3WD5", SLIDES[4])
        self.assertIn("teaser-structure.svg", SLIDES[4])
        for slide in SLIDES[1:]:
            self.assertNotIn('class="automation"', slide)
            self.assertNotIn("<b>ورودی</b>", slide)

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
