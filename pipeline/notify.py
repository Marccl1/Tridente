"""Notificaciones a Telegram (texto, vídeo listo, errores)."""
from __future__ import annotations

import html
import logging
from pathlib import Path

from . import config
from .http import request

log = logging.getLogger("tridente.notify")


def _api(method: str) -> str:
    return f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}"


def enabled() -> bool:
    return bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID) and not config.DEMO_MODE


def text(msg: str, button: tuple[str, str] | None = None) -> None:
    if not enabled():
        log.info("[telegram desactivado] %s", msg)
        return
    payload = {"chat_id": config.TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    if button and button[1]:
        payload["reply_markup"] = {"inline_keyboard": [[{"text": button[0], "url": button[1]}]]}
    try:
        request("POST", _api("sendMessage"), json=payload, retries=2)
    except Exception as e:
        log.error("Telegram falló: %s", e)


def video(path: Path, caption: str) -> None:
    """Envía el Reel al chat (límite de Telegram para bots: 50 MB)."""
    if not enabled():
        log.info("[telegram desactivado] vídeo %s", path)
        return
    if path.stat().st_size > 49 * 1024 * 1024:
        text(caption + "\n\n(El vídeo supera 50 MB: descárgalo desde el panel)")
        return
    try:
        with open(path, "rb") as f:
            request("POST", _api("sendVideo"), data={"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption[:1000],
                                                     "parse_mode": "HTML", "supports_streaming": "true",
                                                     "width": 1080, "height": 1920},
                    files={"video": (path.name, f, "video/mp4")}, timeout=300, retries=2)
    except Exception as e:
        log.error("Telegram (vídeo) falló: %s", e)
        text(caption)


def error(step: str, err: Exception | str, run_date: str = "") -> None:
    msg = f"⚠️ <b>Error en {html.escape(step)}</b> {html.escape(run_date)}\n<code>{html.escape(str(err)[:600])}</code>"
    text(msg, ("Abrir panel", config.DASHBOARD_URL))
