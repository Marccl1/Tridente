"""Configuración central. Todas las claves se leen de variables de entorno
(GitHub Secrets en producción, fichero .env en local). Nunca se escriben en código."""
from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.getenv("TRIDENTE_WORKDIR", ROOT / ".work"))
WORK.mkdir(parents=True, exist_ok=True)

TZ = ZoneInfo("Europe/Madrid")


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    val = os.getenv(name, default)
    if required and not val:
        raise RuntimeError(f"Falta la variable de entorno {name}. Añádela en GitHub → Settings → Secrets.")
    return val


SUPABASE_URL = env("SUPABASE_URL")
SUPABASE_SERVICE_KEY = env("SUPABASE_SERVICE_ROLE_KEY")
API_FOOTBALL_KEY = env("API_FOOTBALL_KEY")
API_FOOTBALL_HOST = env("API_FOOTBALL_HOST", "v3.football.api-sports.io")
ELEVENLABS_API_KEY = env("ELEVENLABS_API_KEY")
ELEVENLABS_VOICE_ID = env("ELEVENLABS_VOICE_ID")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-sonnet-5-5")
OPENAI_API_KEY = env("OPENAI_API_KEY")
OPENAI_MODEL = env("OPENAI_MODEL", "gpt-5-mini")
THESTATSAPI_KEY = env("THESTATSAPI_KEY")  # opcional: cuotas de props (Bet365) – alternativa profesional
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = env("TELEGRAM_CHAT_ID")
DASHBOARD_URL = env("DASHBOARD_URL", "")
IG_USER_ID = env("IG_USER_ID")
IG_ACCESS_TOKEN = env("IG_ACCESS_TOKEN")

DEMO_MODE = env("TRIDENTE_DEMO", "0") == "1"  # sin servicios externos: usa datos ficticios locales

# Precios orientativos para el control de costes (USD). Ajustables.
PRICES = {
    "elevenlabs_char": 22 / 121_000,      # plan Creator: 22 $ / 121k créditos
    "anthropic_in_mtok": 3.0,
    "anthropic_out_mtok": 15.0,
    "openai_in_mtok": 0.25,
    "openai_out_mtok": 2.0,
    "api_football_req": 19 / (7500 * 30),  # plan Pro
}
