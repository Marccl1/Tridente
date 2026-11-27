"""Construye las props del vídeo (JSON) a partir de selecciones, guion y tiempos de voz."""
from __future__ import annotations

import hashlib
from datetime import datetime

from .. import config
from ..model.markets import MARKETS

FPS = 30
MIN_S, MAX_S = 50.0, 60.0
DAYS = ["LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO", "DOMINGO"]
MONTHS = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
ACCENTS = ["#B8F53D"]  # lima del logotipo PROP DEL DÍA (la variedad la dan fondo, brillo y música)
PATTERNS = ["grid", "diagonal", "dots"]


def initials(name: str) -> str:
    parts = [p for p in name.replace("-", " ").split() if p[:1].isalpha()]
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) > 1 else name[:2].upper()


def date_label(day: str) -> str:
    d = datetime.fromisoformat(day).date()
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def kickoff_hhmm(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(config.TZ).strftime("%H:%M")
    except Exception:
        return ""


def build_props(day: str, picks: list[dict], script: dict, voice: dict, summary: dict, brand: dict,
                audio_src: str, music_src: str | None, sfx: dict | None, demo: bool, version: int = 1) -> dict:
    seed = int(hashlib.sha1(f"{day}-{version}".encode()).hexdigest()[:8], 16)
    duration = min(MAX_S, max(MIN_S, voice["duration"] + 1.6))
    seg_map = {s["name"]: s for s in voice["segments"]}
    segments = []
    for name in ["hook", "intro", "pick1", "pick2", "pick3", "outro"]:
        if name in seg_map:
            s = seg_map[name]
            segments.append({"type": "pick" if name.startswith("pick") else name,
                             "index": int(name[-1]) - 1 if name.startswith("pick") else None,
                             "start": s["start"], "end": s["end"]})
    if segments:
        segments[-1]["end"] = duration  # el cierre dura hasta el final
    vp = []
    for p in picks:
        mk = MARKETS[p["market"]]
        f = p["facts"]
        vp.append({
            "rank": p.get("rank"), "player": p["player_name"], "initials": initials(p["player_name"]),
            "number": p.get("number"), "team": p["team"], "teamCode": p.get("team_code") or p["team"][:3].upper(),
            "teamColor": p.get("team_color") or "#2B3550", "opponent": p["opponent"],
            "competition": p["competition"], "kickoff": kickoff_hhmm(p["kickoff"]), "isHome": p["is_home"],
            "selection": p["selection_text"], "market": p["market"], "marketLabel": mk.label,
            "line": p["line"], "binary": mk.binary, "probPct": round(p["prob"] * 100),
            "fairOdds": p["fair_odds"], "minValueOdds": p["min_value_odds"], "refOdds": p.get("ref_odds"),
            "hits5": p["hit_rates"]["l5"], "hits10": p["hit_rates"]["l10"], "hits20": p["hit_rates"]["l20"],
            "last10": p["last10_values"], "last10Opp": p.get("last10_opponents", []),
            "per90": f["per90"], "posAvg": f["pos_avg"], "oppValue": f.get("opp_val"), "oppAvg": f.get("opp_avg"),
            "venuePer90": f.get("venue_per90"), "expMin": f.get("exp_min"),
            "conditional": p.get("conditional", False), "photo": p.get("photo_url"),
        })
    return {
        "fps": FPS, "durationInFrames": int(round(duration * FPS)), "seed": seed,
        "accent": ACCENTS[seed % len(ACCENTS)], "pattern": PATTERNS[(seed // 7) % len(PATTERNS)],
        "brand": brand, "demo": demo, "dateLabel": date_label(day),
        "competitions": sorted({p["competition"] for p in picks}),
        "summary": {"fixtures": summary.get("fixtures", 0), "players": summary.get("players_evaluated", 0),
                    "lines": summary.get("lines_evaluated", 0)},
        "hook": script["hook"], "segments": segments, "words": voice["words"], "picks": vp,
        "audio": audio_src, "music": music_src, "musicVolume": 0.10, "sfx": sfx or {},
        "disclaimer": "+18 · Juega con responsabilidad · jugarbien.es",
    }
