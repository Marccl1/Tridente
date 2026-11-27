"""Competiciones priorizadas (IDs de API-Football) y prioridades por día."""
from __future__ import annotations

from datetime import date

# id: (nombre corto, hashtag, peso de prioridad)
COMPETITIONS: dict[int, tuple[str, str, float]] = {
    140: ("LaLiga", "#LaLiga", 1.00),
    39: ("Premier League", "#PremierLeague", 1.00),
    78: ("Bundesliga", "#Bundesliga", 0.95),
    135: ("Serie A", "#SerieA", 0.95),
    61: ("Ligue 1", "#Ligue1", 0.90),
    2: ("Champions League", "#ChampionsLeague", 1.05),
    3: ("Europa League", "#EuropaLeague", 0.95),
    848: ("Conference League", "#ConferenceLeague", 0.85),
}

BIG5 = {140, 39, 78, 135, 61}
UEFA = {2, 3, 848}


def leagues_for(day: date, extra: list[int] | None = None) -> set[int]:
    """Fin de semana: grandes ligas. Entre semana: UEFA + grandes ligas (+ extras)."""
    # Las grandes ligas y las UEFA se consideran siempre: el calendario decide qué hay
    # cada día (entre semana suelen ser UEFA; en fin de semana, ligas).
    ids = set(BIG5) | UEFA | set(extra or [])
    return ids


def name(league_id: int, fallback: str = "") -> str:
    return COMPETITIONS.get(league_id, (fallback or str(league_id), "", 0.7))[0]


def weight(league_id: int) -> float:
    return COMPETITIONS.get(league_id, ("", "", 0.75))[2]


def hashtag(league_id: int) -> str | None:
    tag = COMPETITIONS.get(league_id, ("", "", 0))[1]
    return tag or None
