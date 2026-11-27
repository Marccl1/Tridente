"""Planificador (se ejecuta cada 30 min desde GitHub Actions).

Decide, en hora de Madrid, si toca: generar el contenido del día, verificar
alineaciones de selecciones condicionadas o liquidar resultados. Escribe las
decisiones en $GITHUB_OUTPUT para que el workflow lance los trabajos necesarios."""
from __future__ import annotations

import os
from datetime import datetime, timedelta

from . import competitions, config, log, notify, steps
from .db import LocalDB, get_db, get_settings
from .sources import LiveSource


def _dt(iso: str) -> datetime:
    return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(config.TZ)


def first_relevant_kickoff(day: str, settings: dict) -> datetime | None:
    try:
        fxs = LiveSource().day_fixtures(day, competitions.leagues_for(datetime.fromisoformat(day).date(),
                                                                       settings.get("extra_league_ids")))
    except Exception as e:
        log.event("scheduler", f"No se pudo consultar el calendario: {e}", "warn")
        return None
    return min((_dt(f["kickoff"]) for f in fxs), default=None) if fxs else None


def decide(now: datetime | None = None) -> dict:
    now = now or datetime.now(config.TZ)
    day = now.date().isoformat()
    s = get_settings()
    out = {"generate": False, "verify_run": "", "settle": False, "cleanup": False, "reason": ""}

    if now.hour == 9 and now.minute < 30:
        out["settle"] = True
        out["cleanup"] = True
    if s.get("paused"):
        out["reason"] = "automatización en pausa"
        return out

    if isinstance(get_db(), LocalDB):
        return decide_stateless(now, day, s, out)

    run = steps.latest_run(day)

    # --- verificación de alineaciones de hoy
    if run and run.get("needs_lineup_check") and run.get("status") in ("ready", "approved"):
        picks = steps._j(run.get("picks")) or []
        kos = [_dt(p["kickoff"]) for p in picks if p.get("conditional")]
        if kos:
            k = min(kos)
            if k - timedelta(minutes=65) <= now <= k - timedelta(minutes=5):
                out["verify_run"] = run["id"]
                out["verify_final"] = now >= k - timedelta(minutes=35)

    # --- generación diaria
    if run and (run.get("status") in steps.DONE or run.get("status") in
                ("analyzing", "analyzed", "scripting", "voicing", "rendering")):
        out["reason"] = f"ya existe ejecución ({run['status']})"
        return out
    failures = sum(1 for r in get_db().select("runs", f"select=status&run_date=eq.{day}") if r["status"] == "failed")
    if failures >= 2:
        out["reason"] = "2 fallos hoy: requiere revisión manual"
        return out

    target = int(s.get("generation_hour", 10))
    if s.get("adaptive_schedule", True):
        k = first_relevant_kickoff(day, s)
        if k is None:
            out["reason"] = "sin partidos relevantes hoy"
            if not run:
                r = steps.create_run(day)
                steps.save(r, status="skipped", stage_detail="Sin partidos relevantes")
                notify.text(f"📅 {day}: no hay partidos de las competiciones priorizadas. Hoy no hay vídeo.")
            return out
        lead = float(s.get("lead_hours", 3))
        target = max(8, min(target, int((k - timedelta(hours=lead)).hour)))
    if now.hour >= target:
        out["generate"] = True
        out["reason"] = f"hora objetivo {target}:00 alcanzada"
    else:
        out["reason"] = f"esperando a las {target}:00"
    return out


def decide_stateless(now: datetime, day: str, s: dict, out: dict) -> dict:
    """Modo mínimo (sin Supabase): no hay memoria entre ejecuciones, así que se genera
    en UNA sola ventana diaria (la primera media hora de la hora objetivo) y solo se
    consulta el calendario en esas ventanas para ahorrar peticiones del plan gratuito."""
    out["settle"] = out["cleanup"] = False
    hour = int(s.get("generation_hour", 10))
    if now.minute >= 30 or now.hour > hour or now.hour < 8:
        out["reason"] = "modo mínimo: fuera de la ventana de generación"
        return out
    target = hour
    if s.get("adaptive_schedule", True):
        k = first_relevant_kickoff(day, s)
        if k is None:
            out["reason"] = "sin partidos relevantes hoy"
            if now.hour == hour:
                notify.text(f"📅 {day}: no hay partidos de las competiciones priorizadas. Hoy no hay vídeo.")
            return out
        target = max(8, min(hour, int((k - timedelta(hours=float(s.get("lead_hours", 3)))).hour)))
    out["generate"] = now.hour == target
    out["reason"] = f"modo mínimo: hora objetivo {target}:00"
    return out


def main() -> None:
    d = decide()
    log.event("scheduler", str(d))
    gh = os.getenv("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(f"generate={'true' if d['generate'] else 'false'}\n")
            f.write(f"verify_run={d.get('verify_run', '')}\n")
            f.write(f"verify_final={'true' if d.get('verify_final') else 'false'}\n")
            f.write(f"settle={'true' if d['settle'] else 'false'}\n")
            f.write(f"cleanup={'true' if d['cleanup'] else 'false'}\n")
    print(d)


if __name__ == "__main__":
    main()
