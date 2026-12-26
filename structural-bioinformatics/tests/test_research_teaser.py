"""Offline evidence, typography, and portability checks for the public research talk."""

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
RECORD = json.loads((ASSETS / "research-teaser-record.json").read_bytes())
R = RECORD["records"]
TEXT = re.sub(r"<[^>]+>", " ", PAGE)


class TeaserChecks(unittest.TestCase):
    def test_structure_and_numbering(self):
        self.assertEqual(len(SLIDES), RECORD["deck"]["slides"])
        self.assertNotIn("<footer>", SLIDES[0])
        for i, slide in enumerate(SLIDES, 1):
            self.assertIn(f'id="s{i}"', slide)
            self.assertEqual(slide.count('class="deck-number"'), int(i > 1))
            if i > 1:
                self.assertEqual(slide.count('class="take"'), 1)
                self.assertIn("حسام شینی", slide)
            self.assertNotRegex(slide, r"[\u200c\u064b-\u065f\u0670]")
            self.assertNotRegex(slide, r"کردیم|می خواهیم|داریم|راهنمای گوینده")
        self.assertIn('class="bibliography"', SLIDES[-1])
        for text in ("موسسه آموزش عالی نقش جهان", "حسام شینی", "دکتر فرزانه محمدی فارسانی",
                     "از آنتی بادی تا پپتید پیشنهادی", "بیوانفورماتیک ساختاری", "پاییز ۱۴۰۵"):
            self.assertIn(text, SLIDES[0])

    def test_references(self):
        ids = list(dict.fromkeys(re.findall(r'href="#ref-(\d+)"', PAGE)))
        refs = re.findall(r'<li id="ref-(\d+)">', PAGE)
        self.assertEqual(ids, refs)
        self.assertEqual(refs, [str(i) for i in range(1, 21)])
        self.assertEqual(PAGE.count("</sup>"), PAGE.count("</sup>.</span>"))
        self.assertEqual(len(re.findall(r'href="#ref-(\d+)"[^>]*>\[\1\]', PAGE)), len(re.findall(r'href="#ref-', PAGE)))
        self.assertEqual(PAGE.count("[Internet]"), PAGE.count("[cited 2026 Dec "))
        self.assertEqual(PAGE.count("[Internet]"), PAGE.count("Available from:"))
        urls = re.findall(r'<li id="ref-\d+">.*?href="(https://[^"]+)"', SLIDES[-1])
        self.assertEqual(len(set(urls)), 20)
        self.assertEqual([r["url"] for r in RECORD["references"]], urls)
        for n in range(12, 21):
            self.assertIn(f'href="#ref-{n}"', PAGE)

    def test_ai_transition_section_and_record(self):
        ids = [re.search(r'id="(s\d+)"', slide).group(1) for slide in SLIDES]
        self.assertEqual(ids, [f"s{i}" for i in range(1, 39)])
        ai = R["ai_redesign"]
        self.assertEqual(ai["geometry"]["atoms"], 4402)
        self.assertEqual(ai["geometry"]["atoms_by_chain"], {"A": 1187, "H": 1593, "L": 1622})
        self.assertEqual(ai["geometry"]["residue_pairs"], 40)
        self.assertEqual(ai["geometry"]["atom_pairs"], 252)
        self.assertEqual(ai["geometry"]["target_contact_residues"], 17)
        self.assertEqual(ai["geometry"]["binder_contact_residues"], 20)
        self.assertEqual(
            ai["geometry"]["closest_pair"], {"pair": "A:LYS65–L:ARG30", "distance_A": 2.34}
        )
        self.assertEqual(ai["links_4twt"]["count"], 6)
        self.assertEqual(ai["manifest_files_verified"], 6)
        verifier = ai["verifier"]
        self.assertEqual(verifier["valid_example"]["sequence"], "NCPPCIYQIICG")
        self.assertAlmostEqual(verifier["valid_example"]["h_score"], 5.4110, places=7)
        self.assertAlmostEqual(verifier["valid_example"]["delta_h_vs_wt"], 1.1944, places=7)
        self.assertEqual(
            verifier["valid_example"]["mutations"], ["A1N", "L6I", "W7Y", "V9I", "L10I"]
        )
        self.assertEqual(verifier["rejected_examples"][0]["violations"], ["GRAVY 1.7417 > 1.7"])
        self.assertEqual(
            verifier["rejected_examples"][1]["violations"], ["net charge -3.0 outside [-2.5, +2.5]"]
        )
        self.assertFalse(ai["training_template"]["executed"])
        self.assertEqual(ai["training_template"]["data"]["sft_samples"], 43)
        self.assertEqual(ai["training_template"]["data"]["dpo_pairs"], 16)
        for phrase in ("هوش مصنوعی", "نامزد محاسباتی", "آموزش Qwen", "۴۴۰۲", "NCPPCIYQIICG"):
            self.assertIn(phrase, TEXT)
        self.assertEqual(RECORD["references"][11]["url"], "https://doi.org/10.1126/science.2471267")
        self.assertEqual(RECORD["references"][-1]["url"], "https://doi.org/10.1126/science.ade2574")
        for key in ("design_sft.jsonl", "design_preference.jsonl", "position_scores.csv",
                    "top_candidates.csv", "manifest.json", "03-qwen-peptide-lora.ipynb",
                    "3wd5-context.json", "m21-prompt.txt"):
            self.assertIn(key, RECORD["sources"])

    def test_structure_figure_matches_pdb(self):
        project = runpy.run_path(str(ROOT / "scripts/teaser_art.py"))["projection"]
        self.assertEqual(
            project((ASSETS / "3wd5.pdb").read_bytes()),
            (ASSETS / "teaser-structure.svg").read_text(encoding="utf-8"),
        )
        interface = json.loads((DATA / "full-epitope.json").read_bytes())
        by_region = interface["fab_contacts_by_region"]
        total = sum(by_region.values())
        loops = sum(v for k, v in by_region.items() if k.startswith("CDR-"))
        self.assertEqual(R["interface"]["total_contacts"], total)
        self.assertEqual(R["interface"]["loop_contacts"], loops)
        self.assertEqual(R["interface"]["framework_contacts"], total - loops)
        self.assertIn(f"{total}".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")), TEXT)

    def test_verified_numbers_are_on_slides(self):
        fa = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
        f = R["fragment_audit"]
        m = R["m21_design"]
        fab = R["fab_3wd5_interface"]
        for value in (
            "1563.7", "805.2", "758.5", "0.032", "0.867", "4.2167", "5.4110", "0.0692", "1.8989",
            "394.4", "168,400", "214.2", "853.9", "311.9", "296.3", "2,476,099", "2,437,018",
            "98.42", "9,723", "26,947,368,400", "16,313,546,038", "15,455,266,765",
        ):
            shown = value.translate(fa).replace(",", "٬").replace(".", "٫")
            self.assertTrue(shown in TEXT or value in PAGE, value)
        self.assertEqual(m["total_space"], 19**5)
        self.assertEqual(f["free_space_tiers"][0]["total"], sum(20**n for n in range(2, 9)))
        self.assertEqual(f["local"]["union_total"], f["local"]["windows_total"] + f["local"]["singles_total"])
        self.assertEqual(fab["delta_bsa_total_A2"], round(fab["delta_bsa_tnf_A2"] + fab["delta_bsa_fab_A2"], 1))
        self.assertEqual(round(1 / 31, 5), R["comparison"]["m21_e_vs_fab"]["epitope_contact_jaccard"])
        self.assertEqual(sum(s["hotspot_weight_A2"] for s in R["fab_segments"]), 758.5)
        self.assertEqual(R["qa_counts"]["base_qa"] + R["qa_counts"]["new_design_qa"], R["qa_counts"]["total"])

    def test_claim_boundaries(self):
        for phrase in ("نیازمند اعتبارسنجی تجربی", "هوریستیک است و واحد آن دلخواه", "آموزش را اجرا نکرده ام",
                       "پپتید عملکردی", "جاکارد", "26,947,368,400".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")).replace(",", "٬")):
            self.assertIn(phrase, TEXT)
        for bad in ("Kd برابر", "kcal/mol", "ثابت شد که متصل"):
            self.assertNotIn(bad, TEXT)

    def test_export(self):
        standalone = runpy.run_path(str(ROOT / "scripts/export_research_teaser.py"))["standalone"]
        html = standalone()
        self.assertNotIn("<link ", html)
        self.assertNotIn("<script src=", html)
        self.assertEqual(html.count('src="data:image/'), 5)
        self.assertIn("data:font/woff2;base64,", html)
        self.assertIn("OPEN FONT LICENSE", html.upper())
        for forbidden in ("file://", "speaker-notes", "/Users/", "seed="):
            self.assertNotIn(forbidden, html)
        for name in ("teaser-fab-regions.png", "teaser-design-overview.png", "teaser-fragment-space.png"):
            self.assertIn(f'"{name}"', PAGE)
