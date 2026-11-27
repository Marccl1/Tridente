"""Motor de análisis: evalúa todos los jugadores × mercados × líneas de la jornada y
selecciona las mejores selecciones con justificación objetiva y trazable."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from statistics import mean
from typing import Protocol

from .. import competitions
from . import stats
from .markets import MARKETS, Market

OPP_PHRASE = {
    "shots": "{opp} concede {v} remates por partido",
    "shots_on_target": "{opp} concede {v} remates a puerta por partido",
    "saves": "{opp} genera {v} remates a puerta por partido",
    "fouls_committed": "{opp} recibe {v} faltas por partido",
    "fouls_drawn": "{opp} comete {v} faltas por partido",
    "tackles": "{opp} sufre {v} entradas por partido",
    "cards": "{opp} recibe {v} faltas por partido",
    "goals": "{opp} encaja {v} goles por partido",
    "assists": "{opp} concede {v} asistencias por partido",
}

MARKET_WEIGHT = {"shots": 1.0, "shots_on_target": 1.0, "saves": 0.97, "fouls_committed": 0.97,
                 "fouls_drawn": 0.97, "tackles": 0.95, "cards": 0.85, "goals": 0.8, "assists": 0.8}


class DataSource(Protocol):
    name: str

    def day_fixtures(self, day: str, league_ids: set[int]) -> list[dict]: ...
    def team_history(self, team_id: int) -> list[dict]: ...
    def injuries(self, fixture_id: int) -> dict[int, str]: ...
    def lineups(self, fixture_id: int) -> dict[int, dict]: ...


@dataclass
class Appearance:
    fid: int
    date: str
    league_id: int
    is_home: bool
    minutes: float
    started: bool
    values: dict
    opponent: str


@dataclass
class PlayerHist:
    id: int
    name: str
    team_id: int
    pos: str
    number: int | None
    apps: list[Appearance] = field(default_factory=list)   # más reciente primero


def fmt(x: float, d: int = 1) -> str:
    """Número en formato español: 2.35 -> '2,4'."""
    s = f"{x:.{d}f}"
    if d > 0:
        s = s.rstrip("0").rstrip(".") if "." in s else s
    return s.replace(".", ",")


# ---------------------------------------------------------------- agregados
def team_profiles(histories: dict[int, list[dict]]) -> dict[int, dict]:
    """Media por partido de lo que cada equipo produce ('for') y concede ('against')."""
    out = {}
    keys = ["shots", "shots_on_target", "saves", "tackles", "fouls_committed", "fouls_drawn", "cards", "goals", "assists"]
    for tid, fxs in histories.items():
        acc_for, acc_against = defaultdict(list), defaultdict(list)
        for fx in fxs:
            own = [p for p in fx["players"] if p["team_id"] == tid]
            opp = [p for p in fx["players"] if p["team_id"] != tid]
            if not own or not opp:
                continue
            for k in keys:
                acc_for[k].append(sum(p.get(k, 0) for p in own))
                acc_against[k].append(sum(p.get(k, 0) for p in opp))
        out[tid] = {"for": {k: mean(v) for k, v in acc_for.items() if v},
                    "against": {k: mean(v) for k, v in acc_against.items() if v},
                    "n": len(acc_for["shots"])}
    return out


def referee_profiles(histories: dict[int, list[dict]]) -> tuple[dict[str, dict], dict]:
    seen, by_ref = set(), defaultdict(list)
    all_cards, all_fouls = [], []
    for fxs in histories.values():
        for fx in fxs:
            if fx["id"] in seen:
                continue
            seen.add(fx["id"])
            c = sum(p.get("cards", 0) for p in fx["players"])
            f = sum(p.get("fouls_committed", 0) for p in fx["players"])
            all_cards.append(c)
            all_fouls.append(f)
            ref = (fx.get("referee") or "").split(",")[0].strip()
            if ref:
                by_ref[ref].append((c, f))
    avg = {"cards": mean(all_cards) if all_cards else 4.0, "fouls": mean(all_fouls) if all_fouls else 22.0}
    return ({r: {"cards": mean(x[0] for x in v), "fouls": mean(x[1] for x in v), "n": len(v)}
             for r, v in by_ref.items()}, avg)


def player_histories(team_id: int, fxs: list[dict]) -> dict[int, PlayerHist]:
    players: dict[int, PlayerHist] = {}
    for fx in sorted(fxs, key=lambda f: f["date"], reverse=True):
        is_home = fx["home_id"] == team_id
        opp = fx["away"] if is_home else fx["home"]
        for p in fx["players"]:
            if p["team_id"] != team_id or not p.get("min"):
                continue
            ph = players.get(p["id"])
            if ph is None:
                ph = players[p["id"]] = PlayerHist(p["id"], p["name"], team_id, p.get("pos") or "M", p.get("num"))
            ph.apps.append(Appearance(fx["id"], fx["date"], fx["league_id"], is_home, float(p["min"]),
                                      not p.get("sub", False), {k: p.get(k, 0) for k in MARKETS}, opp))
    return players


def position_priors(all_players: list[PlayerHist]) -> dict[str, dict[str, float]]:
    """Media por 90' por posición en la muestra (se mezcla con el prior fijo)."""
    acc = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    for ph in all_players:
        for a in ph.apps:
            for k in MARKETS:
                acc[ph.pos][k][0] += a.values[k]
                acc[ph.pos][k][1] += a.minutes
    out = {}
    for pos, d in acc.items():
        out[pos] = {}
        for k, (s, m) in d.items():
            base = MARKETS[k].prior_per90.get(pos, 0.5)
            emp = s / m * 90 if m > 900 else base
            out[pos][k] = 0.5 * base + 0.5 * emp
    return out


