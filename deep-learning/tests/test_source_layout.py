"""Geometry must remain bound to both the PDF and the translated page content."""
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import test_source_reader as fixtures
from extract_source_layout import restore_figure_layout, rgb, translation_identity
from source_reader import source_reader_page, validate_source_fragments, load_source_translation


class SourceLayoutTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.SourceReaderTests()
        self.fixture.setUp()
        f = self.fixture
        self.path = f.root / f'content/source-layout/{f.term_id}/s01.json'
        self.path.parent.mkdir(parents=True)
        pages = []
        for source, translated in zip(f.source['pages'], f.translation['pages']):
            pages.append({'number': source['number'], 'source_text_sha256': source['source_text_sha256'],
                          'translation_sha256': translation_identity(translated),
                          'width': 960, 'height': 540, 'lines': [],
                          'unmatched_lines': list(range(len(source['lines']))),
                          'images': [], 'visual_reviewed': False})
        self.layout = {'schema_version': 1, 'term_id': f.term_id, 'session_id': 's01',
                       'source_sha256': f.source['source']['sha256'], 'pages': pages,
                       'extractor': {'name':'pdfplumber', 'version':'fixture'}}
        self.flush()

    def tearDown(self):
        self.fixture.tearDown()

    def flush(self):
        self.path.write_text(json.dumps(self.layout))

    def test_layout_is_attached_without_claiming_visual_review(self):
        page = self.fixture.load()['pages'][0]
        self.assertEqual(page['source_layout']['unmatched_lines'], [0, 1])
        self.assertFalse(page['source_layout']['visual_reviewed'])

    def test_measured_caption_is_bound_to_verified_translation_and_source_image(self):
        page = self.layout["pages"][0]
        page["images"] = [{"rect": [.2, .2, .7, .7]}]
        slot = dict(rect=[.3, .4, .5, .6], label=0, range=[0, 5], size=14,
                    color="#222222", background="#ffffff")
        page["caption_slots"] = [slot]
        self.flush()
        loaded = self.fixture.load()["pages"][0]
        self.assertEqual(loaded["source_layout"]["caption_slots"], [slot])
        for changes in (dict(label=-1), dict(range=[0, 50]), dict(range=[0, 0]),
                        dict(rect=[.01, .02, .1, .12]), dict(size=3),
                        dict(vertical=1), dict(color="url(bad)"), dict(align="justify")):
            with self.subTest(changes=changes):
                page["caption_slots"] = [{**slot, **changes}]
                self.flush()
                with self.assertRaisesRegex(ValueError, "measured|outside"):
                    self.fixture.load()
        page["caption_slots"] = [slot, slot.copy()]
        self.flush()
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.fixture.load()

    def test_extraction_preserves_only_matching_figure_geometry(self):
        prior = copy.deepcopy(self.layout)
        first = prior["pages"][0]
        first.update(caption_slots=[{"label": 0}], figure_anchors=[{"part": 2}], visual_reviewed=True)
        prior["pages"].reverse()
        restore_figure_layout(self.layout, prior)
        self.assertEqual(self.layout["pages"][0]["caption_slots"], first["caption_slots"])
        self.assertEqual(self.layout["pages"][0]["figure_anchors"], first["figure_anchors"])
        self.assertFalse(self.layout["pages"][0]["visual_reviewed"])

    def test_extraction_drops_stale_coordinates(self):
        for key in ("term_id", "session_id", "source_sha256", "translation_sha256",
                    "source_text_sha256", "width", "height", "images"):
            with self.subTest(key=key):
                prior = copy.deepcopy(self.layout)
                old = prior["pages"][0]
                old.update(caption_slots=[{}], figure_anchors=[{}])
                target = prior if key in prior else old
                target[key] = "stale"
                restore_figure_layout(self.layout, prior)
                self.assertNotIn("caption_slots", self.layout["pages"][0])
                self.assertNotIn("figure_anchors", self.layout["pages"][0])

    def test_translation_correction_invalidates_geometry(self):
        self.fixture.translation['pages'][0]['blocks'][0]['fa'] = 'عنوان اصلاح‌شده'
        self.fixture.flush()
        with self.assertRaisesRegex(ValueError, 'Stale layout translation'):
            self.fixture.load()

    def test_pdf_identity_change_invalidates_geometry(self):
        self.layout['source_sha256'] = '0' * 64
        self.flush()
        with self.assertRaisesRegex(ValueError, 'Stale layout source PDF'):
            self.fixture.load()

    def test_overlapping_line_inventory_is_rejected(self):
        self.layout['pages'][0]['lines'] = [{'index': 0, 'match': 'exact-line', 'rect': [.1, .1, .5, .2], 'font_size': 24}]
        self.flush()
        with self.assertRaisesRegex(ValueError, 'Incomplete source layout line inventory'):
            self.fixture.load()

    def test_off_page_or_zero_area_regions_are_rejected(self):
        page = self.layout['pages'][0]
        page['unmatched_lines'] = [1]
        page['lines'] = [{'index': 0, 'match': 'exact-line', 'rect': [.1, 1, .5, 1], 'font_size': 24}]
        self.flush()
        with self.assertRaisesRegex(ValueError, 'Invalid source line geometry'):
            self.fixture.load()

    def test_guessed_geometry_match_is_rejected(self):
        page = self.layout['pages'][0]
        page['unmatched_lines'] = [1]
        page['lines'] = [{'index': 0, 'match': 'approximate', 'rect': [.1,.1,.5,.2], 'font_size': 24}]
        self.flush()
        with self.assertRaisesRegex(ValueError, 'Unverified source geometry match'):
            self.fixture.load()

    def test_coverage_cannot_claim_more_native_lines_than_are_mapped(self):
        self.layout['pages'][0]['coverage'] = {'matched_lines': 2}
        self.flush()
        with self.assertRaisesRegex(ValueError, 'Incorrect source layout coverage'):
            self.fixture.load()

    def test_identity_includes_tables_image_labels_and_hidden_blocks(self):
        page = self.fixture.translation['pages'][0]
        before = translation_identity(page)
        for field in ('blocks', 'image_text', 'tables'):
            changed = copy.deepcopy(page)
            changed.setdefault(field, []).append({'test': 'change'})
            self.assertNotEqual(before, translation_identity(changed))

    def test_pdf_gray_rgb_and_cmyk_colors_preserve_white(self):
        for color in (1, (1,), (1, 1, 1), (0, 0, 0, 0)):
            self.assertEqual(rgb(color), '#ffffff')
        self.assertEqual(rgb((0,)), '#000000')
        self.assertEqual(rgb((1, 0, 0)), '#ff0000')

    def test_2026_controls_use_only_authored_page_examples_and_questions(self):
        fixture = fixtures.Spring2026SourceReaderTests()
        fixture.setUp()
        try:
            payload = fixture.load()
            unit = {"session_id": "s01", "source_page": 1,
                    "questions": [{"source_page": 1}],
                    "activities": {"pages": [{"number": 1, "question_ids": ["q1"]},
                                               {"number": 2, "question_ids": []}]},
                    "source_examples": [{"pages": [2], "questions": [{"id": "q2"}]}]}
            html = source_reader_page({"id": fixture.term_id}, {"id": "s01", "workshop": unit},
                                      {"supervisor_fa": "دکتر نگار مجمع"}, payload)
            parser = fixtures.ReaderParser()
            parser.feed(html)
            config = json.loads(parser.config)
            self.assertEqual(config["interactivePages"], [2])
            self.assertEqual(config["questionPages"], [1])
        finally:
            fixture.tearDown()

    def aligned_fragments(self):
        block = self.fixture.translation['pages'][0]['blocks'][0]
        block['fa'] = 'نمایان اصلی'
        block['source_fragments_verified'] = True
        block['source_fragments'] = [
            {'fa': 'نمایان ', 'source_parts': [{'line': 0, 'part': 0, 'en': 'VISIBLE'}]},
            {'fa': 'اصلی', 'source_parts': [{'line': 0, 'part': 1, 'en': 'ORIGINAL'}]},
        ]
        geometry = self.layout['pages'][0]
        geometry['unmatched_lines'] = [1]
        geometry['lines'] = [{'index': 0, 'match': 'exact-line', 'font_size': 24,
                              'rect': [.1,.1,.7,.2], 'parts': [
                                  {'text':'VISIBLE', 'rect':[.1,.1,.3,.2]},
                                  {'text':'ORIGINAL', 'rect':[.4,.1,.7,.2]}]}]
        self.flush_fragments()
        return block

    def flush_fragments(self):
        self.fixture.flush()
        self.layout['pages'][0]['translation_sha256'] = translation_identity(self.fixture.translation['pages'][0])
        self.flush()

    def test_reviewed_native_parts_preserve_exact_persian_and_geometry_identity(self):
        block = self.aligned_fragments()
        actual = self.fixture.load()['pages'][0]['blocks'][0]
        self.assertEqual(actual['source_fragments'], block['source_fragments'])

    def test_fragment_cannot_move_onto_a_different_native_word(self):
        block = self.aligned_fragments()
        block['source_fragments'][1]['source_parts'][0]['en'] = 'DIFFERENT'
        self.flush_fragments()
        with self.assertRaisesRegex(ValueError, 'Source fragment text identity mismatch'):
            self.fixture.load()

    def test_fragment_cannot_drop_persian_words(self):
        block = self.aligned_fragments()
        block['source_fragments'][1]['fa'] = 'دیگر'
        self.flush_fragments()
        with self.assertRaisesRegex(ValueError, 'preserve the exact Persian text'):
            self.fixture.load()

    def test_native_parts_cannot_be_claimed_twice(self):
        block = self.aligned_fragments()
        block['source_fragments'][1]['source_parts'][0] = {'line':0, 'part':0, 'en':'VISIBLE'}
        self.flush_fragments()
        with self.assertRaisesRegex(ValueError, 'Duplicate source fragment reference'):
            self.fixture.load()

    def test_fragment_cannot_omit_a_native_glyph_group(self):
        block = self.aligned_fragments()
        block['source_fragments'] = [{'fa':block['fa'], 'source_parts':[{'line':0,'part':0,'en':'VISIBLE'}]}]
        self.flush_fragments()
        with self.assertRaisesRegex(ValueError, 'Incomplete source fragment partition'):
            self.fixture.load()

    def test_reviewed_formula_parts_cannot_change_native_equations(self):
        root = Path(__file__).resolve().parents[1]
        def page(kind):
            path = root / f'content/{kind}/spring-2026/s03.json'
            return json.loads(path.read_text())['pages'][104]
        translated, geometry, source = page('translations'), page('source-layout'), page('source-slides')
        validate_source_fragments(translated, geometry, source)
        broken = copy.deepcopy(translated)
        broken['blocks'][2]['source_fragments'][0]['fa'] = 'a = b - c '
        with self.assertRaisesRegex(ValueError, 'Formula fragments must preserve native equations'):
            validate_source_fragments(broken, geometry, source)

    def test_graph_derivative_correction_stays_separate_from_source_page(self):
        root = Path(__file__).resolve().parents[1]
        page = load_source_translation('s03', root=root, term_id='spring-2026')['pages'][106]
        self.assertIn('df/dc = 1', page['lines'][10])
        notes = page.get('editorial_notes', [])
        self.assertEqual(len(notes), 1)
        self.assertIn(r'\frac{\partial z}{\partial c}=1', notes[0]['fa'])
        self.assertIn(r'\frac{\partial f}{\partial c}=d=4', notes[0]['fa'])

    def test_bias_derivative_correction_stays_separate_from_source_page(self):
        root = Path(__file__).resolve().parents[1]
        page = load_source_translation('s03', root=root, term_id='spring-2026')['pages'][77]
        self.assertEqual(page['lines'][40], '𝜕wi,6')
        self.assertIn('= 1', page['lines'][45])
        notes = page.get('editorial_notes', [])
        self.assertEqual(len(notes), 1)
        self.assertIn(r'\frac{\partial z_6}{\partial b_6}=1', notes[0]['fa'])
        self.assertIn(r'\frac{\partial z_6}{\partial w_{i,6}}=o_i', notes[0]['fa'])

    def test_all_spring_2026_pages_have_explicit_geometry_inventory(self):
        root = Path(__file__).resolve().parents[1]
        pages = 0
        for path in (root / 'content/source-layout/spring-2026').glob('*.json'):
            document = json.loads(path.read_text())
            for page in document['pages']:
                pages += 1
                mapped = {line['index'] for line in page['lines']}
                unmatched = set(page['unmatched_lines'])
                self.assertFalse(mapped & unmatched)
                self.assertEqual(mapped | unmatched, set(range(page['coverage']['source_lines'])))
                self.assertEqual(len(page['translation_sha256']), 64)
        self.assertEqual(pages, 1303)


if __name__ == '__main__':
    unittest.main()
