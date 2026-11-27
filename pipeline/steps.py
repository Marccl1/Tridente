"""Pasos del pipeline diario. Cada paso es idempotente y guarda su resultado en la
tabla `runs`, de modo que desde el panel se puede rehacer cualquiera por separado."""
from __future__ import annotations

import html
import json
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import config, log, notify
from .content import captions, script as script_mod, timeline, tts
from .db import get_db, get_settings
from .model import stats
from .model.engine import analyze_day
from .model.markets import MARKETS
from .providers import api_football, odds as odds_mod
from .sources import DemoSource, ESPNSource, LiveSource

VIDEO_DIR = config.ROOT / "video"
DONE = {"ready", "approved", "published", "skipped"}


# ------------------------------------------------------------------ utilidades
def today_madrid() -> str:
    return datetime.now(config.TZ).date().isoformat()


def get_run(run_id: str) -> dict:
    rows = get_db().select("runs", f"select=*&id=eq.{run_id}")
    if not rows:
        raise RuntimeError(f"Run {run_id} no existe")
    return rows[0]


def latest_run(day: str) -> dict | None:
    rows = get_db().select("runs", f"select=*&run_date=eq.{day}&order=created_at.desc&limit=1")
    return rows[0] if rows else None


def create_run(day: str) -> dict:
    prev = latest_run(day)
    version = (prev or {}).get("version", 0) + 1
    return get_db().insert("runs", {"run_date": day, "status": "pending", "version": version})[0]


def save(run: dict, **values) -> dict:
    values["updated_at"] = datetime.now(timezone.utc).isoformat()
    run.update(values)
    get_db().update("runs", f"id=eq.{run['id']}", values)
    return run


def _j(v):
    return json.loads(v) if isinstance(v, str) else v


def run_dir(run: dict) -> Path:
    d = config.WORK / f"{run['run_date']}_{str(run['id'])[:8]}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def source_for(day: str):
    if config.DEMO_MODE:
        return DemoSource(day)
    st = get_settings()
    if st.get("data_source", "espn") == "espn":
        return ESPNSource(int(st.get("max_fixtures") or 0), int(st.get("history_matches") or 10))
    return LiveSource(int(st.get("max_fixtures") or 0), int(st.get("history_matches") or 20))


def presentation_order(picks: list[dict]) -> list[dict]:
    """Se presentan de menor a mayor confianza: la mejor, al final (retención)."""
    return sorted(picks, key=lambda p: p.get("rank", 9), reverse=True)


# ------------------------------------------------------------------ 1. análisis
def step_analyze(run: dict) -> dict:
    settings = get_settings()
    save(run, status="analyzing", stage_detail="Descargando partidos y estadísticas", error=None)
    src = source_for(run["run_date"])
    espn = settings.get("data_source", "espn") == "espn"
    loader = None if config.DEMO_MODE or (espn and not config.THESTATSAPI_KEY) else odds_mod.build_book
    analysis = analyze_day(src, run["run_date"], settings, odds_loader=loader, log=log.event)
    if not config.DEMO_MODE and not espn:
        api_football.flush_usage()
    picks = analysis.pop("picks")
    first_ko = min((f["kickoff"] for f in analysis["fixtures"]), default=None)
    min_picks = int(settings.get("min_picks", 2))
    if len(picks) < min_picks:
        save(run, status="skipped", analysis=analysis, picks=picks, first_kickoff=first_ko,
             stage_detail=f"Solo {len(picks)} selecciones superan los filtros (mínimo {min_picks})")
        sm = analysis.get("summary", {})
        if not sm.get("fixtures"):
            why = "no quedan partidos por jugarse de las competiciones priorizadas"
        else:
            rej = sorted((sm.get("rejected") or {}).items(), key=lambda kv: -kv[1])[:3]
            why = (f"{sm.get('fixtures')} partidos y {sm.get('players_evaluated', 0)} jugadores analizados; "
                   f"descartes: " + ", ".join(f"{k} ({v})" for k, v in rej)) if rej else "sin candidatos válidos"
        notify.text(f"😴 <b>{run['run_date']}</b>: hoy no hay selecciones con calidad suficiente "
                    f"({len(picks)} de {min_picks} mínimas). No se genera vídeo.\n<i>{html.escape(why)}</i>",
                    ("Ver análisis", config.DASHBOARD_URL))
        return run
    log.event("analyze", f"{analysis['summary']['candidates']} candidatos · seleccionadas: " +
              "; ".join(f"{p['player_name']} {p['selection_text']} ({p['prob']:.0%})" for p in picks))
    return save(run, status="analyzed", analysis=analysis, picks=presentation_order(picks), first_kickoff=first_ko,
                needs_lineup_check=any(p.get("conditional") for p in picks), stage_detail="Análisis completado")


