"""Produce one aligned PCM file per spoken line with an openly available Piper voice."""
import argparse
import json
import wave
from pathlib import Path

from piper_tts import PiperVoice, SynthesisConfig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--script', type=Path, default=Path(__file__).with_name('narration.json'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    voice = PiperVoice.load(args.model)
    cfg = SynthesisConfig(length_scale=.93, noise_scale=.44, noise_w_scale=.55)
    for scene in json.loads(args.script.read_text()):
        for i, line in enumerate(scene['lines']):
            spoken = line.replace('FlyWire','Fly Wire')
            # Spoken numbers avoid locale-specific grouping from the speech front end.
            spoken = spoken.replace('4,337','four thousand three hundred thirty seven').replace(
                '46,665','forty six thousand six hundred sixty five').replace('ARM processor','arm processor')
            with wave.open(str(args.out/f"{scene['id']}-{i}.wav"), 'wb') as wav:
                voice.synthesize_wav(spoken, wav, syn_config=cfg)


if __name__ == '__main__':
    main()
