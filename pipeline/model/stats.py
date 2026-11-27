"""Núcleo probabilístico.

Modelo Gamma-Poisson (bayesiano) por jugador y mercado:
  * La tasa por 90' del jugador tiene un prior Gamma centrado en la media de su
    posición (equivalente a K0 partidos), actualizado con sus últimos 20 partidos
    ponderados por recencia (vida media de 8 partidos).
  * La distribución predictiva del conteo en el próximo partido es una binomial
    negativa, que incorpora la incertidumbre por tamaño de muestra.
  * Se impone una sobredispersión mínima (R_MAX) porque los conteos en fútbol
    (remates, faltas...) varían más que una Poisson pura.
  * Ajustes multiplicativos (rival, local/visitante, árbitro) contraídos hacia 1
    según el tamaño de su propia muestra.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


K0 = 3.0          # fuerza del prior (en "partidos de 90'")
HALF_LIFE = 8.0   # vida media de la ponderación por recencia (partidos)
R_MAX = 9.0       # sobredispersión mínima


@dataclass
class Posterior:
    alpha: float
    beta: float
    n_eff: float      # suma de pesos (partidos efectivos)
    n: int            # partidos reales

    @property
    def rate90(self) -> float:
        return self.alpha / self.beta


def recency_weights(n: int, half_life: float = HALF_LIFE) -> list[float]:
    """Pesos para partidos ordenados del más reciente al más antiguo."""
    return [0.5 ** (i / half_life) for i in range(n)]


def posterior(counts: list[float], minutes: list[float], prior_rate90: float, k0: float = K0) -> Posterior:
    w = recency_weights(len(counts))
    a = k0 * prior_rate90 + sum(wi * c for wi, c in zip(w, counts))
    b = k0 + sum(wi * m / 90.0 for wi, m in zip(w, minutes))
    return Posterior(alpha=max(a, 1e-6), beta=max(b, 1e-6), n_eff=sum(w), n=len(counts))


def prob_at_least(post: Posterior, k: int, exposure90: float, factor: float = 1.0) -> float:
    """P(X >= k) en el próximo partido con exposición (minutos/90) y ajuste."""
    if k <= 0:
        return 1.0
    mu = post.rate90 * exposure90 * factor
    if mu <= 0:
        return 0.0
    r = min(post.alpha, R_MAX)
    p = r / (r + mu)  # parametrización con media mu
    return max(0.0, 1.0 - sum(nbinom_pmf(x, r, p) for x in range(k)))


def nbinom_pmf(x: int, r: float, p: float) -> float:
    """Binomial negativa (r real): P(X=x) = Γ(x+r)/(Γ(r)x!) p^r (1-p)^x."""
    return math.exp(math.lgamma(x + r) - math.lgamma(r) - math.lgamma(x + 1) + r * math.log(p) + x * math.log1p(-p))


def shrink(raw: float, n: float, k: float = 10.0, lo: float = 0.6, hi: float = 1.6) -> float:
    """Contrae un factor multiplicativo hacia 1 según su muestra."""
    if not math.isfinite(raw) or raw <= 0:
        return 1.0
    w = n / (n + k)
    return max(lo, min(hi, 1.0 + w * (raw - 1.0)))


def implied_prob(odds: float) -> float:
    return 1.0 / odds


def expected_value(p: float, odds: float) -> float:
    return p * odds - 1.0


def fair_odds(p: float) -> float:
    return 1.0 / max(p, 1e-9)


def wilson_interval(hits: int, n: int, z: float = 1.64) -> tuple[float, float]:
    """Intervalo de confianza (90%) para el % histórico de cumplimiento."""
    if n == 0:
        return (0.0, 1.0)
    phat = hits / n
    den = 1 + z * z / n
    centre = phat + z * z / (2 * n)
    margin = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n))
    return (max(0.0, (centre - margin) / den), min(1.0, (centre + margin) / den))
