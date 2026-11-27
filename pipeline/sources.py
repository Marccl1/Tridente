"""Fuentes de datos para el motor: ESPN (gratis), API-Football y Demo (ficticia, sin red)."""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from . import competitions
from .providers import api_football as af

UPCOMING = {"NS", "TBD"}


class LiveSource:
    name = "API-Football (api-sports.io)"

    def __init__(self, max_fixtures: int = 0, history: int = 20):
        self.max_fixtures, self.history = max_fixtures, history

    def day_fixtures(self, day: str, league_ids: set[int]) -> list[dict]:
        out = []
        for fx in af.fixtures_on(day):
            lid = fx["league"]["id"]
            if lid not in league_ids or fx["fixture"]["status"]["short"] not in UPCOMING:
                continue
            h, a = fx["teams"]["home"], fx["teams"]["away"]
            out.append({
                "fixture_id": fx["fixture"]["id"], "league_id": lid,
                "competition": competitions.name(lid, fx["league"]["name"]),
                "kickoff": fx["fixture"]["date"], "referee": fx["fixture"].get("referee"),
                "home_id": h["id"], "away_id": a["id"], "home": h["name"], "away": a["name"],
                "home_code": None, "away_code": None, "label": f"{h['name']} - {a['name']}",
            })
        out.sort(key=lambda f: f["kickoff"])
        if self.max_fixtures:  # plan gratuito: los partidos de las competiciones con más peso
            keep = sorted(out, key=lambda f: -competitions.weight(f["league_id"]))[: self.max_fixtures]
            out = [f for f in out if f in keep]
        return out

    def team_history(self, team_id: int) -> list[dict]:
        last = af.team_last_fixtures(team_id, self.history)
        ids = [f["fixture"]["id"] for f in last if f["fixture"]["status"]["short"] in {"FT", "AET", "PEN"}]
        det = af.fixture_details(ids)
        return sorted(det.values(), key=lambda f: f["date"], reverse=True)

    def injuries(self, fixture_id: int) -> dict[int, str]:
        out = {}
        for it in af.injuries(fixture_id):
            t = (it["player"].get("type") or "").lower()
            out[it["player"]["id"]] = "doubtful" if "questionable" in t or "doubt" in t else "out"
        return out

    def lineups(self, fixture_id: int) -> dict[int, dict]:
        out = {}
        for t in af.lineups(fixture_id):
            start = {p["player"]["id"] for p in t.get("startXI", [])}
            nums = {p["player"]["id"]: p["player"].get("number") for p in t.get("startXI", []) + t.get("substitutes", [])}
            col = ((t["team"].get("colors") or {}).get("player") or {})
            out[t["team"]["id"]] = {"start": start, "numbers": nums,
                                    "colors": {"primary": f"#{col['primary']}" if col.get("primary") else None}}
        return out


class ESPNSource:
    """Datos gratuitos de ESPN (sin cuenta). Sin entradas ni lesiones."""
    name = "ESPN (datos públicos)"

    def __init__(self, max_fixtures: int = 0, history: int = 10):
        from .providers import espn
        self.espn, self.max_fixtures, self.history = espn, max_fixtures, history
        self._events: dict[int, dict] = {}
        self._team_slug: dict[int, str] = {}

    def day_fixtures(self, day: str, league_ids: set[int]) -> list[dict]:
        d = datetime.fromisoformat(day).date()
        slugs = [s for s, (lid, _) in self.espn.LEAGUES.items() if lid in league_ids]
        out = []
        for ev in self.espn.day_events(d, slugs):
            if ev["state"] != "pre":
                continue
            self._events[ev["id"]] = ev
            h, a = ev["home"], ev["away"]
            if ev["slug"] in self.espn.DOMESTIC:
                self._team_slug[h["id"]] = self._team_slug[a["id"]] = ev["slug"]
            out.append({"fixture_id": ev["id"], "league_id": ev["league_id"], "competition": ev["league"],
                        "kickoff": ev["date"], "referee": None, "home_id": h["id"], "away_id": a["id"],
                        "home": h["name"], "away": a["name"], "home_code": h.get("code"), "away_code": a.get("code"),
                        "home_color": h.get("color"), "away_color": a.get("color"),
                        "label": f"{h['name']} - {a['name']}"})
        out.sort(key=lambda f: f["kickoff"])
        if self.max_fixtures:
            keep = sorted(out, key=lambda f: -competitions.weight(f["league_id"]))[: self.max_fixtures]
            out = [f for f in out if f in keep]
        return out

    def team_history(self, team_id: int) -> list[dict]:
        evs = self.espn.team_recent(team_id, self.history, self._team_slug.get(team_id))
        out = []
        for ev in evs:
            sm = self.espn.summary(ev)
            if sm["players"]:
                out.append(sm)
        return out

    def injuries(self, fixture_id: int) -> dict[int, str]:
        return {}

    def lineups(self, fixture_id: int) -> dict[int, dict]:
        ev = self._events.get(fixture_id)
        if not ev:
            return {}
        lu = self.espn.lineup(ev)
        for tid, side in ((ev["home"]["id"], "home"), (ev["away"]["id"], "away")):
            if tid in lu:
                lu[tid]["colors"] = {"primary": ev[side].get("color")}
        return lu


