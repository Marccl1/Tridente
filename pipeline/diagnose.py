"""Diagnóstico de API-Football: qué permite tu plan y a qué hora se generará el próximo vídeo.
Uso: python -m pipeline.run --step diagnose   (gasta unas 6 peticiones)"""
from __future__ import annotations

import html
from datetime import datetime, timedelta

from . import competitions, config, notify
from .db import get_settings
from .providers import api_football as af


def run() -> str:
    lines = ["🩺 <b>Diagnóstico API-Football</b>"]
    s = get_settings()
    try:
        st = af._get("/status", {})
        st = st if isinstance(st, dict) else (st[0] if st else {})
        sub, req = st.get("subscription", {}), st.get("requests", {})
        lines.append(f"Plan: {sub.get('plan')} · peticiones hoy {req.get('current')}/{req.get('limit_day')}")
    except Exception as e:
        lines.append(f"❌ Estado: {e}")
    now = datetime.now(config.TZ)
    sample = None
    for offset in (0, 1):
        day = (now + timedelta(days=offset)).date()
        try:
            fxs = af.fixtures_on(day.isoformat())
            rel = [f for f in fxs if f["league"]["id"] in competitions.leagues_for(day, s.get("extra_league_ids"))]
            up = [f for f in rel if f["fixture"]["status"]["short"] in ("NS", "TBD")]
            first = min((f["fixture"]["date"] for f in up), default=None)
            txt = f"{'Hoy' if offset == 0 else 'Mañana'} ({day}): {len(fxs)} partidos en total, {len(rel)} de tus competiciones, {len(up)} por jugar"
            if first:
                k = datetime.fromisoformat(first).astimezone(config.TZ)
                hour = int(s.get("generation_hour", 10))
                target = max(8, min(hour, int((k - timedelta(hours=float(s.get('lead_hours', 3)))).hour)))
                txt += f"; primero a las {k:%H:%M} → vídeo hacia las {target}:07"
            lines.append(txt)
            if up and sample is None:
                sample = up[0]
        except Exception as e:
            lines.append(f"❌ Partidos {day}: {e}")
    if sample:
        tid = sample["teams"]["home"]["id"]
        lines.append(f"Prueba con {sample['teams']['home']['name']}:")
        ids = []
        try:
            last = af.team_last_fixtures(tid, int(s.get("history_matches") or 10))
            ids = [f["fixture"]["id"] for f in last if f["fixture"]["status"]["short"] in ("FT", "AET", "PEN")]
            via = "temporada completa (plan gratis)" if af._last_blocked else "parámetro last"
            lines.append(f"{'✅' if ids else '⚠️'} Historial: {len(ids)} partidos terminados · vía {via}")
        except Exception as e:
            lines.append(f"❌ Historial: {e}")
        if ids:
            try:
                det = af.fixture_details(ids[:3])
                n = sum(len(d["players"]) for d in det.values())
                acts = sum(p["shots"] + p["fouls_committed"] + p["tackles"] for d in det.values() for p in d["players"])
                lines.append(("✅" if n and acts else "⚠️") + f" Estadísticas de jugadores: {n} filas en {len(det)} partidos")
            except Exception as e:
                lines.append(f"❌ Estadísticas de jugadores: {e}")
        try:
            af.injuries(sample["fixture"]["id"])
            lines.append("✅ Lesiones y sanciones")
        except Exception as e:
            lines.append(f"❌ Lesiones: {e}")
    af.flush_usage()
    msg = "\n".join(html.escape(l) if not l.startswith("🩺") else l for l in lines)
    notify.text(msg)
    print(msg)
    return msg
