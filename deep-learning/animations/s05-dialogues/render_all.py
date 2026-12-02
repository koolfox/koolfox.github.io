"""Render selected lesson-five drafts on a machine with FFmpeg, Poppler and Chromium.

Provide ten real narration WAVs per film under AUDIO/<film-id>/001.wav ... .
The resulting media is draft output, pending scientific and visual review.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from prepare_source_pages import prepare as prepare_pages
from prepare_timeline import prepare as prepare_timeline
from prepare_full_audio import prepare as prepare_full_audio
from validate import inspect_media, inspect_scripts

HERE = Path(__file__).resolve().parent


def render_all(pdf, audio, work, site, timings=None, selected=None):
    films = inspect_scripts()
    if selected:
        known = {film['id'] for film in films}
        unknown = set(selected) - known
        if unknown:
            raise ValueError(f'Unknown film IDs: {sorted(unknown)}')
        films = [film for film in films if film['id'] in selected]
    # Check all selected inputs before generating any media.
    for film in films:
        name = film['id']
        paths = ([audio / f'{name}.wav', timings / f'{name}.json'] if timings else
                 [audio / name / f'{number:03}.wav'
                  for number, _ in enumerate(film['turns'], 1)])
        for path in paths:
            if not path.is_file():
                raise FileNotFoundError(f'Missing narration input: {path}')
    pages = work / 'source-pages'
    timelines = work / 'timelines'
    media = work / 'media'
    media.mkdir(parents=True, exist_ok=True)
    for film in films:
        script = HERE / (film['id'].removeprefix('s05-').removesuffix('-dialogue') + '.json')
        if timings:
            prepare_full_audio(script, audio / f"{film['id']}.wav",
                               timings / f"{film['id']}.json", timelines)
        else:
            prepare_timeline(script, audio, timelines)
    prepare_pages(pdf, pages, films=films)
    for film in films:
        name = film['id']
        subprocess.run(['node', str(HERE / 'render.mjs'), str(timelines / f'{name}.timeline.json'),
                        str(pages), str(work / 'frames' / name), site], check=True)
        shutil.copy2(work / 'frames' / name / f'{name}.mp4', media / f'{name}.mp4')
        shutil.copy2(timelines / f'{name}.fa.vtt', media / f'{name}.fa.vtt')
    report = inspect_media(media, films)
    (work / 'technical-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pdf', 'audio', 'work'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--site', required=True, help='URL of locally served checked-out site')
    parser.add_argument('--timings', type=Path, help='Reviewed boundaries for whole-film audio')
    parser.add_argument('--film', action='append', help='Render one film ID; repeat to select more')
    args = parser.parse_args()
    print(json.dumps(render_all(args.pdf, args.audio, args.work, args.site, args.timings, args.film), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
