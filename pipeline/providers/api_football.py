"""Cliente de API-Football (api-sports.io v3) con caché en Supabase.

Fuente de: partidos del día, historial de partidos por equipo, estadísticas
individuales por partido (remates, faltas, entradas, paradas, tarjetas...),
alineaciones, lesiones/sanciones, árbitro y cuotas (cuando estén disponibles).

Las estadísticas de partidos terminados se cachean de forma permanente, por lo que
tras los primeros días el consumo diario de peticiones es bajo."""
from __future__ import annotations

import json
import time
from urllib.parse import quote
from datetime import datetime, timedelta, timezone

from .. import config, log
from ..db import get_db
from ..http import request

BASE = f"https://{config.API_FOOTBALL_HOST}"
_last_call = 0.0
_calls = 0


def _get(path: str, params: dict, min_interval: float = 0.25) -> list:
    """GET con limitación de ritmo. Lanza error si la API devuelve 'errors'."""
    global _last_call, _calls
    if not config.API_FOOTBALL_KEY:
        raise RuntimeError("Falta API_FOOTBALL_KEY")
    wait = min_interval - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    headers = {"x-apisports-key": config.API_FOOTBALL_KEY}
    if "rapidapi" in config.API_FOOTBALL_HOST:
        headers = {"x-rapidapi-key": config.API_FOOTBALL_KEY, "x-rapidapi-host": config.API_FOOTBALL_HOST}
    r = request("GET", f"{BASE}{path}", params=params, headers=headers)
    _last_call = time.time()
    _calls += 1
    body = r.json()
    errs = body.get("errors")
    if errs and (isinstance(errs, dict) and errs or isinstance(errs, list) and errs):
        raise RuntimeError(f"API-Football {path}: {errs}")
    return body.get("response", [])


def calls_made() -> int:
    return _calls


def flush_usage() -> None:
    global _calls
    if _calls:
        log.usage("api-football", _calls, "requests", _calls * config.PRICES["api_football_req"])
        _calls = 0


# ------------------------------------------------------------------ caché
def _cache_get(key: str):
    rows = get_db().select("cache", f"select=data,fetched_at,ttl_hours&key=eq.{quote(key, safe='')}")
    if not rows:
        return None
    row = rows[0]
    ttl = row.get("ttl_hours")
    if ttl is not None:
        fetched = datetime.fromisoformat(str(row["fetched_at"]).replace("Z", "+00:00"))
        if datetime.now(timezone.utc) - fetched > timedelta(hours=float(ttl)):
            return None
    data = row["data"]
    return json.loads(data) if isinstance(data, str) else data


def _cache_put(key: str, data, ttl_hours: float | None) -> None:
    get_db().insert("cache", {"key": key, "data": data, "ttl_hours": ttl_hours,
                              "fetched_at": datetime.now(timezone.utc).isoformat()},
                    upsert=True, on_conflict="key")


def cached(key: str, ttl_hours: float | None, fn):
    hit = _cache_get(key)
    if hit is not None:
        return hit
    data = fn()
    _cache_put(key, data, ttl_hours)
    return data


# ------------------------------------------------------------------ endpoints
def fixtures_on(day: str) -> list[dict]:
    """Todos los partidos de una fecha (una sola petición) en hora de Madrid."""
    return cached(f"af:fixtures:{day}", 2, lambda: _get("/fixtures", {"date": day, "timezone": "Europe/Madrid"}))


FINISHED = {"FT", "AET", "PEN"}
_last_blocked = False  # el plan gratuito no permite el parámetro "last"


def current_season(d: datetime | None = None) -> int:
    """Temporada de API-Football = año de inicio (2026/27 → 2026)."""
    d = d or datetime.now(timezone.utc)
    return d.year if d.month >= 7 else d.year - 1


def team_last_fixtures(team_id: int, n: int = 20) -> list[dict]:
    """Últimos n partidos terminados del equipo (todas las competiciones).
    Plan de pago: parámetro `last`. Plan gratuito: temporada completa del equipo y se
    toman los n más recientes (una petición por equipo, cacheada en el día)."""
    global _last_blocked
    day = f"{datetime.now(timezone.utc):%Y-%m-%d}"
    if not _last_blocked:
        try:
            return cached(f"af:last:{team_id}:{n}:{day}", 20,
                          lambda: _get("/fixtures", {"team": team_id, "last": n, "timezone": "Europe/Madrid"}))
        except RuntimeError as e:
            if "last" not in str(e).lower():
                raise
            _last_blocked = True
            log.event("api-football", "Plan gratuito: sin parámetro 'last', uso la temporada completa del equipo", "warn")

    def season_fixtures():
        season = current_season()
        rows = _get("/fixtures", {"team": team_id, "season": season, "timezone": "Europe/Madrid"})
        done = [f for f in rows if f["fixture"]["status"]["short"] in FINISHED]
        if len(done) < n:  # inicio de temporada: completa con la anterior
            try:
                prev = _get("/fixtures", {"team": team_id, "season": season - 1, "timezone": "Europe/Madrid"})
                done += [f for f in prev if f["fixture"]["status"]["short"] in FINISHED]
            except RuntimeError:
                pass
        done.sort(key=lambda f: f["fixture"]["date"], reverse=True)
        return done[:n]

    return cached(f"af:teamseason:{team_id}:{n}:{day}", 20, season_fixtures)


