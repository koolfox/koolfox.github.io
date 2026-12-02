"""Suggest turn boundaries from pauses; suggestions must be reviewed by listening.

This is not speaker recognition. A pause may occur inside a turn or be absent
between speakers, so output is deliberately incompatible with prepare_full_audio.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

from prepare_timeline import duration


def candidates(log, count):
    starts = []
    pauses = []
    for line in log.splitlines():
        start = re.search(r'silence_start:\s*([0-9.]+)', line)
        end = re.search(r'silence_end:\s*([0-9.]+)', line)
        if start:
            starts.append(float(start.group(1)))
        if end and starts:
            begin = starts.pop(0)
            finish = float(end.group(1))
            if finish > begin:
                pauses.append((finish - begin, (begin + finish) / 2))
    if len(pauses) < count:
        raise ValueError(f'Only {len(pauses)} pauses found; {count} boundaries needed')
    return sorted(mid for _, mid in sorted(pauses, reverse=True)[:count])


def propose(audio, turns):
    result = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(audio),
                             '-af', 'silencedetect=noise=-35dB:d=0.25', '-f', 'null', '-'],
                            capture_output=True, text=True, check=True)
    measured = duration(audio)
    boundaries = [0, *candidates(result.stderr, turns - 1), measured]
    if any(a >= b for a, b in zip(boundaries, boundaries[1:])):
        raise ValueError('Detected invalid ordering; inspect recording manually')
    return {'status': 'unreviewed_silence_candidates_not_speaker_boundaries',
            'candidate_seconds': boundaries,
            'instruction': 'Listen to every turn and save corrected boundaries as a JSON array.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audio', type=Path, required=True)
    parser.add_argument('--turns', type=int, default=10)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = propose(args.audio, args.turns)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