def refresh_odds_fields(picks: list[dict], settings: dict) -> list[dict]:
    """Recalcula EV/valor si el usuario introdujo una cuota verificada en el panel."""
    edge = float(settings.get("min_edge", 0.03))
    for p in picks:
        if p.get("manual_odds"):
            p["ref_odds"] = float(p["manual_odds"])
            p["odds_source"] = "Introducida manualmente (verificada por el usuario)"
            p["odds_verified"] = True
        if p.get("ref_odds"):
            p["ev"] = round(stats.expected_value(p["prob"], p["ref_odds"]), 4)
            p["implied_prob"] = round(1 / p["ref_odds"], 4)
            p.setdefault("facts", {}).update({"odds": p["ref_odds"], "ev_pct": round(p["ev"] * 100, 1)})
        p["min_value_odds"] = round(stats.fair_odds(p["prob"]) * (1 + edge), 2)
    return picks


# ------------------------------------------------------------------ 2. guion
def recent_hooks(exclude_id: str) -> list[str]:
    rows = get_db().select("runs", "select=id,script&order=created_at.desc&limit=20")
    return [(_j(r["script"]) or {}).get("hook", "") for r in rows if r.get("script") and r["id"] != exclude_id][:15]


def step_script(run: dict, feedback: str = "") -> dict:
    settings = get_settings()
    picks = refresh_odds_fields(_j(run["picks"]) or [], settings)
    analysis = _j(run["analysis"]) or {}
    save(run, status="scripting", stage_detail="Escribiendo guion", picks=picks)
    provider = settings.get("llm_provider", "anthropic")
    if over_budget(settings):
        provider = "template"
    s = script_mod.build(picks, analysis.get("summary", {}), recent_hooks(run["id"]), provider, log=log.event)
    log.event("script", f"Guion ({s['source']}): {s['hook']}")
    return save(run, script=s, stage_detail=f"Guion listo ({s['source']})")


# ------------------------------------------------------------------ 3. voz
def _segments(s: dict) -> list[tuple[str, str]]:
    segs = [("hook", s["hook"]), ("intro", s["intro"])]
    segs += [(f"pick{i + 1}", t) for i, t in enumerate(s["picks"])]
    segs.append(("outro", s["outro"]))
    return segs


def step_voice(run: dict) -> dict:
    settings = get_settings()
    voice_cfg = dict(settings.get("voice") or {})
    s = _j(run["script"])
    save(run, status="voicing", stage_detail="Generando narración (ElevenLabs)")
    pron = {r["word"]: r["say_as"] for r in get_db().select("pronunciations", "select=*")}
    out = run_dir(run) / "voice.mp3"
    v = tts.synthesize(_segments(s), out, voice_cfg, pron)
    # Control de duración: el vídeo debe durar 50-60 s (voz + 1,6 s de cierre)
    if v["duration"] > 58.2 and not v["estimated"]:
        new_speed = min(1.15, float(voice_cfg.get("speed", 1.03)) * v["duration"] / 57.0)  # más rápido suena forzado
        log.event("voice", f"Voz de {v['duration']:.1f}s: regenerando a velocidad {new_speed:.2f}", "warn")
        v = tts.synthesize(_segments(s), out, voice_cfg, pron, speed_override=new_speed)
    if v["duration"] > 58.4:
        raise RuntimeError(f"La narración dura {v['duration']:.1f}s; acorta el guion (máx. ~150 palabras)")
    path = f"{run['run_date']}/{run['id']}/voice.mp3"
    get_db().upload(path, out, "audio/mpeg")
    return save(run, audio_path=path, alignment=v, duration_s=v["duration"],
                stage_detail=f"Narración lista ({v['duration']:.1f}s{' · estimada' if v['estimated'] else ''})")


