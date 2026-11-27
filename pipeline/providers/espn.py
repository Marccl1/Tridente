"""Fuente de datos ESPN (servicio público que usa la web de ESPN; sin cuenta ni clave).

Da, por jugador y partido: remates, remates a puerta, faltas cometidas y recibidas,
tarjetas, goles, asistencias y paradas. NO da entradas (ese mercado se desactiva).
No es una API oficial: puede cambiar sin aviso. El diagnóstico (--step diagnose)
comprueba que sigue respondiendo como se espera."""
from __future__ import annotations

import re
import time
import zlib
from datetime import date, datetime, timedelta, timezone

from .. import log
from ..http import request
from .api_football import cached  # misma caché (Supabase o local)

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; propdeldia/1.0)", "Accept": "application/json"}

# slug ESPN → (id interno compatible con competitions.py, nombre)
LEAGUES = {
    "esp.1": (140, "LaLiga"), "eng.1": (39, "Premier League"), "ger.1": (78, "Bundesliga"),
    "ita.1": (135, "Serie A"), "fra.1": (61, "Ligue 1"), "uefa.champions": (2, "Champions League"),
    "uefa.europa": (3, "Europa League"), "uefa.europa.conf": (848, "Conference League"),
}
CUPS = {  # solo para completar el historial de los jugadores
    "esp.copa_del_rey": (9001, "Copa del Rey"), "eng.fa": (9002, "FA Cup"), "eng.league_cup": (9003, "Carabao Cup"),
    "ger.dfb_pokal": (9004, "DFB Pokal"), "ita.coppa_italia": (9005, "Coppa Italia"), "fra.coupe_de_france": (9006, "Coupe de France"),
}
ALL = {**LEAGUES, **CUPS}
SLUG_BY_ID = {v[0]: k for k, v in ALL.items()}

_last = 0.0
calls = 0


def _get(path: str, params: dict | None = None) -> dict:
    global _last, calls
    wait = 0.35 - (time.time() - _last)
    if wait > 0:
        time.sleep(wait)
    r = request("GET", f"{BASE}/{path}", params=params or {}, headers=HEADERS, timeout=30, retries=3)
    _last = time.time()
    calls += 1
    return r.json()


def _ymd(d: date) -> str:
    return d.strftime("%Y%m%d")


# ------------------------------------------------------------------ calendario
def scoreboard(slug: str, start: date, end: date | None = None) -> list[dict]:
    """Partidos de una competición en una fecha o rango (cacheado)."""
    end = end or start
    key = f"espn:sb:{slug}:{_ymd(start)}:{_ymd(end)}"
    finished_range = end < datetime.now(timezone.utc).date() - timedelta(days=1)

    def fetch():
        dates = _ymd(start) if start == end else f"{_ymd(start)}-{_ymd(end)}"
        data = _get(f"{slug}/scoreboard", {"dates": dates, "limit": 500})
        return [_slim_event(e, slug) for e in data.get("events", [])]

    return cached(key, 24 * 30 if finished_range else 1, fetch)


def _slim_event(e: dict, slug: str) -> dict:
    comp = (e.get("competitions") or [{}])[0]
    teams = {c.get("homeAway"): c for c in comp.get("competitors", [])}
    h, a = teams.get("home", {}), teams.get("away", {})
    st = (comp.get("status") or e.get("status") or {}).get("type", {})
    lid, lname = ALL.get(slug, (0, slug))

    def team(c):
        t = c.get("team", {})
        col = t.get("color")
        return {"id": int(t.get("id", 0)), "name": t.get("displayName") or t.get("name", "?"),
                "code": t.get("abbreviation"), "color": f"#{col}" if col and not col.startswith("#") else col}

    return {"id": int(e["id"]), "date": e.get("date") or comp.get("date"), "slug": slug, "league_id": lid,
            "league": lname, "state": st.get("state"), "completed": bool(st.get("completed")),
            "home": team(h), "away": team(a)}


def day_events(day: date, slugs=None) -> list[dict]:
    out = []
    for slug in slugs or LEAGUES:
        try:
            out += scoreboard(slug, day)
        except Exception as e:
            log.event("espn", f"Sin calendario {slug} {day}: {e}", "warn")
    return out


