"""Design Hedda's voice from a text description with Qwen3-TTS VoiceDesign (mlx-audio).

The takes become the reference clip for Drama 3 (galley-v2 tools/say), which voices the lines.

  ~/workspace/resources/voicedesign/.venv/bin/python characters/hedda/design_voice.py OUT_DIR [--takes 4]
"""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from mlx_audio.tts.utils import load_model

MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"

VOICES = {
    "smoke": "An old woman in her late sixties with a very deep, smoky, gravelly alto voice, hoarse from forty "
             "years over a smoking hearth. She speaks slowly and deliberately with a broad rural northern English "
             "burr, savouring each word, dry and mocking, with a low rattling chuckle. Close to the microphone, dry room.",
    "crow": "A wiry old woman around seventy with a cracked, reedy, slightly nasal voice and a rasp, quick and sharp, "
            "full of sly amusement, rolling her r's in a West Country accent, sometimes dropping to a conspiratorial "
            "near-whisper. Close to the microphone, dry room.",
    "bear": "A big, broad-chested woman in her fifties with a booming, warm, chesty contralto, a thick Scots accent, "
            "a laugh always waiting at the back of her throat, bossy and generous at once, speaking with relish. "
            "Close to the microphone, dry room.",
}

# The reference transcript later handed to Drama 3; it should cover many sounds and some feeling.
TEXT = ("Shut that door, you're letting the rain in on my bread. Sit. No, not there, that's the cat's. "
        "You want soup, you wait like the rest of them. Eleven men and not one of them can boil water without "
        "praying over it. Ha. Now, what is it you're really after?")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--takes", type=int, default=3)
    ap.add_argument("--voice", action="append", help="voice key (default: all)")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    model = load_model(MODEL)
    for key in a.voice or VOICES:
        for t in range(a.takes):
            chunks = [np.array(r.audio) for r in model.generate_voice_design(
                text=TEXT, language="English", instruct=VOICES[key], temperature=0.9)]
            audio = np.concatenate(chunks)
            path = a.out / f"{key}_t{t + 1}.wav"
            sf.write(path, audio, model.sample_rate)
            print(path, f"{len(audio) / model.sample_rate:.1f}s", flush=True)


if __name__ == "__main__":
    main()