# ------------------------------------------------------------------ 4. render
def _asset(kind: str, seed: int) -> str | None:
    files = sorted((config.ROOT / "assets" / kind).glob("*.mp3"))
    if not files:
        return None
    f = files[seed % len(files)]
    dest = VIDEO_DIR / "public" / "_assets" / kind / f.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(f, dest)
    return f"_assets/{kind}/{f.name}"


def _sfx() -> dict:
    out = {}
    for name in ("whoosh", "tick", "impact"):
        f = config.ROOT / "assets" / "sfx" / f"{name}.mp3"
        if f.exists():
            dest = VIDEO_DIR / "public" / "_assets" / "sfx" / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, dest)
            out[name] = f"_assets/sfx/{f.name}"
    return out


def verify_video(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    problems = []
    if (v["width"], v["height"]) != (1080, 1920):
        problems.append(f"resolución {v['width']}x{v['height']}")
    if v["codec_name"] != "h264":
        problems.append(f"códec {v['codec_name']}")
    if not a or a["codec_name"] != "aac":
        problems.append("sin audio AAC")
    if not 49.9 <= dur <= 60.1:
        problems.append(f"duración {dur:.1f}s")
    return {"duration": dur, "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"],
            "video": v["codec_name"], "audio": a["codec_name"] if a else None, "problems": problems,
            "size_mb": round(path.stat().st_size / 1e6, 1)}


def step_render(run: dict) -> dict:
    settings = get_settings()
    save(run, status="rendering", stage_detail="Renderizando vídeo (Remotion)")
    d = run_dir(run)
    voice_mp3 = d / "voice.mp3"
    if not voice_mp3.exists():
        get_db().download(run["audio_path"], voice_mp3)
    pub = VIDEO_DIR / "public" / "_run"
    pub.mkdir(parents=True, exist_ok=True)
    shutil.copy(voice_mp3, pub / "voice.mp3")
    analysis = _j(run["analysis"]) or {}
    props = timeline.build_props(run["run_date"], _j(run["picks"]), _j(run["script"]), _j(run["alignment"]),
                                 analysis.get("summary", {}), settings.get("brand") or {},
                                 "_run/voice.mp3", None, _sfx(), config.DEMO_MODE, run.get("version", 1))
    props["music"] = _asset("music", props["seed"])
    props_file = d / "props.json"
    props_file.write_text(json.dumps(props, ensure_ascii=False))
    out, cover = d / "reel.mp4", d / "cover.png"
    cmd = ["node", "render.mjs", "--props", str(props_file), "--out", str(out), "--cover", str(cover)]
    for attempt in (1, 2):
        r = subprocess.run(cmd, cwd=VIDEO_DIR, capture_output=True, text=True)
        if r.returncode == 0:
            break
        log.event("render", f"Intento {attempt} falló: {r.stderr[-1500:]}", "warn")
        if attempt == 2:
            raise RuntimeError("Render fallido: " + r.stderr[-600:])
    check = verify_video(out)
    if check["problems"]:
        raise RuntimeError(f"El vídeo no cumple el formato de Reels: {check['problems']}")
    base = f"{run['run_date']}/{run['id']}"
    get_db().upload(f"{base}/reel.mp4", out, "video/mp4")
    get_db().upload(f"{base}/cover.png", cover, "image/png")
    log.event("render", f"Vídeo OK: {check}")
    return save(run, video_path=f"{base}/reel.mp4", cover_path=f"{base}/cover.png",
                duration_s=check["duration"], stage_detail=f"Vídeo listo ({check['duration']:.1f}s, {check['size_mb']} MB)")