# ------------------------------------------------------------------ historial
def recent_events(days_back: int = 75, today: date | None = None) -> list[dict]:
    """Partidos terminados de ligas, competiciones europeas y copas en los últimos días."""
    today = today or datetime.now(timezone.utc).date()
    start = today - timedelta(days=days_back)
    out = []
    for slug in ALL:
        # tramos de 30 días: los antiguos quedan en caché y solo se pide el más reciente
        s = start
        while s < today:
            e = min(s + timedelta(days=29), today - timedelta(days=1))
            try:
                out += [ev for ev in scoreboard(slug, s, e) if ev["completed"]]
            except Exception as ex:
                log.event("espn", f"Sin historial {slug} {s}→{e}: {ex}", "warn")
            s = e + timedelta(days=1)
    return out


def team_last_events(team_id: int, n: int, pool: list[dict]) -> list[dict]:
    mine = [e for e in pool if team_id in (e["home"]["id"], e["away"]["id"])]
    mine.sort(key=lambda e: e["date"], reverse=True)
    return mine[:n]


DOMESTIC = {"esp.1": ["esp.copa_del_rey"], "eng.1": ["eng.fa", "eng.league_cup"], "ger.1": ["ger.dfb_pokal"],
            "ita.1": ["ita.coppa_italia"], "fra.1": ["fra.coupe_de_france"]}
UEFA = ["uefa.champions", "uefa.europa", "uefa.europa.conf"]
last_errors: list[str] = []
last_strategy: dict[int, str] = {}


def team_schedule(slug: str, team_id: int) -> list[dict]:
    day = datetime.now(timezone.utc).strftime("%Y%m%d")

    def fetch():
        data = _get(f"{slug}/teams/{team_id}/schedule")
        return [_slim_event(e, slug) for e in data.get("events", []) or []]

    return cached(f"espn:sched:{slug}:{team_id}:{day}", 20, fetch)


def team_recent(team_id: int, n: int, league_slug: str | None) -> list[dict]:
    """Últimos n partidos terminados del equipo. Prueba, por orden:
    A) calendario del equipo por competición, B) marcadores por rango, C) marcadores día a día."""
    leagues = [league_slug] if league_slug in DOMESTIC else list(DOMESTIC)
    slugs = leagues + [c for lg in leagues for c in DOMESTIC.get(lg, [])] + UEFA
    found: dict[int, dict] = {}

    def add(evs):
        for e in evs:
            if e["completed"] and team_id in (e["home"]["id"], e["away"]["id"]):
                found[e["id"]] = e

    for slug in slugs:  # A
        try:
            add(team_schedule(slug, team_id))
        except Exception as ex:
            last_errors.append(f"calendario {slug}: {str(ex)[:120]}")
    if len(found) >= min(n, 5):
        last_strategy[team_id] = "calendario del equipo"
    else:
        today = datetime.now(timezone.utc).date()
        for slug in leagues + UEFA:  # B
            try:
                add(scoreboard(slug, today - timedelta(days=60), today - timedelta(days=1)))
            except Exception as ex:
                last_errors.append(f"rango {slug}: {str(ex)[:120]}")
        last_strategy[team_id] = "marcadores por rango"
        if len(found) < min(n, 5):  # C: día a día (cada día terminado queda en caché para siempre)
            last_strategy[team_id] = "marcadores día a día"
            d = today - timedelta(days=1)
            while len(found) < n and d >= today - timedelta(days=50):
                for slug in leagues + UEFA:
                    try:
                        add(scoreboard(slug, d))
                    except Exception as ex:
                        last_errors.append(f"día {slug} {d}: {str(ex)[:80]}")
                d -= timedelta(days=1)
    out = sorted(found.values(), key=lambda e: e["date"], reverse=True)
    return out[:n]


# ------------------------------------------------------------------ detalle de partido
STAT_MAP = {"shots": "totalShots", "shots_on_target": "shotsOnTarget", "goals": "totalGoals",
            "assists": "goalAssists", "saves": "saves", "fouls_committed": "foulsCommitted",
            "fouls_drawn": "foulsSuffered"}


def _pos(abbr: str | None) -> str:
    a = (abbr or "").upper()
    if a.startswith("G"):
        return "G"
    if a in {"D", "CB", "LB", "RB", "LWB", "RWB", "CD", "CD-L", "CD-R", "SW"} or a.startswith("CD"):
        return "D"
    if a in {"F", "ST", "CF", "LW", "RW", "CF-L", "CF-R", "W", "LF", "RF"} or a.startswith("CF"):
        return "F"
    return "M"


def _stats(entry: dict) -> dict:
    out = {}
    for s in entry.get("stats", []) or []:
        name = s.get("name") or s.get("abbreviation")
        try:
            out[name] = float(s.get("value", s.get("displayValue", 0)) or 0)
        except (TypeError, ValueError):
            pass
    return out


