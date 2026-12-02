"""Render only the source pages used by lesson-five films and record hashes.

Run on the rendering machine. The original PDF is checked against every script
before any page is rendered; generated page hashes are consumed by render.mjs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(pdf, output, scripts=HERE, films=None):
    if films is None:
        films = [json.loads(path.read_text()) for path in sorted(scripts.glob('*.json'))]
    if not films:
        raise ValueError('No lesson scripts found')
    actual = digest(pdf)
    if any(film['source']['pdf_sha256'] != actual for film in films):
        raise ValueError('Source PDF hash differs from one or more scripts')
    pages = sorted({turn['source_page'] for film in films for turn in film['turns']})
    if any(not isinstance(page, int) or page < 1 for page in pages):
        raise ValueError('Source pages must be positive integers')
    output.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for page in pages:
        target = output / f'{page:03}.png'
        subprocess.run(['pdftoppm', '-f', str(page), '-l', str(page), '-singlefile',
                        '-png', '-r', '120', str(pdf), str(target.with_suffix(''))],
                       check=True, stdout=subprocess.DEVNULL)
        if not target.is_file():
            raise RuntimeError(f'Page {page} was not rendered')
        hashes[str(page)] = digest(target)
    manifest = {'source_sha256': actual, 'page_image_sha256': hashes}
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.pdf, args.output), indent=2))


if __name__ == '__main__':
    main()
