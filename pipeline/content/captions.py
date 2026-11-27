"""Descripción de Instagram + hashtags.

Instagram limita a 5 hashtags por publicación (desde diciembre de 2025), así que se
eligen 5 con criterio: competición, protagonista, nicho de análisis y audiencia
española. Las palabras clave en la descripción ayudan a la búsqueda de Instagram."""
from __future__ import annotations

import re
import unicodedata

from .. import competitions
from ..model.engine import fmt

DISCLAIMER = ("🔞 Contenido para mayores de 18 años. Análisis estadístico informativo: no es una recomendación "
              "ni garantiza resultados. Juega con responsabilidad · jugarbien.es")
NUM_EMOJI = ["1️⃣", "2️⃣", "3️⃣"]
NICHE_TAGS = ["#AnalisisFutbol", "#EstadisticasFutbol", "#DatosFutbol", "#PropsFutbol"]
SPAIN_TAGS = ["#FutbolEspañol", "#Futbol"]
CTAS = ["¿Con cuál te quedas? Te leo en comentarios 👇", "Guárdalo para el partido y dime cuál ves más clara 👇",
        "Comenta cuál te convence más y sígueme para el análisis de mañana 👇"]


def to_tag(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"\b(FC|CF|AC|SC|SSC|AS|RC|CA|UD|CD|SD|RCD|VfB|VfL|TSG|1\.)\b", "", s)
    return "#" + "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", s))


def hashtags(picks: list[dict], seed: int = 0) -> list[str]:
    comp_tags = []
    for p in picks:
        t = competitions.hashtag(p["league_id"])
        if t and t not in comp_tags:
            comp_tags.append(t)
    star = picks[-1] if picks else None   # la última presentada = la más sólida
    tags = []
    if comp_tags:
        tags.append(comp_tags[0])
    if star:
        tags.append(to_tag(star["player_name"].split()[-1]))
        tags.append(to_tag(star["team"]))
    tags.append(NICHE_TAGS[seed % len(NICHE_TAGS)])
    tags.append(comp_tags[1] if len(comp_tags) > 1 else SPAIN_TAGS[seed % 2])
    out = []
    for t in tags:
        if len(t) > 2 and t.lower() not in [o.lower() for o in out]:
            out.append(t)
    for t in NICHE_TAGS + SPAIN_TAGS:  # completa hasta 5 si hubo duplicados
        if len(out) >= 5:
            break
        if t.lower() not in [o.lower() for o in out]:
            out.append(t)
    return out[:5]


def build_caption(picks: list[dict], script: dict, summary: dict, seed: int = 0,
                  voice_attribution: bool = True) -> tuple[str, list[str]]:
    opening = (script.get("caption_opening") or "Los números de la jornada señalan a estos jugadores").strip()
    lines = [f"{opening} 📊", ""]
    for i, p in enumerate(picks):
        f = p["facts"]
        just = f"{f['hits10']}/{f['n10']} en sus últimos partidos · {fmt(f['per90'], 1)} por 90'"
        if "opp_val" in f:
            just += f" · rival: {fmt(f['opp_val'])} por partido"
        cond = " (si es titular)" if p.get("conditional") else ""
        lines.append(f"{NUM_EMOJI[i]} {p['player_name']} ({p['team']}) — {p['selection_text']}{cond}")
        lines.append(f"   ↳ {just}")
    comps = " · ".join(sorted({p["competition"] for p in picks}))
    lines += ["", f"🏆 {comps}",
              f"🔎 {summary.get('fixtures', 0)} partidos y {summary.get('players_evaluated', 0)} jugadores analizados: "
              f"remates, faltas, entradas, paradas y tarjetas.", "", CTAS[seed % len(CTAS)], "", DISCLAIMER]
    if voice_attribution:  # obligatorio en el plan gratuito de ElevenLabs
        lines.append("🎙️ Voz generada con ElevenLabs")
    tags = hashtags(picks, seed)
    return "\n".join(lines) + "\n\n" + " ".join(tags), tags