# ---------------------------------------------------------------- evaluación
def hit_rate(apps: list[Appearance], key: str, line: float, n: int, min_minutes: int = 60) -> tuple[int, int]:
    sel = [a for a in apps if a.minutes >= min_minutes][:n]
    return sum(1 for a in sel if a.values[key] > line), len(sel)


def per90(apps: list[Appearance], key: str) -> float:
    m = sum(a.minutes for a in apps)
    return sum(a.values[key] for a in apps) / m * 90 if m else 0.0


def evaluate_fixture(fx: dict, histories: dict[int, list[dict]], profiles: dict, refs: tuple, pos_prior: dict,
                     injuries: dict[int, str], lineups: dict[int, dict], odds_book, settings: dict) -> tuple[list[dict], dict]:
    cands: list[dict] = []
    rejected = defaultdict(int)
    ref_name = (fx.get("referee") or "").split(",")[0].strip()
    ref_prof, ref_avg = refs
    enabled = set(settings.get("enabled_markets") or MARKETS)
    min_sample = int(settings.get("min_sample", 8))
    lo, hi = float(settings.get("target_prob_low", 0.6)), float(settings.get("target_prob_high", 0.82))
    min_prob = float(settings.get("min_probability", 0.58))
    min_edge = float(settings.get("min_edge", 0.03))

    for side in ("home", "away"):
        tid = fx[f"{side}_id"]
        opp_id = fx["away_id" if side == "home" else "home_id"]
        is_home = side == "home"
        team_name, opp_name = fx[side], fx["away" if side == "home" else "home"]
        team_fxs = histories.get(tid, [])
        last5 = sorted(team_fxs, key=lambda f: f["date"], reverse=True)[:5]
        lu = lineups.get(tid)
        for ph in player_histories(tid, team_fxs).values():
            if injuries.get(ph.id) == "out":
                rejected["lesión/sanción"] += 1
                continue
            if lu and lu.get("start"):
                if ph.id not in lu["start"]:
                    rejected["no titular"] += 1
                    continue
                start_prob, lineup_status = 1.0, "starting"
            else:
                started = sum(1 for f in last5 if any(a.fid == f["id"] and a.started for a in ph.apps))
                start_prob, lineup_status = started / max(1, len(last5)), "projected"
                if start_prob < 0.6:
                    rejected["titularidad incierta"] += 1
                    continue
            model_apps = [a for a in ph.apps if a.minutes >= 20][:20]
            if sum(1 for a in model_apps if a.minutes >= 45) < min_sample:
                rejected["muestra insuficiente"] += 1
                continue
            starts = [a.minutes for a in ph.apps if a.started][:10]
            exp_min = min(92.0, mean(starts)) if starts else 75.0
            if exp_min < 55:
                rejected["pocos minutos esperados"] += 1
                continue
            doubtful = injuries.get(ph.id) == "doubtful"

            for mkey, mk in MARKETS.items():
                if mkey not in enabled or ph.pos not in mk.positions:
                    continue
                cand = _evaluate_market(fx, ph, mk, model_apps, is_home, team_name, opp_name, opp_id, profiles,
                                        ref_name, ref_prof, ref_avg, pos_prior, exp_min, start_prob, lineup_status,
                                        doubtful, lu, odds_book, lo, hi, min_prob, min_edge)
                if cand is None:
                    rejected["sin línea con valor"] += 1
                    continue
                cands.append(cand)
    return cands, dict(rejected)


