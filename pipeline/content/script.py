"""Generación del guion (50-60 s) con verificación anti-invención.

1. El LLM recibe SOLO datos verificados (selecciones + hechos numéricos).
2. Un validador comprueba que cada número del guion existe en esos datos, que no hay
   promesas de ganancia ni marcas de casas de apuestas, la longitud y la variedad del gancho.
3. Si el LLM falla dos veces (o no hay clave), se usa una plantilla determinista."""
from __future__ import annotations

import difflib
import json
import random
import re
import unicodedata
from datetime import datetime

from num2words import num2words

from .. import config
from ..model.engine import fmt
from . import llm

SEGMENTS = ("hook", "intro", "picks", "outro")
BANNED = [
    r"apuesta segura", r"dinero f[aá]cil", r"gana(r|s)? dinero", r"garantiz", r"\bfij[oa]s?\b", r"no falla",
    r"100 ?%", r"pelotazo", r"forrar", r"hazte rico", r"bet ?365", r"codere", r"betfair", r"winamax", r"sportium",
    r"luckia", r"bwin", r"william hill", r"\bbono\b", r"c[oó]digo promocional", r"\bstake\b", r"seguro que",
    r"\bcasa de apuestas\b", r"ganancia segura", r"invierte",
]
WORD_LIMITS = {"hook": (5, 14), "intro": (3, 12), "outro": (9, 18)}
TOTAL_WORDS = (85, 130)
SPOKEN_MAX = 136   # palabras habladas (números en letra) ≈ 54 s a ~2,9 palabras/s


