"""Validate the seven source-bound scripts and optional finished media.

Script validation is not scientific approval, listening review or video completion.
Use --media-dir only after rendering; each video must have an actual audio stream,
exceed 90 seconds, and provide a nonempty Persian WebVTT file.
"""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
IDS = {
    'translation', 'local-features', 'convolution', 'channels',
    'pooling', 'training', 'lenet',
}


def inspect_scripts():
    scripts = []
    for name in sorted(IDS):
        path = ROOT / f'{name}.json'
        data = json.loads(path.read_text())
        assert data['id'] == f's05-{name}-dialogue', path
        assert data['source']['session'] == 's05', path
        assert data['minimum_duration_seconds_exclusive'] == 90, path
        assert data['source']['pages'] == list(range(
            data['source']['pages'][0], data['source']['pages'][-1] + 1)), path
        assert len(data['turns']) >= 10, path
        assert {turn['speaker'] for turn in data['turns']} == {'استاد', 'شاگرد'}, path
        assert all(turn['text_fa'].strip() and turn['visual_action_fa'].strip()
                   and turn['source_page'] in data['source']['pages']
                   for turn in data['turns']), path
        assert all(len(turn['source_pages']) == 2
                   and turn['source_pages'][0] <= turn['source_page'] <= turn['source_pages'][1]
                   and all(page in data['source']['pages'] for page in turn['source_pages'])
                   for turn in data['turns']), f'{path}: turn page range mismatch'
        scripts.append(data)
    return scripts


def inspect_media(directory, scripts):
    results = []
    for film in scripts:
        video = directory / f"{film['id']}.mp4"
        captions = directory / f"{film['id']}.fa.vtt"
        probe = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-show_entries',
            'format=duration:stream=codec_type,width,height', '-of', 'json',
            str(video),
        ], text=True))
        duration = float(probe['format']['duration'])
        assert duration > 90, f'{video}: {duration}s is not above 90s'
        streams = probe['streams']
        assert any(s['codec_type'] == 'audio' for s in streams), f'{video}: no audio'
        assert any(s['codec_type'] == 'video' and s.get('width') == 1920
                   and s.get('height') == 1080 for s in streams), video
        text = captions.read_text()
        assert text.startswith('WEBVTT') and '-->' in text, captions
        assert 'استاد' in text and 'شاگرد' in text, captions
        results.append({'id': film['id'], 'duration_seconds': duration,
                        'technical_media_gate': 'passed',
                        'scientific_and_listening_review': 'not_established'})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--media-dir', type=Path)
    args = parser.parse_args()
    scripts = inspect_scripts()
    report = {'scripts': len(scripts), 'status': 'draft_scripts_validated',
              'completed_videos': 0}
    if args.media_dir:
        report['media'] = inspect_media(args.media_dir, scripts)
        report['status'] = 'technical_media_gate_passed_review_still_required'
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
