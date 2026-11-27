"""Definición de mercados de props individuales."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Market:
    key: str
    label: str            # "remates"
    label_one: str        # "remate"
    lines: tuple[float, ...]
    positions: tuple[str, ...]          # posiciones elegibles (G, D, M, F)
    opp_side: str                       # 'for' = producción propia del rival; 'against' = lo que concede
    opp_stat: str
    prior_per90: dict                   # media a priori por posición (por 90')
    binary: bool = False

    def describe(self, line: float, side: str = "over") -> str:
        """Texto para el vídeo: 'Más de 1,5 remates'."""
        if self.binary:
            return {"cards": "Ve tarjeta", "goals": "Marca gol", "assists": "Da una asistencia"}[self.key]
        n = f"{line:.1f}".replace(".", ",")
        word = self.label
        return f"{'Más' if side == 'over' else 'Menos'} de {n} {word}"


OUTFIELD = ("D", "M", "F")

MARKETS: dict[str, Market] = {
    "shots": Market("shots", "remates", "remate", (0.5, 1.5, 2.5, 3.5), OUTFIELD, "against", "shots",
                    {"D": 0.55, "M": 1.15, "F": 2.4}),
    "shots_on_target": Market("shots_on_target", "remates a puerta", "remate a puerta", (0.5, 1.5, 2.5), OUTFIELD,
                              "against", "shots_on_target", {"D": 0.15, "M": 0.38, "F": 0.95}),
    "saves": Market("saves", "paradas", "parada", (1.5, 2.5, 3.5, 4.5), ("G",), "for", "shots_on_target",
                    {"G": 2.9}),
    "fouls_committed": Market("fouls_committed", "faltas cometidas", "falta cometida", (0.5, 1.5, 2.5), OUTFIELD,
                              "for", "fouls_drawn", {"D": 1.0, "M": 1.15, "F": 1.0}),
    "fouls_drawn": Market("fouls_drawn", "faltas recibidas", "falta recibida", (0.5, 1.5, 2.5), OUTFIELD,
                          "for", "fouls_committed", {"D": 0.8, "M": 1.2, "F": 1.4}),
    "tackles": Market("tackles", "entradas", "entrada", (0.5, 1.5, 2.5, 3.5), OUTFIELD, "against", "tackles",
                      {"D": 1.9, "M": 2.0, "F": 0.8}),
    "cards": Market("cards", "tarjetas", "tarjeta", (0.5,), OUTFIELD, "for", "fouls_drawn",
                    {"D": 0.21, "M": 0.2, "F": 0.14}, binary=True),
    "goals": Market("goals", "goles", "gol", (0.5,), OUTFIELD, "against", "goals",
                    {"D": 0.05, "M": 0.12, "F": 0.38}, binary=True),
    "assists": Market("assists", "asistencias", "asistencia", (0.5,), OUTFIELD, "against", "assists",
                      {"D": 0.05, "M": 0.12, "F": 0.16}, binary=True),
}
