import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from source_animations import animation_files, build_animation_pages


class ApprovedFilmTests(unittest.TestCase):
    def test_only_approved_present_untampered_assets_are_exposed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'source'
            output = Path(folder) / 'output'
            (root / 'animations').mkdir(parents=True)
            (root / 'assets/media').mkdir(parents=True)
            def record(name, state, files=True):
                ident = f's05-{name}-dialogue'
                values = {}
                for field, ext in [('video', '.mp4'), ('captions', '.fa.vtt')]:
                    rel = f'assets/media/{ident}{ext}'
                    content = (('WEBVTT\n\n' if field == 'captions' else '') + ident + field).encode()
                    if files:
                        (root / rel).write_bytes(content)
                    values[field] = {'path': rel, 'sha256': hashlib.sha256(content).hexdigest()}
                return {'id': ident, 'publication_status': state, 'title_fa': 'نمونه',
                        'source': {'term': 'spring-2026', 'session': 's05', 'pages': [5, 6],
                                   'pdf_sha256': 'f736f7c4b6be0a031d8faf340a1f5737542a69e74ed59346d9c208028adfcec7',
                                   'url': 'https://home.cs.colorado.edu/~DrG/Courses/2026-Spring-NN/05-Convolutional-Neural-Networks.pdf'},
                        'duration_seconds': 100, 'transcript_fa': [], **values}
            good = record('translation', 'approved')
            draft = record('local-features', 'draft')
            missing = record('convolution', 'approved', files=False)
            altered = record('channels', 'approved')
            (root / altered['video']['path']).write_bytes(b'tampered')
            manifest = {'films': [good, draft, missing, altered]}
            (root / 'animations/manifest.json').write_text(json.dumps(manifest))
            files = animation_files(root)
            self.assertIn(good['video']['path'], files)
            for record_ in (draft, missing, altered):
                self.assertNotIn(record_['video']['path'], files)
            build_animation_pages(root, output)
            catalog = json.loads((output / 'animations/approved-s05-films.json').read_text())
            self.assertEqual([f['id'] for f in catalog['films']], [good['id']])
            self.assertTrue((output / 'animations' / good['id'] / 'index.html').exists())
            for record_ in (draft, missing, altered):
                self.assertFalse((output / 'animations' / record_['id'] / 'index.html').exists())


if __name__ == '__main__':
    unittest.main()