def _evaluate_market(fx, ph: PlayerHist, mk: Market, apps, is_home, team_name, opp_name, opp_id, profiles,
                     ref_name, ref_prof, ref_avg, pos_prior, exp_min, start_prob, lineup_status, doubtful, lu,
                     odds_book, lo, hi, min_prob, min_edge):
    key = mk.key
    counts = [a.values[key] for a in apps]
    mins = [a.minutes for a in apps]
    prior = pos_prior.get(ph.pos, {}).get(key, mk.prior_per90.get(ph.pos, 0.5))
    post = stats.posterior(counts, mins, prior)
    if post.rate90 < 0.05:
        return None

    # --- factores de ajuste
    home_apps = [a for a in apps if a.is_home]
    away_apps = [a for a in apps if not a.is_home]
    overall = per90(apps, key) or post.rate90
    venue_apps = home_apps if is_home else away_apps
    venue_raw = (per90(venue_apps, key) / overall) if overall and venue_apps else 1.0
    f_venue = stats.shrink(venue_raw, len(venue_apps), k=8, lo=0.8, hi=1.25)

    comp_apps = [a for a in apps if a.league_id == fx["league_id"]]
    comp_raw = (per90(comp_apps, key) / overall) if overall and comp_apps else 1.0
    f_comp = stats.shrink(comp_raw, len(comp_apps), k=10, lo=0.85, hi=1.15)

    opp = profiles.get(opp_id, {})
    opp_val = opp.get(mk.opp_side, {}).get(mk.opp_stat)
    sample_vals = [p.get(mk.opp_side, {}).get(mk.opp_stat) for p in profiles.values()]
    sample_vals = [v for v in sample_vals if v is not None]
    sample_avg = mean(sample_vals) if sample_vals else None
    f_opp = stats.shrink(opp_val / sample_avg, opp.get("n", 0), k=8, lo=0.7, hi=1.4) if opp_val and sample_avg else 1.0

    f_ref, ref_info = 1.0, None
    if key in ("cards", "fouls_committed", "fouls_drawn") and ref_name in ref_prof:
        rp = ref_prof[ref_name]
        metric = "cards" if key == "cards" else "fouls"
        f_ref = stats.shrink(rp[metric] / ref_avg[metric], rp["n"], k=6, lo=0.8, hi=1.3)
        ref_info = {"name": ref_name, "per_match": round(rp[metric], 2), "avg": round(ref_avg[metric], 2),
                    "n": rp["n"], "factor": round(f_ref, 3)}

    factor = f_venue * f_comp * f_opp * f_ref
    exposure = exp_min / 90.0

    # --- evaluar líneas
    options = []
    for line in mk.lines:
        k = int(math.floor(line)) + 1
        p = stats.prob_at_least(post, k, exposure, factor)
        od = odds_book.find(fx["fixture_id"], ph.name, key, line) if odds_book else None
        options.append((line, p, od))

    best = None
    priced = [(l, p, od) for l, p, od in options if od and p >= min_prob and stats.expected_value(p, od["odd"]) >= min_edge]
    if priced:
        best = max(priced, key=lambda t: stats.expected_value(t[1], t[2]["odd"]))
    else:
        band = [(l, p, od) for l, p, od in options if lo <= p <= hi]
        if band:
            best = max(band, key=lambda t: t[0])  # la línea más alta dentro de la banda
    if best is None:
        return None
    line, p, od = best

    h5, n5 = hit_rate(apps, key, line, 5)
    h10, n10 = hit_rate(apps, key, line, 10)
    h20, n20 = hit_rate(apps, key, line, 20)
    emp = h20 / n20 if n20 else p
    ci = stats.wilson_interval(h20, n20)

    sample_score = post.n_eff / (post.n_eff + 4)
    agreement = 1 - min(0.5, abs(p - emp))
    start_cert = 1.0 if lineup_status == "starting" else 0.7 + 0.3 * start_prob
    conf = 100 * sample_score * agreement * start_cert * (0.85 if doubtful else 1.0)

    ev = stats.expected_value(p, od["odd"]) if od else None
    weight = MARKET_WEIGHT.get(key, 0.9) * competitions.weight(fx["league_id"])
    score = (ev if ev is not None else 0) * 2 + (p - 0.5) * (conf / 100) * weight

    last10 = [a for a in apps if a.minutes >= 45][:10]
    pos_avg = mk.prior_per90.get(ph.pos, prior)
    colors = dict((lu or {}).get("colors") or {})
    if not colors.get("primary"):
        colors["primary"] = fx.get(f"{'home' if is_home else 'away'}_color")
    number = ((lu or {}).get("numbers") or {}).get(ph.id) or ph.number

    selection = mk.describe(line)
    facts = {
        "line": line, "hits10": h10, "n10": n10, "hits5": h5, "n5": n5, "hits20": h20, "n20": n20,
        "per90": round(post.rate90, 2), "pos_avg": round(pos_avg, 2), "prob_pct": round(p * 100),
        "fair_odds": round(stats.fair_odds(p), 2), "exp_min": round(exp_min),
    }
    reasons = [f"Supera la línea ({fmt(line)}) en {h10} de sus últimos {n10} partidos con más de 60 minutos"
               if not mk.binary else f"Lo ha conseguido en {h10} de sus últimos {n10} partidos con más de 60 minutos",
               f"Promedia {fmt(post.rate90, 2)} {mk.label} por 90 minutos (media de su posición: {fmt(pos_avg, 2)})"]
    if opp_val is not None and sample_avg:
        phrase = OPP_PHRASE[key].format(opp=opp_name, v=fmt(opp_val))
        reasons.append(f"{phrase} (media de los equipos analizados: {fmt(sample_avg)})")
        facts.update({"opp_val": round(opp_val, 1), "opp_avg": round(sample_avg, 1)})
    if venue_apps:
        facts["venue_per90"] = round(per90(venue_apps, key), 2)
        reasons.append(f"Como {'local' if is_home else 'visitante'} promedia {fmt(per90(venue_apps, key), 2)} por 90 minutos ({len(venue_apps)} partidos)")
    if ref_info:
        facts["ref_per_match"] = round(ref_info["per_match"], 1)
        reasons.append(f"Árbitro {ref_name}: {fmt(ref_info['per_match'])} {'tarjetas' if key == 'cards' else 'faltas'} por partido en la muestra ({ref_info['n']} partidos)")
    if od:
        facts.update({"odds": od["odd"], "ev_pct": round(ev * 100, 1)})

    return {
        "fixture_id": fx["fixture_id"], "league_id": fx["league_id"], "competition": fx["competition"],
        "match_label": fx["label"], "kickoff": fx["kickoff"], "player_id": ph.id, "player_name": ph.name,
        "team": team_name, "team_id": ph.team_id, "opponent": opp_name, "is_home": is_home, "position": ph.pos,
        "number": number, "team_color": colors.get("primary"), "team_code": fx.get(f"{'home' if is_home else 'away'}_code"),
        "market": key, "market_label": mk.label, "line": line, "side": "over", "selection_text": selection,
        "prob": round(p, 4), "fair_odds": round(stats.fair_odds(p), 2),
        "min_value_odds": round(stats.fair_odds(p) * (1 + min_edge), 2),
        "ref_odds": od["odd"] if od else None, "odds_source": od["source"] if od else None,
        "odds_verified": bool(od), "implied_prob": round(1 / od["odd"], 4) if od else None,
        "ev": round(ev, 4) if ev is not None else None,
        "hit_rates": {"l5": [h5, n5], "l10": [h10, n10], "l20": [h20, n20], "ci90_l20": [round(ci[0], 3), round(ci[1], 3)]},
        "last10_values": [a.values[key] for a in reversed(last10)],
        "last10_opponents": [a.opponent for a in reversed(last10)],
        "per90": {"model": round(post.rate90, 3), "position_avg": round(pos_avg, 3),
                  "l5": round(per90([a for a in apps][:5], key), 3), "l10": round(per90(apps[:10], key), 3),
                  "l20": round(per90(apps[:20], key), 3)},
        "splits": {"home_per90": round(per90(home_apps, key), 3), "away_per90": round(per90(away_apps, key), 3),
                   "n_home": len(home_apps), "n_away": len(away_apps),
                   "competition_per90": round(per90(comp_apps, key), 3), "n_competition": len(comp_apps)},
        "factors": {"venue": round(f_venue, 3), "competition": round(f_comp, 3), "opponent": round(f_opp, 3),
                    "referee": round(f_ref, 3), "total": round(factor, 3)},
        "opponent_profile": {"value": round(opp_val, 2) if opp_val else None,
                             "sample_avg": round(sample_avg, 2) if sample_avg else None, "n": opp.get("n", 0)},
        "referee": ref_info, "expected_minutes": round(exp_min), "start_prob": round(start_prob, 2),
        "lineup_status": lineup_status, "conditional": lineup_status != "starting", "doubtful": doubtful,
        "sample_n": post.n, "n_eff": round(post.n_eff, 2), "confidence": round(conf, 1), "score": round(score, 5),
        "reasons": reasons, "facts": facts,
    }


