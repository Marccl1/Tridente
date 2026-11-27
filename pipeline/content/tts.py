"""Narración con ElevenLabs (endpoint oficial /with-timestamps).

* Devuelve el audio y los tiempos de cada palabra, que sincronizan subtítulos y escenas.
* Los subtítulos muestran el texto original; a la voz se le envía una versión "hablada":
  números en letra ("1,5" → "uno coma cinco", "78%" → "setenta y ocho por ciento") y
  nombres extranjeros con pronunciación adaptada (diccionario editable desde el panel).
* Sin clave (modo demo/tests) genera audio silencioso con tiempos estimados."""
from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path

from num2words import num2words

from .. import config, log
from ..http import request

SEG_ORDER = ["hook", "intro", "pick1", "pick2", "pick3", "outro"]


def load_pronunciations(extra: dict | None = None) -> dict[str, str]:
    base = {}
    f = config.ROOT / "assets" / "pronunciations.json"
    if f.exists():
        base = json.loads(f.read_text(encoding="utf-8"))
    base.update(extra or {})
    return {k.lower(): v for k, v in base.items()}


def _num(n: str) -> str:
    n = n.replace(".", ",")
    if "," in n:
        a, b = n.split(",", 1)
        dec = num2words(int(b), lang="es") if not b.startswith("0") else " ".join(num2words(int(c), lang="es") for c in b)
        return f"{num2words(int(a), lang='es')} coma {dec}"
    return num2words(int(n), lang="es")


def speakable(word: str, pron: dict[str, str]) -> str:
    """Convierte una palabra mostrada en su forma hablada."""
    m = re.match(r"^([¿¡(\"«]*)(.*?)([.,;:!?)\"»]*)$", word)
    pre, core, post = m.groups() if m else ("", word, "")
    low = core.lower()
    if low in pron:
        return pre + pron[low] + post
    if re.fullmatch(r"\d+(?:[.,]\d+)?%", core):
        return pre + _num(core[:-1]) + " por ciento" + post
    if re.fullmatch(r"\d{1,2}:\d{2}", core):
        h, mi = map(int, core.split(":"))
        h12 = h % 12 or 12
        t = ("la una" if h12 == 1 else f"las {num2words(h12, lang='es')}")
        t += "" if mi == 0 else (" y media" if mi == 30 else f" y {num2words(mi, lang='es')}")
        return pre + t + post
    if re.fullmatch(r"\d+(?:[.,]\d+)?", core):
        return pre + _num(core) + post
    if re.fullmatch(r"\d+/\d+", core):
        a, b = core.split("/")
        return pre + f"{_num(a)} de {_num(b)}" + post
    return word


def build_tokens(segments: list[tuple[str, str]], pron: dict[str, str]):
    """Devuelve (texto_tts, tokens) con la posición de cada palabra en el texto enviado."""
    tokens, parts, pos = [], [], 0
    for seg, text in segments:
        for w in text.split():
            spoken = speakable(w, pron)
            start = pos
            parts.append(spoken)
            pos += len(spoken)
            tokens.append({"t": w, "seg": seg, "c0": start, "c1": pos})
            parts.append(" ")
            pos += 1
    return "".join(parts).rstrip(), tokens


def _estimate_alignment(tokens: list[dict]) -> tuple[list[dict], float]:
    """Tiempos aproximados (~3 palabras habladas/s) para pruebas sin ElevenLabs."""
    t, out = 0.25, []
    for tok in tokens:
        spoken = speakable(tok["t"], {})
        dur = 0.16 * len(spoken.split()) + 0.03 * len(spoken)  # ≈2,4 palabras/s medido con ElevenLabs
        out.append({"t": tok["t"], "seg": tok["seg"], "s": round(t, 3), "e": round(t + dur, 3)})
        t += dur + 0.04
        if tok["t"][-1:] in ".?!":
            t += 0.28
        elif tok["t"][-1:] in ",;:":
            t += 0.12
    return out, t + 0.3


def _silence(path: Path, seconds: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{seconds:.2f}", "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)