def fixture_details(fixture_ids: list[int]) -> dict[int, dict]:
    """Detalle completo (incluye 'players' con estadísticas individuales) de partidos
    terminados. Usa /fixtures?ids= (hasta 20 por petición) y cachea para siempre."""
    out: dict[int, dict] = {}
    missing = []
    for fid in fixture_ids:
        hit = _cache_get(f"af:fx:{fid}")
        if hit is not None:
            out[fid] = hit
        else:
            missing.append(fid)
    for i in range(0, len(missing), 20):
        chunk = missing[i:i + 20]
        for fx in _get("/fixtures", {"ids": "-".join(map(str, chunk))}):
            fid = fx["fixture"]["id"]
            if not fx.get("players"):  # respaldo: endpoint específico
                fx["players"] = _get("/fixtures/players", {"fixture": fid})
            slim = _slim_fixture(fx)
            finished = fx["fixture"]["status"]["short"] in {"FT", "AET", "PEN"}
            _cache_put(f"af:fx:{fid}", slim, None if finished else 6)
            out[fid] = slim
    return out


def _slim_fixture(fx: dict) -> dict:
    """Se guarda solo lo necesario para el modelo (ahorra espacio en la BD gratuita)."""
    players = []
    for team in fx.get("players", []):
        tid = team["team"]["id"]
        for p in team.get("players", []):
            s = (p.get("statistics") or [{}])[0]
            g = s.get("games", {}) or {}
            players.append({
                "team_id": tid, "id": p["player"]["id"], "name": p["player"]["name"],
                "min": g.get("minutes") or 0, "pos": g.get("position"), "sub": bool(g.get("substitute")),
                "num": g.get("number"),
                "shots": (s.get("shots") or {}).get("total") or 0,
                "shots_on_target": (s.get("shots") or {}).get("on") or 0,
                "goals": (s.get("goals") or {}).get("total") or 0,
                "assists": (s.get("goals") or {}).get("assists") or 0,
                "saves": (s.get("goals") or {}).get("saves") or 0,
                "tackles": (s.get("tackles") or {}).get("total") or 0,
                "fouls_committed": (s.get("fouls") or {}).get("committed") or 0,
                "fouls_drawn": (s.get("fouls") or {}).get("drawn") or 0,
                "cards": ((s.get("cards") or {}).get("yellow") or 0) + ((s.get("cards") or {}).get("red") or 0),
            })
    return {
        "id": fx["fixture"]["id"], "date": fx["fixture"]["date"], "referee": fx["fixture"].get("referee"),
        "league_id": fx["league"]["id"], "league": fx["league"]["name"],
        "home_id": fx["teams"]["home"]["id"], "away_id": fx["teams"]["away"]["id"],
        "home": fx["teams"]["home"]["name"], "away": fx["teams"]["away"]["name"],
        "status": fx["fixture"]["status"]["short"], "players": players,
    }


def lineups(fixture_id: int) -> list[dict]:
    """Alineaciones oficiales (disponibles ~20-40 min antes del inicio)."""
    return cached(f"af:lineups:{fixture_id}", 0.25, lambda: _get("/fixtures/lineups", {"fixture": fixture_id}))


def injuries(fixture_id: int) -> list[dict]:
    return cached(f"af:inj:{fixture_id}", 6, lambda: _get("/injuries", {"fixture": fixture_id}))


def odds(fixture_id: int, bookmaker: int = 8) -> list[dict]:
    """Cuotas pre-partido (bookmaker 8 = Bet365 en API-Football)."""
    return cached(f"af:odds:{fixture_id}:{bookmaker}", 3,
                  lambda: _get("/odds", {"fixture": fixture_id, "bookmaker": bookmaker}))


def fixture_result(fixture_id: int) -> dict | None:
    """Para liquidar selecciones: re-descarga si el partido terminó."""
    d = fixture_details([fixture_id]).get(fixture_id)
    return d if d and d["status"] in {"FT", "AET", "PEN"} else None