# ---------------------------------------------------------------------------
# DEMO: equipos y jugadores INVENTADOS. Sirve para probar el sistema y la
# plantilla de vídeo sin claves. Nunca se publica: el vídeo lleva marca "DEMO".
# ---------------------------------------------------------------------------
DEMO_TEAMS = [
    (9001, "Real Costa CF", "RCO", "#1f4fd1"), (9002, "Atlético Meridiano", "ATM", "#d12f2f"),
    (9003, "FC Nordhafen", "NOR", "#111827"), (9004, "Olympique Rivage", "OLR", "#0ea5e9"),
    (9005, "Sporting Valle Azul", "SVA", "#16a34a"), (9006, "AC Belcanto", "ACB", "#7c3aed"),
]
FIRST = ["Marco", "Theo", "Dani", "Iker", "Luca", "Noah", "Hugo", "Sami", "Bruno", "Elias", "Rafa", "Jonas",
         "Adri", "Oli", "Pau", "Malo", "Nico", "Teo", "Unai", "Gael"]
LAST = ["Ibarra", "Lindqvist", "Robles", "Vasconi", "Okafor", "Dumont", "Arrieta", "Kessler", "Moretti",
        "Saldaña", "Fournier", "Brandt", "Olmedo", "Haaland-Ruiz", "Castell", "Novak", "Quintero", "Varga",
        "Lemaire", "Sorensen", "Ferrán", "Aguado", "Petrov", "Ziegler"]
POS = ["G"] + ["D"] * 5 + ["M"] * 5 + ["F"] * 4 + ["M", "D"]


class DemoSource:
    name = "DEMO (datos ficticios generados)"

    def __init__(self, day: str, seed: int = 7):
        self.rng = random.Random(seed)
        self.day = day
        self.players = {}
        pid = 70000
        for tid, *_ in DEMO_TEAMS:
            squad = []
            for i, pos in enumerate(POS):
                pid += 1
                name = f"{self.rng.choice(FIRST)} {self.rng.choice(LAST)}"
                skill = {k: self.rng.lognormvariate(0, 0.35) for k in
                         ("shots", "shots_on_target", "saves", "tackles", "fouls_committed", "fouls_drawn",
                          "cards", "goals", "assists")}
                squad.append({"id": pid, "name": name, "pos": pos, "num": i + 1, "skill": skill,
                              "starter": i < 11 or i == 15})
            self.players[tid] = squad
        self.history = self._simulate()

    def _rate(self, p, k):
        from .model.markets import MARKETS
        base = MARKETS[k].prior_per90.get(p["pos"], 0.0) if p["pos"] in MARKETS[k].positions else 0
        if k == "saves" and p["pos"] != "G":
            return 0
        return base * p["skill"][k]

    def _poisson(self, lam):
        import math
        L, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.rng.random()
            if p <= L:
                return k
            k += 1

    def _simulate(self):
        hist = {tid: [] for tid, *_ in DEMO_TEAMS}
        start = datetime.fromisoformat(self.day) - timedelta(days=7 * 22)
        fid = 500000
        teams = [t[0] for t in DEMO_TEAMS]
        names = {t[0]: t[1] for t in DEMO_TEAMS}
        for week in range(22):
            self.rng.shuffle(teams)
            for i in range(0, len(teams), 2):
                h, a = teams[i], teams[i + 1]
                fid += 1
                players = []
                for tid in (h, a):
                    for p in self.players[tid]:
                        if p["starter"] and self.rng.random() < 0.9:
                            mins = self.rng.choice([90, 90, 90, 85, 78, 70, 65])
                            sub = False
                        elif self.rng.random() < 0.25:
                            mins, sub = self.rng.choice([10, 20, 25, 30]), True
                        else:
                            continue
                        row = {"team_id": tid, "id": p["id"], "name": p["name"], "min": mins, "pos": p["pos"],
                               "sub": sub, "num": p["num"]}
                        for k in p["skill"]:
                            row[k] = self._poisson(self._rate(p, k) * mins / 90 * (1.08 if tid == h else 0.95))
                        row["cards"] = min(row["cards"], 1)
                        row["shots_on_target"] = min(row["shots_on_target"], row["shots"])
                        players.append(row)
                fx = {"id": fid, "date": (start + timedelta(days=7 * week)).isoformat(), "referee": None,
                      "league_id": 140, "league": "Demo Liga", "home_id": h, "away_id": a,
                      "home": names[h], "away": names[a], "status": "FT", "players": players}
                hist[h].append(fx)
                hist[a].append(fx)
        return hist

    def day_fixtures(self, day, league_ids):
        kick = [("18:30", 2), ("21:00", 39), ("21:00", 140)]
        out = []
        for i in range(3):
            h, a = DEMO_TEAMS[2 * i], DEMO_TEAMS[2 * i + 1]
            out.append({"fixture_id": 990000 + i, "league_id": kick[i][1], "competition": competitions.name(kick[i][1]),
                        "kickoff": f"{day}T{kick[i][0]}:00+01:00", "referee": None,
                        "home_id": h[0], "away_id": a[0], "home": h[1], "away": a[1],
                        "home_code": h[2], "away_code": a[2], "label": f"{h[1]} - {a[1]}"})
        return out

    def team_history(self, team_id):
        return sorted(self.history[team_id][-20:], key=lambda f: f["date"], reverse=True)

    def injuries(self, fixture_id):
        return {}

    def lineups(self, fixture_id):
        out = {}
        for tid, _, _, color in DEMO_TEAMS:
            out[tid] = {"start": set(), "numbers": {p["id"]: p["num"] for p in self.players[tid]},
                        "colors": {"primary": color}}
        return out
