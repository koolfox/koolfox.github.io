import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from prepare_full_audio import prepare


class TimingReviewTests(unittest.TestCase):
    def test_candidate_timings_cannot_masquerade_as_reviewed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / 'script.json'
            script.write_text(json.dumps({'id': 'film', 'title_fa': 'title', 'source': {},
                                          'turns': [{'speaker': 'استاد', 'text_fa': 'text'}]}))
            audio = root / 'audio.wav'
            audio.write_bytes(b'audio')
            timings = root / 'timings.json'
            timings.write_text(json.dumps({'status': 'unreviewed_silence_candidates_not_speaker_boundaries',
                                           'candidate_seconds': [0, 91]}))
            with patch('prepare_full_audio.duration', return_value=91):
                with self.assertRaisesRegex(ValueError, 'not a candidate report'):
                    prepare(script, audio, timings, root / 'output')
                prepare(script, audio, timings, root / 'output', unreviewed=True)
            output = json.loads((root / 'output/film.timeline.json').read_text())
            self.assertEqual(output['caption_alignment'], 'unreviewed_silence_candidates')


if __name__ == '__main__':
    unittest.main()
