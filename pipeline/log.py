"""Registro de ejecución: consola + tabla run_logs + uso/coste de APIs."""
from __future__ import annotations

import logging
import sys

from .db import get_db

logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                    format="%(asctime)s %(levelname)s %(name)s · %(message)s")
_log = logging.getLogger("tridente")

_current_run: str | None = None


def set_run(run_id: str | None) -> None:
    global _current_run
    _current_run = run_id


def event(step: str, message: str, level: str = "info") -> None:
    getattr(_log, level if level != "warn" else "warning")(f"[{step}] {message}")
    try:
        get_db().insert("run_logs", {"run_id": _current_run, "step": step, "level": level, "message": message[:2000]})
    except Exception as e:  # el log nunca debe tumbar el pipeline
        _log.warning("No se pudo guardar log: %s", e)


def usage(provider: str, units: float, unit: str, cost_usd: float) -> None:
    try:
        get_db().insert("api_usage", {"provider": provider, "units": units, "unit": unit,
                                      "cost_usd": round(cost_usd, 5), "run_id": _current_run})
    except Exception as e:
        _log.warning("No se pudo guardar uso: %s", e)
