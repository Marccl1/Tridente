"""Publicación automática en Instagram (PREPARADA, DESACTIVADA por defecto).

Usa la API oficial de publicación de contenido de Instagram (cuentas profesionales):
  1) POST /{ig-user-id}/media  media_type=REELS, video_url, caption  → contenedor
  2) esperar a status_code=FINISHED
  3) POST /{ig-user-id}/media_publish creation_id=...
Requisitos: cuenta Business/Creator, app de Meta con permiso instagram_content_publish
(instagram_business_content_publish con Instagram Login), token de larga duración,
y que el vídeo esté en una URL pública temporal (se usa una URL firmada de Supabase).

Antes de activarla, revisa que tu contenido cumple las políticas de Meta sobre juego
y la normativa española vigente. Actívala en Ajustes (instagram_autopublish) y con
los secretos IG_USER_ID e IG_ACCESS_TOKEN."""
from __future__ import annotations

import time

from . import config, log
from .db import get_db, get_settings
from .http import request

GRAPH = "https://graph.instagram.com/v23.0"


def publish(run: dict) -> str:
    if not get_settings().get("instagram_autopublish"):
        raise RuntimeError("Publicación automática desactivada en Ajustes")
    if not (config.IG_USER_ID and config.IG_ACCESS_TOKEN):
        raise RuntimeError("Faltan IG_USER_ID / IG_ACCESS_TOKEN")
    video_url = get_db().signed_url(run["video_path"], expires=3600)
    cover_url = get_db().signed_url(run["cover_path"], expires=3600) if run.get("cover_path") else None
    params = {"media_type": "REELS", "video_url": video_url, "caption": run["caption"],
              "share_to_feed": "true", "access_token": config.IG_ACCESS_TOKEN}
    if cover_url:
        params["cover_url"] = cover_url
    cid = request("POST", f"{GRAPH}/{config.IG_USER_ID}/media", data=params).json()["id"]
    for _ in range(40):
        st = request("GET", f"{GRAPH}/{cid}", params={"fields": "status_code,status",
                                                      "access_token": config.IG_ACCESS_TOKEN}).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram rechazó el vídeo: {st}")
        time.sleep(15)
    media_id = request("POST", f"{GRAPH}/{config.IG_USER_ID}/media_publish",
                       data={"creation_id": cid, "access_token": config.IG_ACCESS_TOKEN}).json()["id"]
    log.event("publish", f"Publicado en Instagram: {media_id}")
    return media_id


def fetch_insights(media_id: str) -> dict:
    """Métricas del Reel para el seguimiento (requiere permiso instagram_manage_insights)."""
    metrics = "views,reach,likes,comments,shares,saved,ig_reels_avg_watch_time"
    r = request("GET", f"{GRAPH}/{media_id}/insights", params={"metric": metrics,
                                                                "access_token": config.IG_ACCESS_TOKEN}).json()
    return {m["name"]: (m.get("values") or [{}])[0].get("value") for m in r.get("data", [])}