# ------------------------------------------------------------------ 5. descripción
def step_caption(run: dict, send: bool = True) -> dict:
    picks = _j(run["picks"])
    s = _j(run["script"])
    summary = (_j(run["analysis"]) or {}).get("summary", {})
    seed = run.get("version", 1) + datetime.fromisoformat(str(run["run_date"])).toordinal()
    voice_cfg = get_settings().get("voice") or {}
    caption, tags = captions.build_caption(picks, s, summary, seed, voice_cfg.get("attribution", True))
    save(run, caption=caption, hashtags=tags, status="ready", stage_detail="Listo para publicar")
    _store_picks(run, picks)
    if send:
        _notify_ready(run, picks)
    return run


def _store_picks(run: dict, picks: list[dict]) -> None:
    db = get_db()
    try:
        for old in db.select("picks", f"select=id,published&run_id=eq.{run['id']}"):
            if not old.get("published"):
                db.delete("picks", f"id=eq.{old['id']}")
    except Exception as e:
        log.event("caption", f"No se pudieron limpiar picks previos: {e}", "warn")
    rows = [{"run_id": run["id"], "run_date": run["run_date"], "rank": p.get("rank"), "fixture_id": p["fixture_id"],
             "competition": p["competition"], "match_label": p["match_label"], "kickoff": p["kickoff"],
             "player_id": p["player_id"], "player_name": p["player_name"], "team": p["team"],
             "opponent": p["opponent"], "market": p["market"], "line": p["line"], "side": p.get("side", "over"),
             "ref_odds": p.get("ref_odds"), "odds_source": p.get("odds_source"),
             "odds_verified": bool(p.get("odds_verified")), "prob_est": p["prob"], "fair_odds": p["fair_odds"],
             "ev": p.get("ev"), "conditional": bool(p.get("conditional")),
             "lineup_status": p.get("lineup_status", "unknown")} for p in picks]
    db.insert("picks", rows)


def _notify_ready(run: dict, picks: list[dict]) -> None:
    lines = [f"✅ <b>Reel listo · {run['run_date']}</b>"]
    for i, p in enumerate(picks, 1):
        cond = " ⏳<i>si es titular</i>" if p.get("conditional") else ""
        lines.append(f"{i}. {html.escape(p['player_name'])} — {html.escape(p['selection_text'])} ({p['prob']:.0%}){cond}")
    if any(p.get("conditional") for p in picks):
        lines.append("\nVolveré a comprobar las alineaciones antes del partido.")
    msg = "\n".join(lines)
    tail = "\n\nDescripción y hashtags en el panel 👇" if config.DASHBOARD_URL else "\n\nAhora te mando el vídeo y la descripción lista para copiar 👇"
    notify.text(msg + tail, ("Abrir panel", config.DASHBOARD_URL))
    try:
        local = run_dir(run) / "reel.mp4"
        if not local.exists() and run.get("video_path"):
            get_db().download(run["video_path"], local)
        if local.exists():
            notify.video(local, msg)
        if run.get("caption"):
            notify.text(html.escape(run["caption"][:3900]))
    except Exception as e:
        log.event("notify", f"No se pudo enviar el vídeo: {e}", "warn")


# ------------------------------------------------------------------ verificación de alineaciones
def step_verify_lineups(run: dict, final: bool = False) -> dict:
    picks = _j(run["picks"]) or []
    src = source_for(run["run_date"])
    if isinstance(src, ESPNSource):
        from . import competitions as comps
        src.day_fixtures(str(run["run_date"]), set(comps.COMPETITIONS))
    changed, problems, pending = False, [], []
    for p in picks:
        if not p.get("conditional"):
            continue
        lu = src.lineups(p["fixture_id"])
        team = lu.get(p["team_id"]) if lu else None
        if not team or not team.get("start"):
            pending.append(p["player_name"])
            continue
        status = "starting" if p["player_id"] in team["start"] else "bench"
        if status != p.get("lineup_status"):
            p["lineup_status"], changed = status, True
            p["conditional"] = status != "starting"
        if status == "bench":
            problems.append(p["player_name"])
    if changed:
        save(run, picks=picks)
        for p in picks:
            try:
                get_db().update("picks", f"run_id=eq.{run['id']}&player_id=eq.{p['player_id']}",
                                {"lineup_status": p.get("lineup_status"), "conditional": p.get("conditional")})
            except Exception:
                pass
    if problems:
        notify.text(f"⚠️ <b>Alineaciones {run['run_date']}</b>: {', '.join(map(html.escape, problems))} "
                    f"NO es titular. Sustituye la selección y regenera el vídeo antes de publicar.",
                    ("Abrir panel", config.DASHBOARD_URL))
    elif not pending:
        notify.text(f"✅ <b>Alineaciones confirmadas</b> ({run['run_date']}): todas tus selecciones son titulares.")
    elif final:
        notify.text(f"⏳ Alineaciones aún no publicadas para: {', '.join(map(html.escape, pending))}. Revisa antes de publicar.")
    if not pending or final:
        save(run, lineup_checked_at=datetime.now(timezone.utc).isoformat(), needs_lineup_check=bool(pending and not final))
    return run