def synthesize(segments: list[tuple[str, str]], out_mp3: Path, voice: dict, pron_extra: dict | None = None,
               speed_override: float | None = None) -> dict:
    pron = load_pronunciations(pron_extra)
    text, tokens = build_tokens(segments, pron)

    voice_id = voice.get("voice_id") or config.ELEVENLABS_VOICE_ID  # settings.json manda sobre el secreto
    if not (config.ELEVENLABS_API_KEY and voice_id):
        words, dur = _estimate_alignment(tokens)
        _silence(out_mp3, dur)
        log.event("voice", "ElevenLabs no configurado: audio silencioso con tiempos estimados (solo pruebas)", "warn")
        return _package(words, dur, text, estimated=True)

    # Caché de voz: si el mismo texto ya se narró con la misma voz y ajustes, no se gastan créditos
    import hashlib
    import shutil
    cache_dir = config.WORK / "localdb" / "tts"
    cache_dir.mkdir(parents=True, exist_ok=True)

    vs = {"stability": voice.get("stability", 0.38), "similarity_boost": voice.get("similarity_boost", 0.8),
          "style": voice.get("style", 0.32), "use_speaker_boost": voice.get("use_speaker_boost", True),
          "speed": speed_override or voice.get("speed", 1.06)}
    body = {"text": text, "model_id": voice.get("model_id", "eleven_multilingual_v2"), "voice_settings": vs}
    if voice.get("language_code", "es"):
        body["language_code"] = voice.get("language_code", "es")
    key = hashlib.sha1(json.dumps([text, voice_id, body["model_id"], vs], sort_keys=True).encode()).hexdigest()[:20]
    hit_mp3, hit_json = cache_dir / f"{key}.mp3", cache_dir / f"{key}.json"
    if hit_mp3.exists() and hit_json.exists():
        shutil.copy(hit_mp3, out_mp3)
        cached_v = json.loads(hit_json.read_text())
        log.event("voice", "Narración reutilizada de la caché (0 créditos)")
        return _package(cached_v["words"], cached_v["duration"], text, estimated=False)
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format={voice.get('output_format', 'mp3_44100_128')}"
    try:
        r = request("POST", url, headers={"xi-api-key": config.ELEVENLABS_API_KEY}, json=body, timeout=180, retries=3).json()
    except Exception as e:
        if "language_code" in str(e) and "language_code" in body:  # algunos modelos no aceptan language_code
            body.pop("language_code")
            r = request("POST", url, headers={"xi-api-key": config.ELEVENLABS_API_KEY}, json=body, timeout=180).json()
        else:
            raise
    out_mp3.write_bytes(base64.b64decode(r["audio_base64"]))
    normalize_loudness(out_mp3)
    log.usage("elevenlabs", len(text), "characters", len(text) * config.PRICES["elevenlabs_char"])

    al = r.get("alignment") or r.get("normalized_alignment")
    starts, ends = al["character_start_times_seconds"], al["character_end_times_seconds"]
    words = []
    for tok in tokens:
        c0, c1 = tok["c0"], min(tok["c1"], len(starts)) - 1
        if c0 >= len(starts):
            break
        words.append({"t": tok["t"], "seg": tok["seg"], "s": round(starts[c0], 3), "e": round(ends[max(c0, c1)], 3)})
    dur = probe_duration(out_mp3)
    shutil.copy(out_mp3, hit_mp3)
    hit_json.write_text(json.dumps({"words": words, "duration": dur}))
    return _package(words, dur, text, estimated=False)


def _package(words, dur, text, estimated):
    segs = {}
    for w in words:
        s = segs.setdefault(w["seg"], {"name": w["seg"], "start": w["s"], "end": w["e"]})
        s["end"] = w["e"]
    ordered = [segs[k] for k in SEG_ORDER if k in segs]
    for a, b in zip(ordered, ordered[1:]):  # sin huecos entre segmentos
        mid = (a["end"] + b["start"]) / 2
        a["end"], b["start"] = round(mid, 3), round(mid, 3)
    if ordered:
        ordered[0]["start"] = 0.0
        ordered[-1]["end"] = round(dur, 3)
    return {"words": words, "segments": ordered, "duration": round(dur, 3), "tts_text": text, "estimated": estimated}


def normalize_loudness(path: Path) -> None:
    """Sube la voz a -15 LUFS (volumen estándar de Reels) sin saturar."""
    tmp = path.with_suffix(".norm.mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af",
                    "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(tmp)],
                   check=True)
    tmp.replace(path)


def probe_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)
