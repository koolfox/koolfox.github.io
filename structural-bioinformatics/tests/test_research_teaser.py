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


def value(key):
    body = PAGE.split(f'data-value="{key}">', 1)[1]
    return re.sub(r"^<bdi>", "", body).split("<", 1)[0].replace("−", "-")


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
        self.assertIn("[source code]", SLIDES[-1])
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
            float(value("loop-share").rstrip("٪").replace("٫", ".")), round(100 * loops / total, 1)
        )
        self.assertIn(f'<rect width="{loops}"', SLIDES[3])
        self.assertIn(f'x="{loops}" width="{total - loops}"', SLIDES[3])
        counts = [p["heavy_atom_contact_count"] for p in interface["per_protomer"].values()]
        terms = re.search(r"(\d+) \+ (\d+)", SLIDES[3]).groups()
        self.assertEqual(sorted(map(int, terms)), sorted(filter(None, counts)))
        self.assertEqual(sum(counts), total)

    def test_coverage_and_separate_runs(self):
        scope = RECORD["coverage"]
        for name, metric in [
            ("possible", "possible_intervals"),
            ("observed", "reviewed_in_parent"),
            ("paired", "independent_fragments_in_the_paired_example"),
        ]:
            self.assertEqual(int(value(name)), scope[metric])
        for name, metric in [("reference", "reference"), ("control", "composition_control")]:
            self.assertEqual(float(value(name)), RECORD["paired"][metric])
        self.assertIn("تنها یک بار", SLIDES[6])
        initial = json.loads((DATA / "manual-adalimumab-docking/report.json").read_bytes())
        results = RECORD["separate_replay"]
        self.assertEqual(
            results["original"],
            {"passed": initial["geometry_clean_pose_count"], "total": len(initial["pose_qc"])},
        )
        for name, key in [("initial", "original"), ("repeat", "replay")]:
            row = SLIDES[7].split(f'data-value="{name}">')[1].split("</span>")[0]
            self.assertEqual(row.count('class="pass"'), results[key]["passed"])
            self.assertEqual(row.count("</i>"), results[key]["total"])

    def test_claim_review(self):
        for slide in SLIDES[1:]:
            self.assertEqual(slide.count('class="automation"'), 1)
            for label in ("طرح خودکارسازی", "کار مدل", "کنترل نتیجه"):
                self.assertIn(label, slide)
        r = RECORD["claim_review"]
        self.assertNotIn(r["model"], PAGE)
        self.assertIn("۱۲ مثال ساختگی", SLIDES[9])
        self.assertEqual(r["synthetic_examples"], 12)
        self.assertEqual(r["misattributed_loop_share"], ["base", "adapted"])
        fa = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")
        n = r["questions_per_section"]
        pairs = r["fixed_interval_pairs"]
        total = RECORD["interface"]["total"]
        share = f"{pairs} / {total} = {100 * pairs / total:.1f}٪".translate(fa)
        self.assertIn(share, SLIDES[9])
        for i in range(3):
            row = SLIDES[9].split("<tbody>")[1].split("</tr>")[i]
            for key, cell in zip(("base", "adapted"), row.split("<td>")[1:], strict=True):
                k = r[key][i] if i < 2 else sum(r[key])
                self.assertIn(f"{k} از {n if i < 2 else 2 * n}".translate(fa), cell)

    def test_pilot(self):
        pilot = json.loads((DATA / "lysozyme-reading-pilot.json").read_bytes())
        descriptions = {
            ("read", 1): "یک بازه گزارش شد",
            ("read", 3): "سه بازه هم ارز گزارش شد",
            ("unnamed molecule", 0): "نام مولکول ها",
            ("missing partner", 0): "مولکول هدف در پرونده یافت نشد",
        }
        rows = re.findall(r"<tr><th><bdi>(\w+)</bdi></th><td>(.+?)</td>", SLIDES[8])
        self.assertEqual(set(dict(rows)), set(pilot))
        for key, text in rows:
            case = pilot[key]
            self.assertIn(descriptions[case["status"], len(case.get("longest_runs", []))], text)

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
