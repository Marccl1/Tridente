"""Cuotas de referencia para props de jugador.

Orden de prioridad:
  1. Cuota introducida manualmente en el panel (verificada por ti en Bet365 España).
  2. TheStatsAPI (alternativa profesional: props de Bet365 con línea por jugador).
  3. API-Football /odds (bookmaker Bet365), si el mercado del jugador aparece.
Si no hay cuota verificable, la selección se marca como "sin cuota" y el sistema
muestra la cuota justa (1/p) y la cuota mínima con valor. Nunca se inventa una cuota."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta

from .. import config, log
from ..http import request
from . import api_football

# Nombres de mercado → clave interna
TSA_MARKETS = {
    "player_shots": "shots", "player_shots_on_target": "shots_on_target", "player_tackles": "tackles",
    "player_fouls_committed": "fouls_committed", "player_to_be_fouled": "fouls_drawn",
    "goalkeeper_saves": "saves", "anytime_goalscorer": "goals", "player_assists": "assists",
    "player_to_be_carded": "cards", "player_to_be_booked": "cards",
}
AF_PATTERNS = [  # (regex sobre el nombre de la apuesta, mercado)
    (r"shots?\s*on\s*target", "shots_on_target"), (r"\bshots?\b", "shots"), (r"tackles?", "tackles"),
    (r"fouls?\s*committed", "fouls_committed"), (r"(to be fouled|fouls?\s*(won|drawn))", "fouls_drawn"),
    (r"saves?", "saves"), (r"(anytime|goal\s*scorer)", "goals"), (r"assists?", "assists"),
    (r"(card|booked)", "cards"),
]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


def same_player(a: str, b: str) -> bool:
    """Coincidencia tolerante: 'L. Yamal' vs 'Lamine Yamal'."""
    na, nb = norm(a).split(), norm(b).split()
    if not na or not nb:
        return False
    if na[-1] != nb[-1]:
        return False
    return na[0][0] == nb[0][0] or len(na) == 1 or len(nb) == 1


class OddsBook:
    """Cuotas indexadas por (fixture_id, nombre jugador, mercado, línea)."""

    def __init__(self):
        self.items: list[dict] = []

    def add(self, fixture_id, player, market, line, odd, source, side="over"):
        try:
            odd = float(odd)
        except (TypeError, ValueError):
            return
        if odd <= 1.0:
            return
        self.items.append({"fixture_id": fixture_id, "player": player, "market": market,
                           "line": float(line) if line is not None else 0.5, "odd": odd,
                           "source": source, "side": side})

    def find(self, fixture_id, player, market, line, side="over"):
        for it in self.items:
            if (it["fixture_id"] == fixture_id and it["market"] == market and abs(it["line"] - line) < 1e-6
                    and it["side"] == side and same_player(it["player"], player)):
                return it
        return None


def load_api_football(book: OddsBook, fixture_id: int) -> None:
    try:
        data = api_football.odds(fixture_id)
    except Exception as e:
        log.event("odds", f"API-Football odds no disponible para {fixture_id}: {e}", "warn")
        return
    for entry in data:
        for bm in entry.get("bookmakers", []):
            for bet in bm.get("bets", []):
                bname = norm(bet.get("name", ""))
                if "player" not in bname and "scorer" not in bname and "card" not in bname:
                    continue
                market = next((m for rx, m in AF_PATTERNS if re.search(rx, bname)), None)
                if not market:
                    continue
                for v in bet.get("values", []):
                    raw = str(v.get("value", ""))
                    m = re.search(r"(over|under|más de|menos de)\s*([0-9]+(?:[.,]5)?)", raw, re.I)
                    line = float(m.group(2).replace(",", ".")) if m else 0.5
                    side = "under" if m and m.group(1).lower() in ("under", "menos de") else "over"
                    player = re.split(r"\s*[-–|:]\s*|\s+(over|under)\s+", raw, flags=re.I)[0]
                    book.add(fixture_id, player, market, line, v.get("odd"), f"Bet365 vía API-Football", side)


def load_thestatsapi(book: OddsBook, fixtures: list[dict]) -> None:
    """Requiere THESTATSAPI_KEY. Empareja partidos por equipos y fecha."""
    if not config.THESTATSAPI_KEY:
        return
    h = {"Authorization": f"Bearer {config.THESTATSAPI_KEY}"}
    base = "https://api.thestatsapi.com/api"
    for fx in fixtures:
        try:
            day = fx["kickoff"][:10]
            nxt = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
            res = request("GET", f"{base}/football/matches", headers=h,
                          params={"date_from": day, "date_to": nxt, "per_page": 100}).json()
            match = next((m for m in res.get("data", [])
                          if norm(fx["home"]).split()[0] in norm(m.get("home_team", {}).get("name", ""))
                          and norm(fx["away"]).split()[0] in norm(m.get("away_team", {}).get("name", ""))), None)
            if not match:
                continue
            od = request("GET", f"{base}/v2/football/matches/{match['id']}/odds/players", headers=h,
                         params={"bookmaker": "bet365"}).json().get("data", {})
            log.usage("thestatsapi", 2, "requests", 0)
            for bm in od.get("bookmakers", []):
                for mk in bm.get("markets", []):
                    market = TSA_MARKETS.get(mk.get("name"))
                    if not market:
                        continue
                    for p in mk.get("players", []):
                        side = "under" if str(p.get("market_type", "Over")).lower() == "under" else "over"
                        book.add(fx["fixture_id"], p.get("name", ""), market, p.get("line", 0.5),
                                 p.get("odd"), f"{bm.get('bookmaker', 'Bet365')} vía TheStatsAPI", side)
        except Exception as e:
            log.event("odds", f"TheStatsAPI sin datos para {fx.get('label')}: {e}", "warn")


def build_book(fixtures: list[dict]) -> OddsBook:
    book = OddsBook()
    if config.DEMO_MODE:
        return book
    load_thestatsapi(book, fixtures)
    if config.API_FOOTBALL_KEY:
        for fx in fixtures:
            load_api_football(book, fx["fixture_id"])
    return book