def select(cands: list[dict], max_picks: int = 3) -> list[dict]:
    """Prioriza valor esperado verificado; después probabilidad × confianza.
    Diversidad: 1 por partido, 1 por jugador, máx. 2 por mercado."""
    ordered = sorted(cands, key=lambda c: (c["ev"] is not None and c["ev"] > 0, c["score"]), reverse=True)
    picks, used_fx, used_pl, per_market = [], set(), set(), defaultdict(int)
    for c in ordered:
        if c["fixture_id"] in used_fx or c["player_id"] in used_pl or per_market[c["market"]] >= 2:
            continue
        if c["confidence"] < 45:
            continue
        picks.append(c)
        used_fx.add(c["fixture_id"])
        used_pl.add(c["player_id"])
        per_market[c["market"]] += 1
        if len(picks) == max_picks:
            break
    for i, p in enumerate(picks, 1):
        p["rank"] = i
    return picks


def analyze_day(source: DataSource, day: str, settings: dict, odds_loader=None, log=None) -> dict:
    leagues = competitions.leagues_for(datetime.fromisoformat(day).date(), settings.get("extra_league_ids"))
    fixtures = source.day_fixtures(day, leagues)
    say = log or (lambda *_: None)
    say("analyze", f"{len(fixtures)} partidos relevantes el {day}")
    if not fixtures:
        return {"date": day, "fixtures": [], "candidates": [], "picks": [], "summary": {"fixtures": 0}}

    team_ids = {fx["home_id"] for fx in fixtures} | {fx["away_id"] for fx in fixtures}
    histories, errors = {}, []
    for tid in team_ids:
        try:
            histories[tid] = source.team_history(tid)
        except Exception as e:
            say("analyze", f"Sin historial para equipo {tid}: {e}", "warn")
            errors.append(str(e))
            histories[tid] = []
    if errors and not any(histories.values()):
        raise RuntimeError(f"No se pudo descargar el historial de ningún equipo: {errors[0][:300]}")
    profiles = team_profiles(histories)
    refs = referee_profiles(histories)
    all_players = [ph for tid in team_ids for ph in player_histories(tid, histories[tid]).values()]
    pos_prior = position_priors(all_players)
    odds_book = odds_loader(fixtures) if odds_loader else None

    candidates, rejected = [], defaultdict(int)
    for fx in fixtures:
        try:
            inj = source.injuries(fx["fixture_id"])
        except Exception:
            inj = {}
        try:
            lu = source.lineups(fx["fixture_id"])
        except Exception:
            lu = {}
        c, r = evaluate_fixture(fx, histories, profiles, refs, pos_prior, inj, lu, odds_book, settings)
        candidates += c
        for k, v in r.items():
            rejected[k] += v

    picks = select(candidates, int(settings.get("max_picks", 3)))
    candidates.sort(key=lambda c: c["score"], reverse=True)
    n_markets = sum(len(MARKETS[c["market"]].lines) for c in candidates)
    return {
        "date": day, "generated_at": datetime.now(timezone.utc).isoformat(), "source": source.name,
        "fixtures": [{k: fx[k] for k in ("fixture_id", "label", "competition", "kickoff", "referee", "league_id")}
                     for fx in fixtures],
        "summary": {"fixtures": len(fixtures), "players_evaluated": len(all_players),
                    "candidates": len(candidates), "lines_evaluated": n_markets,
                    "competitions": sorted({fx["competition"] for fx in fixtures}),
                    "rejected": dict(rejected), "odds_found": len(odds_book.items) if odds_book else 0},
        "candidates": candidates[:60],
        "picks": picks,
    }
