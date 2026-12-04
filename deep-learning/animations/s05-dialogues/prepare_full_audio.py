"""Prepare measured whole-film audio with manually reviewed turn boundaries.

Usage: --script convolution.json --audio narration.wav --timings boundaries.json
       --output STAGE. boundaries.json is [0, end_turn_1, ... end_turn_10].
Do not estimate these boundaries from word counts: listen and mark actual turns.
"""
import argparse
import hashlib
import json
from pathlib import Path
from prepare_timeline import duration, stamp


def prepare(script_path, audio, timing_path, output, *, unreviewed=False):
    script = json.loads(script_path.read_text())
    boundaries = json.loads(timing_path.read_text())
    candidate_status = boundaries.get('status') if isinstance(boundaries, dict) else None
    if unreviewed:
        if not isinstance(boundaries, dict) or boundaries.get('status') not in {'unreviewed_silence_candidates_not_speaker_boundaries', 'unreviewed_whisper_candidates_not_speaker_boundaries'}:
            raise ValueError('Expected an explicit unreviewed silence-candidate report')
        boundaries = boundaries['candidate_seconds']
    elif not isinstance(boundaries, list):
        raise ValueError('Reviewed boundaries must be an array, not a candidate report')
    measured = duration(audio)
    if measured <= 90:
        raise ValueError('Actual audio must exceed 90 seconds; no stretching or padding')
    if len(boundaries) != len(script['turns']) + 1 or boundaries[0] != 0:
        raise ValueError('Provide zero plus one actual end boundary for every turn')
    if any(not isinstance(t, (int, float)) for t in boundaries):
        raise ValueError('Boundaries must be numeric seconds')
    if any(a >= b for a, b in zip(boundaries, boundaries[1:])):
        raise ValueError('Boundaries must increase strictly')
    if abs(boundaries[-1] - measured) > 0.15:
        raise ValueError(f'Final boundary must match measured audio length {measured}')
    timeline = {key: script[key] for key in ('id', 'title_fa', 'source')}
    timeline.update(duration_seconds=measured, audio_path=str(audio.resolve()),
                    audio_sha256=hashlib.sha256(audio.read_bytes()).hexdigest(),
                    script_sha256=hashlib.sha256(script_path.read_bytes()).hexdigest(),
                    caption_alignment=(('unreviewed_whisper_candidates' if candidate_status == 'unreviewed_whisper_candidates_not_speaker_boundaries' else 'unreviewed_silence_candidates') if unreviewed else 'manually_marked_turn_boundaries'), turns=[])
    captions = ['WEBVTT', '']
    for index, turn in enumerate(script['turns']):
        start, end = boundaries[index:index+2]
        timeline['turns'].append(dict(turn, number=index+1, start_seconds=start,
                                      end_seconds=end))
        captions.extend([f'{stamp(start)} --> {stamp(end)}',
                         f"{turn['speaker']}: {turn['text_fa']}", ''])
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{script['id']}.timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2)+'\n')
    (output / f"{script['id']}.fa.vtt").write_text('\n'.join(captions))
    return {'id': script['id'], 'duration_seconds': measured,
            'turns': len(timeline['turns']), 'status': 'ready_for_draft_render'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('script', 'audio', 'timings', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--unreviewed-candidates', action='store_true',
                        help='Generate an explicitly unreviewed draft from silence suggestions')
    args = parser.parse_args()
    print(json.dumps(prepare(args.script,args.audio,args.timings,args.output,
                             unreviewed=args.unreviewed_candidates),ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