def _minute(clock: str) -> int | None:
    m = re.match(r"(\d+)(?:'\+?(\d+))?", (clock or "").replace(" ", ""))
    return min(90, int(m.group(1))) if m else None


def summary(event: dict) -> dict:
    """Resumen con las estadísticas de cada jugador, en el formato que usa el motor."""
    finished = event.get("completed")
    key = f"espn:sum:{event['id']}"

    def fetch():
        data = _get(f"{event['slug']}/summary", {"event": event["id"]})
        return _slim_summary(data, event)

    return cached(key, None if finished else 0.25, fetch)


def _slim_summary(data: dict, event: dict) -> dict:
    subs_in, subs_out = {}, {}
    for k in data.get("keyEvents", []) or []:
        typ = ((k.get("type") or {}).get("text") or (k.get("type") or {}).get("type") or "").lower()
        if "substitution" not in typ:
            continue
        minute = _minute((k.get("clock") or {}).get("displayValue", ""))
        parts = k.get("participants") or []
        txt = k.get("text") or ""
        m = re.search(r"([^.,]+?) replaces ([^.]+)\.", txt)
        if m and minute is not None:
            subs_in[m.group(1).strip().split(",")[-1].strip()] = minute
            subs_out[m.group(2).strip()] = minute
        elif len(parts) >= 2 and minute is not None:  # [entra, sale] habitualmente
            subs_in[str(parts[0].get("athlete", {}).get("id"))] = minute
            subs_out[str(parts[1].get("athlete", {}).get("id"))] = minute
    referee = None
    for o in ((data.get("gameInfo") or {}).get("officials") or []):
        referee = o.get("displayName") or o.get("fullName")
        if referee:
            break
    players, minutes_known = [], 0
    for team in data.get("rosters", []) or []:
        tid = int((team.get("team") or {}).get("id", 0))
        for p in team.get("roster", []) or []:
            ath = p.get("athlete") or {}
            pid, name = str(ath.get("id")), ath.get("displayName") or ath.get("fullName") or "?"
            st = _stats(p)
            starter = bool(p.get("starter"))
            sub_in = bool(p.get("subbedIn")) or (not starter and (st.get("appearances", 0) > 0 or st.get("subIns", 0) > 0))
            if not starter and not sub_in:
                continue
            m_in = subs_in.get(name, subs_in.get(pid))
            m_out = subs_out.get(name, subs_out.get(pid))
            if starter:
                mins = m_out if (p.get("subbedOut") and m_out) else (72 if p.get("subbedOut") else 90)
            else:
                mins = max(1, 90 - m_in) if m_in is not None else 20
            if (starter and (not p.get("subbedOut") or m_out)) or (not starter and m_in is not None):
                minutes_known += 1
            row = {"team_id": tid, "id": int(pid) if pid.isdigit() else zlib.crc32(name.encode()), "name": name,
                   "min": mins, "pos": _pos((p.get("position") or {}).get("abbreviation")), "sub": not starter,
                   "num": int(p["jersey"]) if str(p.get("jersey", "")).isdigit() else None, "tackles": 0,
                   "cards": int(st.get("yellowCards", 0) + st.get("redCards", 0))}
            for k, src in STAT_MAP.items():
                row[k] = int(st.get(src, 0))
            players.append(row)
    return {"id": event["id"], "date": event["date"], "referee": referee, "league_id": event["league_id"],
            "league": event["league"], "home_id": event["home"]["id"], "away_id": event["away"]["id"],
            "home": event["home"]["name"], "away": event["away"]["name"],
            "status": "FT" if event.get("completed") else event.get("state"), "players": players,
            "_minutes_known": minutes_known, "_stat_names": sorted(_stats((((data.get("rosters") or [{}])[0].get("roster") or [{}])[0])).keys())}


def lineup(event: dict) -> dict[int, dict]:
    """Alineaciones del partido (cuando ESPN las publica, ~1 h antes)."""
    data = _get(f"{event['slug']}/summary", {"event": event["id"]})
    out = {}
    for team in data.get("rosters", []) or []:
        tid = int((team.get("team") or {}).get("id", 0))
        roster = team.get("roster", []) or []
        out[tid] = {"start": {int((p.get("athlete") or {}).get("id", 0)) for p in roster if p.get("starter")},
                    "numbers": {int((p.get("athlete") or {}).get("id", 0)): p.get("jersey") for p in roster},
                    "colors": {}}
    return out
