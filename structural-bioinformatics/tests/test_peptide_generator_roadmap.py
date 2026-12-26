"""Offline evidence, typography, and export checks for the general roadmap deck."""

import hashlib
import json
import re
import runpy
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
PAGE = (ASSETS / "peptide-generator-roadmap.fa.html").read_text(encoding="utf-8")
SLIDES = re.findall(r"<article\b.*?</article>", PAGE, flags=re.S)
RECORD = json.loads((ASSETS / "peptide-generator-roadmap-record.json").read_bytes())
TEXT = re.sub(r"<[^>]+>", " ", PAGE)
REFS = re.findall(r'<li id="ref-(\d+)">', PAGE)


class TagBalance(HTMLParser):
    VOID = {"meta", "link", "img", "br", "hr", "input", "path", "circle", "rect"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected </{tag}>")
            return
        self.stack.pop()


class RoadmapChecks(unittest.TestCase):
    def test_structure_and_numbering(self):
        self.assertEqual(len(SLIDES), RECORD["deck"]["slides"])
        self.assertEqual(len(SLIDES), 19)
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
        for text in (
            "موسسه آموزش عالی نقش جهان",
            "حسام شینی",
            "دکتر فرزانه محمدی فارسانی",
            "از صفر تا ساخت مولد پپتید هدفمند",
            "بیوانفورماتیک ساختاری",
            "پاییز ۱۴۰۵",
        ):
            self.assertIn(text, SLIDES[0])

    def test_markup_is_balanced_and_nav_is_wired(self):
        parser = TagBalance()
        parser.feed(PAGE)
        self.assertEqual(parser.errors, [])
        self.assertEqual(parser.stack, [])
        for element_id in ("prev", "next", "refs", "screen", "count"):
            self.assertIn(f'id="{element_id}"', PAGE)
        for hook in ("sup a", ".refs a", "#refs", "#prev", "#next", "#screen"):
            script = (ASSETS / "peptide-generator-roadmap.js").read_text(encoding="utf-8")
            self.assertIn(hook, script)

    def test_references(self):
        cited = list(dict.fromkeys(re.findall(r'href="#ref-(\d+)"', PAGE)))
        self.assertEqual(cited, REFS)
        self.assertEqual(REFS, [str(i) for i in range(1, 17)])
        self.assertEqual(RECORD["deck"]["references"], 16)
        self.assertEqual(RECORD["deck"]["bibliography_slide"], "s19")
        urls = re.findall(r'<li id="ref-\d+">.*?href="(https://[^"]+)"', SLIDES[-1])
        self.assertEqual(len(urls), 16)
        self.assertEqual(len(set(urls)), 16)
        self.assertEqual([r["url"] for r in RECORD["references"]], urls)
        expected_ids = [f"ref-{i}" for i in range(1, 17)]
        self.assertEqual([r["id"] for r in RECORD["references"]], expected_ids)
        lists = re.findall(r"<ol\b[^>]*>.*?</ol>", SLIDES[-1], flags=re.S)
        self.assertEqual(len(lists), 2)
        self.assertEqual(len(re.findall(r"<li\b", lists[0])), 8)
        self.assertIn('start="9"', lists[1])
        self.assertEqual(len(re.findall(r"<li\b", lists[1])), 8)

    def test_every_citation_is_inside_its_cited_phrase(self):
        sups = re.findall(r"<sup\b.*?</sup>", PAGE, flags=re.S)
        self.assertEqual(len(sups), 16)
        spans = re.findall(r'<span class="cited">.*?</span>', PAGE, flags=re.S)
        self.assertEqual(len(spans), 16)
        self.assertEqual(sum(span.count("<sup ") for span in spans), 16)
        for n, sup in enumerate(sups, 1):
            self.assertIn(f'href="#ref-{n}"', sup)
            self.assertIn(f'aria-label="منبع {n}"', sup)
            self.assertEqual(sup.count(f">[{n}]</a>"), 1)

    def test_scope_and_claim_boundaries(self):
        for phrase in (
            "نقشه راه روش شناختی",
            "هیچ نتیجه تجربی یا آموزش مدلی در آن ادعا نشده است",
            "امتیاز هوریستیک شاهد اتصال نیست",
            "برچسب محاسباتی جای شاهد تجربی نمی نشیند",
            "مدل ساختاری پیش بینی است نه مشاهده",
            "آزمون تجربی",
            "اعتبارسنجی تجربی",
            "سطح پنهان محاسبه شده از مختصات",
        ):
            self.assertIn(phrase, TEXT)
        for forbidden in (
            "H_score",
            "NCPPCIYQIICG",
            "3WD5",
            "4TWT",
            "speaker-notes",
            "/Users/",
            "seed=",
            "file://",
        ):
            self.assertNotIn(forbidden, PAGE)
        self.assertNotRegex(PAGE, r"(?<![A-Za-z])Kd(?![A-Za-z])|kcal/mol|\d\s*(?:nM|µM|μM|pM)\b")
        self.assertEqual(len(RECORD["scope"]["not_performed"]), 3)

    def test_record_is_pinned_to_current_assets(self):
        pinned = RECORD["pinned_assets"]
        for name, meta in pinned.items():
            data = (ASSETS / name).read_bytes()
            self.assertEqual(meta["bytes"], len(data), name)
            self.assertEqual(meta["sha256"], hashlib.sha256(data).hexdigest(), name)
        for name in (
            "peptide-generator-roadmap.fa.html",
            "peptide-generator-roadmap.css",
            "peptide-generator-roadmap.js",
            "vazirmatn-presentation.woff2",
            "university-logo.png",
        ):
            self.assertIn(name, pinned)
        roadmap = RECORD["records"]["roadmap"]
        self.assertEqual(len(roadmap["stages"]), 5)
        self.assertEqual(roadmap["gates"], 5)
        self.assertEqual(roadmap["plan_days"], 90)
        self.assertEqual(len(roadmap["plan_deliverables"]), 4)
        check = RECORD["records"]["reference_check"]
        self.assertEqual(check["total"], 16)
        resolved = check["doi_resolved"] + check["arxiv_checked"] + check["wwpdb_checked"]
        self.assertEqual(resolved, 16)

    def test_export(self):
        standalone = runpy.run_path(str(ROOT / "scripts/export_peptide_generator.py"))["standalone"]
        html = standalone()
        self.assertNotIn("<link ", html)
        self.assertNotIn("<script src=", html)
        self.assertEqual(html.count('src="data:image/'), 1)
        self.assertIn("data:font/woff2;base64,", html)
        self.assertIn("OPEN FONT LICENSE", html.upper())
        self.assertEqual(len(re.findall(r"<article\b", html)), 19)
        forbidden_items = (
            "file://",
            "speaker-notes",
            "/Users/",
            "seed=",
            "peptide-generator-roadmap.css",
        )
        for forbidden in forbidden_items:
            self.assertNotIn(forbidden, html)
        self.assertNotRegex(html, r'<(?:img|script|link)\b[^>]*(?:src|href)="https?://')
        self.assertIn("peptide-generator-roadmap.js", PAGE)
        self.assertIn('href="peptide-generator-roadmap.css"', PAGE)
