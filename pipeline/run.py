"""Punto de entrada del pipeline.

Ejemplos:
  python -m pipeline.run --step all                     # jornada de hoy completa
  python -m pipeline.run --step all --date 2026-11-28
  python -m pipeline.run --step voice --run-id <uuid>   # regenerar voz + vídeo + descripción
  python -m pipeline.run --step render --run-id <uuid>  # regenerar solo el vídeo
  python -m pipeline.run --step verify --run-id <uuid>  # comprobar alineaciones
  python -m pipeline.run --step settle                  # liquidar resultados
  TRIDENTE_DEMO=1 python -m pipeline.run --step all     # demo sin claves (datos ficticios)
"""
from __future__ import annotations

import argparse
import sys
import traceback

from . import log, notify, steps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", default="all",
                    choices=["all", "analyze", "script", "voice", "render", "caption", "verify", "settle", "cleanup", "diagnose"])
    ap.add_argument("--date", default=None)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--only", action="store_true", help="ejecutar solo ese paso, sin los siguientes")
    ap.add_argument("--final", action="store_true", help="verify: último intento antes del partido")
    ap.add_argument("--auto", action="store_true", help="lanzado por el planificador: no repetir si ya hay vídeo")
    a = ap.parse_args(argv)

    if a.step == "settle":
        steps.step_settle()
        return 0
    if a.step == "diagnose":
        from . import diagnose
        diagnose.run()
        return 0
    if a.step == "cleanup":
        steps.step_cleanup()
        return 0

    day = a.date or steps.today_madrid()
    run = steps.get_run(a.run_id) if a.run_id else None
    try:
        if a.step == "verify":
            steps.step_verify_lineups(run or steps.latest_run(day), final=a.final)
            return 0
        from .providers.api_football import _cache_get, _cache_put
        if a.auto and _cache_get(f"done:{day}"):
            print(f"Ya hay vídeo para {day}: no se repite")
            return 0
        if a.step in ("all", "analyze") and not a.run_id:
            run = steps.create_run(day)
        if run is None:
            run = steps.latest_run(day)
            if run is None:
                raise RuntimeError(f"No hay ejecución para {day}")
        log.set_run(run["id"])
        start = "analyze" if a.step == "all" else a.step
        if a.only:
            steps.STEPS[start](run)
        else:
            run = steps.run_chain(run, start)
        if run.get("status") == "ready":
            _cache_put(f"done:{day}", {"status": run["status"]}, 48)  # evita repetir (y gastar créditos)
        return 0
    except Exception as e:
        tb = traceback.format_exc()
        log.event(a.step, f"ERROR: {e}\n{tb[-1500:]}", "error")
        if run:
            try:
                steps.save(run, status="failed", error=str(e)[:1000])
            except Exception:
                pass
        notify.error(a.step, e, day)
        return 1


if __name__ == "__main__":
    sys.exit(main())
