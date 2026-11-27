"""Genera UNA VEZ la biblioteca de música y efectos con ElevenLabs (uso comercial
incluido en los planes de pago). Los archivos quedan en assets/ y se suben al repo.

  python scripts/generate_audio_assets.py --music 4 --sfx

Coste aproximado: la música consume créditos por minuto generado; 4 pistas de 60 s
es un gasto único. Revisa los términos de tu plan antes de usar la música."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import config  # noqa: E402
from pipeline.http import request  # noqa: E402

MUSIC_PROMPTS = [
    "Instrumental minimal trap beat for a sports analysis video, 128 bpm, deep sub bass, crisp hi-hats, "
    "subtle synth plucks, confident and modern, no vocals, steady energy, leaves room for a voiceover",
    "Instrumental dark electronic pulse, 120 bpm, tight drums, airy pads, tense but controlled, no vocals, "
    "background music for fast data-driven football content",
    "Instrumental upbeat future garage groove, 132 bpm, shuffled drums, warm bass, light chords, no vocals, "
    "energetic but understated under a spoken voice",
    "Instrumental cinematic hybrid percussion loop, 110 bpm, punchy toms, low drones, rising tension, no vocals, "
    "sports broadcast feel, mixed for voiceover",
]
SFX = {
    "whoosh": ("fast clean whoosh transition, short, modern UI motion graphics", 0.6),
    "tick": ("single soft digital tick, UI counter sound, very short", 0.5),
    "impact": ("short deep cinematic hit with subtle sub boom, sports graphics reveal", 1.0),
}


def h():
    if not config.ELEVENLABS_API_KEY:
        sys.exit("Falta ELEVENLABS_API_KEY")
    return {"xi-api-key": config.ELEVENLABS_API_KEY}


def music(n: int) -> None:
    out = config.ROOT / "assets" / "music"
    out.mkdir(parents=True, exist_ok=True)
    for i, prompt in enumerate(MUSIC_PROMPTS[:n], 1):
        r = request("POST", "https://api.elevenlabs.io/v1/music", headers=h(), timeout=300,
                    json={"prompt": prompt, "music_length_ms": 62_000})
        (out / f"track{i:02d}.mp3").write_bytes(r.content)
        print("música:", out / f"track{i:02d}.mp3")


def sfx() -> None:
    out = config.ROOT / "assets" / "sfx"
    out.mkdir(parents=True, exist_ok=True)
    for name, (text, dur) in SFX.items():
        r = request("POST", "https://api.elevenlabs.io/v1/sound-generation", headers=h(), timeout=120,
                    json={"text": text, "duration_seconds": dur, "prompt_influence": 0.6})
        (out / f"{name}.mp3").write_bytes(r.content)
        print("sfx:", out / f"{name}.mp3")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--music", type=int, default=0)
    ap.add_argument("--sfx", action="store_true")
    a = ap.parse_args()
    if a.music:
        music(a.music)
    if a.sfx:
        sfx()
