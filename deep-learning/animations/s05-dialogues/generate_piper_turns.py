"""Generate individual draft WAVs using supplied Piper voices; no training.

Requires piper-tts 1.8 and separately supplied voice files and configs. Generated
speech still needs review; model licensing and voice suitability are independent
of a successful execution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import wave

from validate import inspect_scripts


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def generate(models, output):
    from piper import PiperVoice, SynthesisConfig

    names = {'استاد': 'fa_IR-gyro-medium', 'شاگرد': 'fa_IR-mana-medium'}
    voices, hashes = {}, {}
    for speaker, name in names.items():
        model = models / f'{name}.onnx'
        config = models / f'{name}.onnx.json'
        for file in (model, config):
            hashes[file.name] = digest(file)
        voices[speaker] = PiperVoice.load(str(model), config_path=str(config))
    for film in inspect_scripts():
        folder = output / film['id']
        folder.mkdir(parents=True, exist_ok=True)
        for index, turn in enumerate(film['turns'], 1):
            with wave.open(str(folder / f'{index:03}.wav'), 'wb') as wav:
                voices[turn['speaker']].synthesize_wav(
                    turn['text_fa'], wav,
                    syn_config=SynthesisConfig(length_scale=1.1, noise_scale=0.55,
                                               noise_w_scale=0.65))
    (output / 'voice-model-sha256.json').write_text(json.dumps(hashes, indent=2) + '\n')
    return {'models': hashes, 'status': 'draft_audio_requires_review'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.models, args.output), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
