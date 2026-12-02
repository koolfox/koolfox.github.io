"""Checks source identity and page manifest before remote rendering."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from prepare_source_pages import prepare


class SourcePageTests(unittest.TestCase):
    def test_rendered_pages_are_deduplicated_and_hashed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pdf = root / 'source.pdf'
            pdf.write_bytes(b'pdf')
            scripts = root / 'scripts'
            scripts.mkdir()
            sha = hashlib.sha256(b'pdf').hexdigest()
            (scripts / 'film.json').write_text(json.dumps({
                'source': {'pdf_sha256': sha},
                'turns': [{'source_page': 4}, {'source_page': 4}, {'source_page': 7}],
            }))
            def render(args, **kwargs):
                Path(args[-1] + '.png').write_bytes(('page ' + args[2]).encode())
            with patch('prepare_source_pages.subprocess.run', side_effect=render) as run:
                manifest = prepare(pdf, root / 'out', scripts)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(set(manifest['page_image_sha256']), {'4', '7'})
            self.assertEqual(manifest['page_image_sha256']['4'], hashlib.sha256(b'page 4').hexdigest())
            self.assertEqual(json.loads((root / 'out/manifest.json').read_text()), manifest)

    def test_mismatched_pdf_fails_before_render(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pdf = root / 'source.pdf'
            pdf.write_bytes(b'changed')
            (root / 'film.json').write_text(json.dumps({
                'source': {'pdf_sha256': 'original'}, 'turns': [{'source_page': 1}],
            }))
            with patch('prepare_source_pages.subprocess.run') as run:
                with self.assertRaisesRegex(ValueError, 'hash differs'):
                    prepare(pdf, root / 'out', root)
                run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
