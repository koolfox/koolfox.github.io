import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from source_animations import build_animation_pages


class TrackParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tracks = []

    def handle_starttag(self, tag, attrs):
        if tag == 'track':
            self.tracks.append(dict(attrs))


class CaptionDefaultTests(unittest.TestCase):
    def test_s05_is_opt_in_while_s04_remains_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'source'
            (root / 'animations').mkdir(parents=True)
            (root / 'assets/media').mkdir(parents=True)
            films = []
            for session, ident in [('s04', 's04-example'), ('s05', 's05-translation-dialogue')]:
                files = {}
                for field, ext in [('video', '.mp4'), ('captions', '.fa.vtt')]:
                    content = b'WEBVTT\n\n' if field == 'captions' else b'fixture video'
                    rel = f'assets/media/{ident}{ext}'
                    (root / rel).write_bytes(content)
                    files[field] = {'path': rel, 'sha256': hashlib.sha256(content).hexdigest()}
                films.append({'id': ident, 'title_fa': 'نمونه', 'duration_seconds': 91,
                              'publication_status': 'approved', 'transcript_fa': [],
                              'source': {'term': 'spring-2026', 'session': session, 'pages': [5],
                                         'url': 'https://home.cs.colorado.edu/~DrG/Courses/2026-Spring-NN/05-Convolutional-Neural-Networks.pdf',
                                         'pdf_sha256': 'f736f7c4b6be0a031d8faf340a1f5737542a69e74ed59346d9c208028adfcec7'},
                              **files})
            (root / 'animations/manifest.json').write_text(json.dumps({'films': films}))
            output = Path(directory) / 'output'
            build_animation_pages(root, output)
            tracks = {}
            for film in films:
                parser = TrackParser()
                parser.feed((output / 'animations' / film['id'] / 'index.html').read_text())
                self.assertEqual(len(parser.tracks), 1)
                tracks[film['source']['session']] = parser.tracks[0]
            self.assertNotIn('default', tracks['s05'])
            self.assertIn('default', tracks['s04'])
            self.assertEqual(tracks['s05']['srclang'], 'fa')
            self.assertEqual(tracks['s05']['kind'], 'captions')


if __name__ == '__main__':
    unittest.main()