# ------------------------------------------------------------------ liquidación de resultados
def step_settle(days_back: int = 5) -> int:
    db = get_db()
    since = (date.today() - timedelta(days=days_back)).isoformat()
    rows = db.select("picks", f"select=*&result=eq.pending&run_date=gte.{since}") if not config.DEMO_MODE else []
    settled = 0
    for p in rows:
        try:
            ko = datetime.fromisoformat(str(p["kickoff"]).replace("Z", "+00:00"))
            if datetime.now(timezone.utc) - ko < timedelta(hours=3):
                continue
            fx = api_football.fixture_result(int(p["fixture_id"]))
            if not fx:
                continue
            row = next((x for x in fx["players"] if x["id"] == p["player_id"]), None)
            if not row or not row.get("min"):
                result, value = "void", None  # no jugó: anulada
            else:
                value = row.get(p["market"], 0)
                hit = value > float(p["line"]) if p.get("side", "over") == "over" else value < float(p["line"])
                result = "win" if hit else "loss"
            db.update("picks", f"id=eq.{p['id']}", {"result": result, "result_value": value,
                                                     "settled_at": datetime.now(timezone.utc).isoformat()})
            settled += 1
        except Exception as e:
            log.event("settle", f"No se pudo liquidar {p.get('player_name')}: {e}", "warn")
    api_football.flush_usage()
    if settled:
        log.event("settle", f"{settled} selecciones liquidadas")
    return settled


# ------------------------------------------------------------------ mantenimiento
def step_cleanup() -> None:
    settings = get_settings()
    keep = int(settings.get("keep_videos", 25))
    rows = get_db().select("runs", "select=id,run_date,video_path,audio_path,cover_path&order=created_at.desc&limit=400")
    with_files = [r for r in rows if r.get("video_path")]
    for r in with_files[keep:]:
        paths = [x for x in (r.get("video_path"), r.get("audio_path")) if x]
        get_db().remove(paths)
        get_db().update("runs", f"id=eq.{r['id']}", {"video_path": None, "audio_path": None})
    # caché caducada
    try:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        get_db().delete("cache", f"ttl_hours=not.is.null&fetched_at=lt.{cutoff}")
    except Exception:
        pass


def month_cost() -> float:
    first = date.today().replace(day=1).isoformat()
    rows = get_db().select("api_usage", f"select=cost_usd&day=gte.{first}")
    return sum(float(r.get("cost_usd") or 0) for r in rows)


def over_budget(settings: dict) -> bool:
    try:
        spent = month_cost()
    except Exception:
        return False
    budget = float(settings.get("monthly_budget_usd", 40))
    if spent > budget:
        log.event("costs", f"Gasto variable del mes {spent:.2f}$ supera el presupuesto {budget}$: guion por plantilla", "warn")
        return True
    return False


# ------------------------------------------------------------------ orquestación
STEPS = {"analyze": step_analyze, "script": step_script, "voice": step_voice, "render": step_render,
         "caption": step_caption}
CHAIN = ["analyze", "script", "voice", "render", "caption"]


def run_chain(run: dict, start: str = "analyze") -> dict:
    """Ejecuta desde `start` hasta el final (p. ej. 'voice' = regenerar voz + vídeo)."""
    for name in CHAIN[CHAIN.index(start):]:
        log.set_run(run["id"])
        log.event(name, "inicio")
        run = STEPS[name](run)
        if run.get("status") == "skipped":
            break
    return run