def strip_accents(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def _num_words_map() -> dict[str, float]:
    m = {}
    for n in range(0, 101):
        m[strip_accents(num2words(n, lang="es")).lower()] = float(n)
    m.update({"un": 1.0, "una": 1.0, "veintiun": 21.0})
    return m


NUM_WORDS = _num_words_map()


def word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def spoken_words(text: str) -> int:
    from .tts import speakable
    return sum(len(speakable(w, {}).split()) for w in text.split())


def numbers_in(text: str) -> list[float]:
    """Números en cifras y en letra ('ocho de diez', 'uno coma cinco', 'dos y medio')."""
    out = []
    t = strip_accents(text.lower())
    for m in re.finditer(r"\d+(?:[.,]\d+)?", t):
        out.append(float(m.group(0).replace(",", ".")))
    tokens = re.findall(r"[a-z]+", t)
    i = 0
    while i < len(tokens):
        matched = False
        for span in (4, 3, 2, 1):
            phrase = " ".join(tokens[i:i + span])
            if phrase in NUM_WORDS:
                val = NUM_WORDS[phrase]
                j = i + span
                if j + 1 < len(tokens) and tokens[j] == "coma" and tokens[j + 1] in NUM_WORDS:
                    dec = NUM_WORDS[tokens[j + 1]]
                    val = float(f"{int(val)}.{int(dec)}")
                    j += 2
                elif j + 1 < len(tokens) and tokens[j] == "y" and tokens[j + 1] in ("medio", "media"):
                    val += 0.5
                    j += 2
                if phrase not in ("un", "una"):  # artículos: no son datos
                    out.append(val)
                i = j
                matched = True
                break
        if not matched:
            i += 1
    return out


def allowed_numbers(picks: list[dict], summary: dict) -> set[float]:
    vals: set[float] = {0.0, 1.0, 2.0, 3.0, 90.0, 18.0}  # tres selecciones, 90 minutos, +18...
    def add(v):
        if isinstance(v, (int, float)):
            for d in (0, 1, 2):
                vals.add(round(float(v), d))
            vals.add(float(v))
    for k in ("fixtures", "players_evaluated", "candidates", "lines_evaluated"):
        add(summary.get(k))
    for p in picks:
        for v in p.get("facts", {}).values():
            add(v)
        add(p.get("line"))
        if p.get("line") is not None:
            add(int(p["line"] + 0.5))
        add(round(p.get("prob", 0) * 100))
        if p.get("kickoff"):
            try:
                ko = datetime.fromisoformat(p["kickoff"].replace("Z", "+00:00")).astimezone(config.TZ)
                add(ko.hour); add(ko.minute); add(ko.hour % 12 or 12)
            except ValueError:
                pass
    return vals


def validate(script: dict, picks: list[dict], summary: dict, recent_hooks: list[str]) -> list[str]:
    errs = []
    for k in SEGMENTS:
        if k not in script:
            errs.append(f"falta el segmento '{k}'")
    if errs:
        return errs
    if len(script["picks"]) != len(picks):
        errs.append(f"debe haber exactamente {len(picks)} bloques de selección")
    full = " ".join([script["hook"], script["intro"], *script["picks"], script["outro"]])
    low = strip_accents(full.lower())
    for rx in BANNED:
        if re.search(strip_accents(rx), low):
            errs.append(f"expresión no permitida: {rx}")
    allowed = allowed_numbers(picks, summary)
    for n in numbers_in(full):
        if not any(abs(n - a) < 0.051 for a in allowed):
            errs.append(f"número no verificado en el guion: {fmt(n, 2)}")
    for k, (lo, hi) in WORD_LIMITS.items():
        wc = word_count(script[k])
        if not lo <= wc <= hi:
            errs.append(f"'{k}' tiene {wc} palabras (rango {lo}-{hi})")
    per_pick = (18, 36) if len(picks) == 3 else (28, 48) if len(picks) == 2 else (40, 70)
    for i, (txt, p) in enumerate(zip(script["picks"], picks)):
        wc = word_count(txt)
        if not per_pick[0] <= wc <= per_pick[1]:
            errs.append(f"selección {i + 1} tiene {wc} palabras (rango {per_pick[0]}-{per_pick[1]})")
        surname = strip_accents(p["player_name"].split()[-1].lower())
        if surname not in strip_accents(txt.lower()):
            errs.append(f"la selección {i + 1} no menciona a {p['player_name']}")
    total = word_count(full)
    if not TOTAL_WORDS[0] <= total <= TOTAL_WORDS[1]:
        errs.append(f"el guion tiene {total} palabras (objetivo {TOTAL_WORDS[0]}-{TOTAL_WORDS[1]})")
    spoken = spoken_words(full)
    if spoken > SPOKEN_MAX:
        errs.append(f"leído en voz alta son {spoken} palabras (máx. {SPOKEN_MAX}): usa menos cifras con decimales o acorta")
    for h in recent_hooks:
        if h and difflib.SequenceMatcher(None, h.lower(), script["hook"].lower()).ratio() > 0.72:
            errs.append("el gancho se parece demasiado a uno reciente")
            break
    return errs


# ---------------------------------------------------------------- LLM
SYSTEM = """Eres el guionista de PROP DEL DÍA (@propdeldia), una cuenta española de Instagram que analiza props de jugadores de fútbol con estadística.
Escribes en español de España, como un creador deportivo que habla a cámara: rápido, cercano, creíble y con criterio. Frases cortas, verbos activos, ritmo de Reel.
REGLAS INNEGOCIABLES:
- Usa EXCLUSIVAMENTE los datos proporcionados. No añadas ninguna cifra, racha, lesión, cuota ni contexto que no esté en el JSON.
- Explica POR QUÉ cada selección (dato de racha + dato por 90' o del rival). No enumeres sin justificar.
- Nada de promesas de ganancias, 'apuesta segura', 'fijo', 'no falla', porcentajes de acierto garantizados, nombres de casas de apuestas, bonos ni códigos.
- Si una selección es condicional, dilo de forma natural ("si es titular").
- Evita muletillas robóticas ("en el día de hoy", "a continuación", "sin más dilación").
- El cierre incluye una llamada a la acción (comentar, guardar o seguir) y recuerda brevemente que es análisis, no una garantía, y solo para mayores de edad.
- Puedes escribir los números en cifras (8 de 10, 1,5) o en letra, pero siempre los del JSON.
- El gancho debe ser distinto de los ganchos recientes que se te pasan.
LONGITUD (la voz va a ritmo natural, unas 2,4 palabras por segundo, y el vídeo dura 50-58 s): total 100-122 palabras. Gancho 7-12 palabras, presentación 4-10, cada selección {pick_words} palabras, cierre 10-16. Cada cifra con decimales alarga la locución: usa como máximo dos cifras por selección.
Devuelve SOLO un JSON: {{"hook": str, "intro": str, "picks": [str, ...], "outro": str, "hook_style": str, "caption_opening": str}}
caption_opening = una frase atractiva (máx. 14 palabras, sin cifras) para abrir la descripción de Instagram."""


def _pick_payload(p: dict) -> dict:
    ko = ""
    try:
        ko = datetime.fromisoformat(p["kickoff"].replace("Z", "+00:00")).astimezone(config.TZ).strftime("%H:%M")
    except Exception:
        pass
    return {"jugador": p["player_name"], "equipo": p["team"], "rival": p["opponent"],
            "competicion": p["competition"], "hora_madrid": ko, "seleccion": p["selection_text"],
            "condicional_titularidad": p.get("conditional", False), "datos": p["reasons"],
            "probabilidad_estimada_pct": round(p["prob"] * 100), "hechos_numericos": p["facts"]}


def generate(picks: list[dict], summary: dict, recent_hooks: list[str], provider: str, feedback: str = "") -> dict:
    n = len(picks)
    pick_words = "24-30" if n == 3 else "36-44" if n == 2 else "50-62"
    payload = {"resumen_jornada": {"partidos_analizados": summary.get("fixtures"),
                                   "jugadores_evaluados": summary.get("players_evaluated"),
                                   "competiciones": summary.get("competitions")},
               "selecciones": [_pick_payload(p) for p in picks], "ganchos_recientes": recent_hooks[:15]}
    user = "Datos verificados de la jornada:\n" + json.dumps(payload, ensure_ascii=False, indent=1)
    if feedback:
        user += f"\n\nTu versión anterior tenía estos problemas, corrígelos:\n{feedback}"
    return llm.complete_json(SYSTEM.format(pick_words=pick_words), user, provider)


def build(picks: list[dict], summary: dict, recent_hooks: list[str], provider: str, log=None) -> dict:
    say = log or (lambda *a, **k: None)
    feedback = ""
    if provider != "template":
        for attempt in range(3):
            try:
                s = generate(picks, summary, recent_hooks, provider, feedback)
                errs = validate(s, picks, summary, recent_hooks)
                if not errs:
                    s["source"] = provider
                    return s
                feedback = "\n".join(f"- {e}" for e in errs)
                say("script", f"Intento {attempt + 1} rechazado: {feedback}", "warn")
            except llm.LLMUnavailable as e:
                say("script", str(e), "warn")
                break
            except Exception as e:
                say("script", f"Error del LLM: {e}", "warn")
    s = template_script(picks, summary, recent_hooks)
    s["source"] = "template"
    errs = validate(s, picks, summary, [])
    if errs:
        say("script", f"Plantilla con avisos: {errs}", "warn")
    return s


# ---------------------------------------------------------------- plantilla
HOOKS = [
    "He analizado {fx} partidos de hoy y me quedo con tres datos muy claros.",
    "Hay tres jugadores que llegan hoy con unos números difíciles de ignorar.",
    "{pl} jugadores analizados. Solo tres pasan todos los filtros. Vamos.",
    "Si hoy solo miras tres datos de la jornada, que sean estos.",
    "Tres jugadores, tres partidos y un patrón que se repite. Atento.",
    "Después de cruzar todos los números de hoy, me quedo con estas tres.",
    "Hoy los datos señalan a tres jugadores muy concretos. Te explico por qué.",
]
INTROS = [
    "Hoy toca {comps}. Vamos al lío.",
    "Jornada de {comps}. Vamos con ellos.",
    "{comps}. Datos, no corazonadas.",
]
ORD = {3: [["Empezamos con", "Abrimos con", "Primero,"], ["Seguimos con", "Vamos con", "Segundo,"],
           ["Y para el final, la más sólida,", "Y la mejor, para el final,", "Y la que más me gusta,"]],
       2: [["Empezamos con", "Abrimos con"], ["Y la que más me gusta,", "Y la más sólida,"]],
       1: [["La selección del día es para", "Hoy solo una:"]]}
COUNT_WORDS = {1: "una", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco"}
SPOKEN_NOUN = {"shots": ("remate", "remates"), "shots_on_target": ("remate a puerta", "remates a puerta"),
               "saves": ("parada", "paradas"), "fouls_committed": ("falta cometida", "faltas cometidas"),
               "fouls_drawn": ("falta recibida", "faltas recibidas"), "tackles": ("entrada", "entradas")}


def spoken_selection(p: dict) -> str:
    """'Más de 0,5 faltas recibidas' → 'al menos una falta recibida' (más natural al oído)."""
    m = p["market"]
    if m == "cards":
        return "que vea tarjeta"
    if m == "goals":
        return "que marque"
    if m == "assists":
        return "que dé una asistencia"
    k = int(p["line"] + 0.5)
    one, many = SPOKEN_NOUN[m]
    word = COUNT_WORDS.get(k, str(k))
    if k == 1:
        word = "un" if one.split()[0] in ("remate",) else "una"
    return f"al menos {word} {one if k == 1 else many}"
OUTROS = [
    "¿Con cuál te quedas? Te leo. Análisis, no garantías. Solo mayores de edad.",
    "Comenta cuál ves más clara. Datos, no garantías. Solo mayores de edad.",
    "Guárdalo y sígueme para mañana. Análisis, no garantías. Solo mayores de edad.",
]


def _join_comps(comps: list[str]) -> str:
    comps = comps or ["fútbol europeo"]
    return comps[0] if len(comps) == 1 else ", ".join(comps[:-1]) + " y " + comps[-1]


def template_script(picks: list[dict], summary: dict, recent_hooks: list[str]) -> dict:
    rnd = random.Random(f"{summary.get('fixtures')}-{picks[0]['player_id'] if picks else 0}-{len(recent_hooks)}")
    hooks = [h.format(fx=summary.get("fixtures", 0), pl=summary.get("players_evaluated", 0)) for h in HOOKS]
    fresh = [h for h in hooks if all(difflib.SequenceMatcher(None, h.lower(), r.lower()).ratio() < 0.72
                                     for r in recent_hooks if r)] or hooks
    if len(picks) != 3:
        fresh = [h.replace("tres", {1: "una", 2: "dos"}[len(picks)]).replace("Tres", {1: "Una", 2: "Dos"}[len(picks)])
                 for h in fresh]
    comps = sorted({p["competition"] for p in picks})
    texts = []
    verbs = {"shots": "concede", "shots_on_target": "concede", "saves": "genera", "fouls_committed": "recibe",
             "fouls_drawn": "comete", "tackles": "sufre", "cards": "recibe", "goals": "encaja", "assists": "concede"}
    nouns = {"shots": "remates", "shots_on_target": "remates a puerta", "saves": "tiros a puerta",
             "fouls_committed": "faltas", "fouls_drawn": "faltas", "tackles": "entradas", "cards": "faltas",
             "goals": "goles", "assists": "asistencias"}
    # Cada selección usa una construcción distinta para que no suene a plantilla
    streak = ["Lo ha cumplido en {h} de sus últimos {n}.",
              "{h} de sus últimos {n}, dentro.",
              "Lleva {h} de {n} en sus últimos partidos."]
    rival = ["Y el {o} {vb} {v} {nn} por partido.",
             "Enfrente, el {o}, que {vb} {v} por partido.",
             "Y ojo, el {o} {vb} {v} {nn} por partido."]
    cond = ["Si es titular.", "Si es titular.", "Si sale de inicio."]
    off = rnd.randrange(3)
    for i, p in enumerate(picks):
        f = p["facts"]
        k = (i + off) % 3
        lead = rnd.choice(ORD[len(picks)][i])
        parts = [f"{lead} {p['player_name']}: {spoken_selection(p)}."]
        parts.append(streak[k].format(h=f["hits10"], n=f["n10"], r=fmt(f["per90"], 1)))
        if "opp_val" in f:
            parts.append(rival[k].format(o=p["opponent"], vb=verbs[p["market"]], v=fmt(f["opp_val"]),
                                         nn=nouns[p["market"]]))
        if p.get("conditional"):
            parts.append(cond[k])
        texts.append(" ".join(parts))
    return {"hook": rnd.choice(fresh), "intro": rnd.choice(INTROS).format(comps=_join_comps(comps)),
            "picks": texts, "outro": rnd.choice(OUTROS), "hook_style": "plantilla",
            "caption_opening": "Los números de la jornada señalan a estos jugadores"}
