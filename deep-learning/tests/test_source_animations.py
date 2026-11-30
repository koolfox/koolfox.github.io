"""Films must use the same numerical examples as the executable notebook."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'animations'))
from source_animations import animation_files, build_animation_pages  # noqa: E402
from source_math import attention, backprop, convolution  # noqa: E402


def notebook(name):
    with contextlib.redirect_stdout(io.StringIO()):
        return runpy.run_path(str(ROOT / f'workshops/spring-2026/{name}.py'))['result']


class SourceAnimationTests(unittest.TestCase):
    def test_film_math_matches_page_notebooks_without_slide_rounding(self):
        result = notebook('s13_source_attention')
        scores, weights, output = attention()
        self.assertEqual(scores, result['scores'])
        self.assertEqual(weights, result['weights'])
        self.assertEqual(output, result['output'])
        self.assertEqual(convolution(), notebook('s05_source_convolution')['feature_map'])
        result = notebook('s03')['source_network']
        actual = backprop()
        for key in ('z4', 'z5', 'z6', 'o4', 'o5', 'o6'):
            self.assertAlmostEqual(actual[key], result['forward'][key], places=14)
        self.assertAlmostEqual(actual['e6'], result['source_scaled_gradients']['b6'], places=14)

    def test_film_artifacts_and_source_identity_are_pinned(self):
        files = animation_files(ROOT)
        self.assertIn("assets/media/convolution-code.mp4", files)
        self.assertIn("assets/media/convolution-code.fa.vtt", files)
        originals = {row['session_id']: row for row in json.loads((ROOT / 'data/metadata/spring-2026-slide-identity.json').read_text())['records']}
        films = json.loads((ROOT / 'animations/manifest.json').read_text())['films']
        for film in films:
            self.assertEqual(film['source']['pdf_sha256'], originals[film['source']['session']]['sha256'])
            self.assertEqual(film['render']['resolution'], [1920, 1080])
            self.assertTrue(film['transcript_fa'])
            self.assertGreater(film['duration_seconds'], 10)

    def test_lesson_five_film_pages_use_slide_font_for_titles_and_captions(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build_animation_pages(ROOT, output)
            for film_id in ('convolution', 'convolution-code', 'pooling-s05p48'):
                page = (output / f'animations/{film_id}/index.html').read_text()
                self.assertIn('class="lesson-five-film"', page)
                self.assertIn("font-family:VazirmatnSlide,Arad,sans-serif", page)
                self.assertIn(".lesson-five-film ::cue", page)
