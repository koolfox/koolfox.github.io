"""Align a dialogue to ten separately recorded turns, without invented timings.

Expected audio directory: <audio-dir>/<film-id>/001.wav ... 010.wav.
All voices must be generated from the corresponding exact text_fa first.
Only measured audio duration establishes the narration timeline. This creates
small timeline/caption files; actual rendering belongs on a remote runner.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent


def stamp(seconds):
    value = round(seconds * 1000)
    return f'{value // 3600000:02}:{value // 60000 % 60:02}:{value // 1000 % 60:02}.{value % 1000:03}'


def duration(path):
    probe = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type',
        '-of', 'json', str(path)], text=True))
    if not any(stream['codec_type'] == 'audio' for stream in probe['streams']):
        raise ValueError(f'No audio: {path}')
    value = float(probe['format']['duration'])
    if value <= 0:
        raise ValueError(f'Empty turn: {path}')
    return value


def prepare(script_path, audio_root, output):
    script = json.loads(script_path.read_text())
    elapsed = 0.0
    turns, captions = [], ['WEBVTT', '']
    for index, turn in enumerate(script['turns'], 1):
        audio = audio_root / script['id'] / f'{index:03}.wav'
        seconds = duration(audio)
        if len(turn['text_fa'].split()) / seconds > 5:
            raise ValueError(f'Audio too short for script turn {index}: verify exact narration')
        record = dict(turn, number=index, start_seconds=elapsed,
                      end_seconds=elapsed + seconds, audio_path=str(audio.resolve()),
                      audio_sha256=hashlib.sha256(audio.read_bytes()).hexdigest())
        turns.append(record)
        # Split captions at punctuation, never crossing a speaker/turn boundary.
        clauses = [part.strip() for part in turn['text_fa'].replace('؟', '؟|').replace('. ', '.|').split('|') if part.strip()]
        weights = [len(part.split()) for part in clauses]
        cursor = elapsed
        for clause, weight in zip(clauses, weights):
            end = cursor + seconds * weight / sum(weights)
            captions.extend([f'{stamp(cursor)} --> {stamp(end)}', f"{turn['speaker']}: {clause}", ''])
            cursor = end
        elapsed += seconds
    if elapsed <= script['minimum_duration_seconds_exclusive']:
        raise ValueError(f"{script['id']}: actual narration is {elapsed:.3f}s, must exceed 90s; extend explanation and re-record")
    output.mkdir(parents=True, exist_ok=True)
    timeline = {'id': script['id'], 'title_fa': script['title_fa'],
                'source': script['source'], 'duration_seconds': elapsed,
                'script_sha256': hashlib.sha256(script_path.read_bytes()).hexdigest(),
                'caption_alignment': 'measured_turn_boundaries_clause_timings_proportional_review_required',
                'turns': turns}
    (output / f"{script['id']}.timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + '\n')
    (output / f"{script['id']}.fa.vtt").write_text('\n'.join(captions))
    return {'id': script['id'], 'measured_duration_seconds': elapsed, 'turns': len(turns)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audio-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps([prepare(path, args.audio_dir, args.output)
                      for path in sorted(ROOT.glob('*.json'))], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
