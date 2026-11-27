"""Cliente mínimo de Supabase (PostgREST + Storage) sin dependencias pesadas.

En modo demo (TRIDENTE_DEMO=1) guarda todo en ficheros JSON locales, para poder
probar el pipeline completo sin credenciales."""
from __future__ import annotations

import json
import mimetypes
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from . import config
from .http import request


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupabaseDB:
    def __init__(self, url: str, key: str):
        self.url = url.rstrip("/")
        self.h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    # --- tablas ---
    def select(self, table: str, query: str = "select=*") -> list[dict]:
        return request("GET", f"{self.url}/rest/v1/{table}?{query}", headers=self.h).json()

    def insert(self, table: str, rows: dict | list[dict], upsert: bool = False, on_conflict: str | None = None) -> list[dict]:
        h = dict(self.h, Prefer="return=representation" + (",resolution=merge-duplicates" if upsert else ""))
        q = f"?on_conflict={on_conflict}" if on_conflict else ""
        return request("POST", f"{self.url}/rest/v1/{table}{q}", headers=h, data=json.dumps(rows, default=str)).json()

    def update(self, table: str, match: str, values: dict) -> list[dict]:
        h = dict(self.h, Prefer="return=representation")
        return request("PATCH", f"{self.url}/rest/v1/{table}?{match}", headers=h, data=json.dumps(values, default=str)).json()

    def delete(self, table: str, match: str) -> None:
        request("DELETE", f"{self.url}/rest/v1/{table}?{match}", headers=self.h)

    # --- storage ---
    def upload(self, path: str, file: Path, content_type: str | None = None) -> str:
        ct = content_type or mimetypes.guess_type(str(file))[0] or "application/octet-stream"
        h = {"apikey": self.h["apikey"], "Authorization": self.h["Authorization"], "Content-Type": ct, "x-upsert": "true"}
        with open(file, "rb") as f:
            request("POST", f"{self.url}/storage/v1/object/reels/{path}", headers=h, data=f, timeout=300)
        return path

    def download(self, path: str, dest: Path) -> Path:
        r = request("GET", f"{self.url}/storage/v1/object/reels/{path}", headers=self.h, timeout=300)
        dest.write_bytes(r.content)
        return dest

    def signed_url(self, path: str, expires: int = 3600 * 24) -> str:
        r = request("POST", f"{self.url}/storage/v1/object/sign/reels/{path}", headers=self.h,
                    data=json.dumps({"expiresIn": expires})).json()
        return f"{self.url}/storage/v1{r['signedURL']}"

    def remove(self, paths: list[str]) -> None:
        if paths:
            request("DELETE", f"{self.url}/storage/v1/object/reels", headers=self.h, data=json.dumps({"prefixes": paths}))


class LocalDB:
    """Sustituto local para modo demo/tests."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        (root / "storage").mkdir(exist_ok=True)

    def _f(self, t: str) -> Path:
        return self.root / f"{t}.json"

    def _all(self, t: str) -> list[dict]:
        f = self._f(t)
        return json.loads(f.read_text()) if f.exists() else []

    def _save(self, t: str, rows: list[dict]) -> None:
        self._f(t).write_text(json.dumps(rows, default=str, ensure_ascii=False, indent=1))

    @staticmethod
    def _match(row: dict, match: str) -> bool:
        for cond in filter(None, match.split("&")):
            k, v = cond.split("=", 1)
            op, val = v.split(".", 1)
            val = unquote(val)
            if op == "eq" and str(row.get(k)) != val:
                return False
        return True

    def select(self, table: str, query: str = "select=*") -> list[dict]:
        conds = "&".join(p for p in query.split("&") if ".eq." in p or p.split("=", 1)[-1].startswith("eq."))
        rows = [r for r in self._all(table) if self._match(r, conds)]
        if "order=" in query:
            key = query.split("order=")[1].split("&")[0]
            col, _, direction = key.partition(".")
            rows.sort(key=lambda r: str(r.get(col)), reverse=direction == "desc")
        if "limit=" in query:
            rows = rows[: int(query.split("limit=")[1].split("&")[0])]
        return rows

    def insert(self, table, rows, upsert=False, on_conflict=None):
        rows = rows if isinstance(rows, list) else [rows]
        data = self._all(table)
        out = []
        pk = on_conflict or ("key" if table == "cache" else "id")
        for r in rows:
            r = dict(r)
            if pk == "id":
                r.setdefault("id", str(uuid.uuid4()) if table != "settings" else 1)
            r.setdefault("created_at", _now())
            existing = next((d for d in data if d.get(pk) == r.get(pk)), None)
            if existing and upsert:
                existing.update(r)
                out.append(existing)
            else:
                data.append(r)
                out.append(r)
        self._save(table, data)
        return out

    def update(self, table, match, values):
        data = self._all(table)
        out = []
        for r in data:
            if self._match(r, match):
                r.update(values)
                out.append(r)
        self._save(table, data)
        return out

    def delete(self, table, match):
        self._save(table, [r for r in self._all(table) if not self._match(r, match)])

    def upload(self, path, file, content_type=None):
        dest = self.root / "storage" / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(Path(file).read_bytes())
        return path

    def download(self, path, dest):
        dest.write_bytes((self.root / "storage" / path).read_bytes())
        return dest

    def signed_url(self, path, expires=0):
        return (self.root / "storage" / path).as_uri()

    def remove(self, paths):
        for p in paths:
            (self.root / "storage" / p).unlink(missing_ok=True)


_db = None


def get_db():
    global _db
    if _db is None:
        if config.DEMO_MODE or not (config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY):
            _db = LocalDB(config.WORK / "localdb")
        else:
            _db = SupabaseDB(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
    return _db


DEFAULT_SETTINGS: dict[str, Any] = {
    "id": 1, "paused": False, "generation_hour": 10, "adaptive_schedule": True, "lead_hours": 3,
    "min_picks": 2, "max_picks": 3, "min_probability": 0.58, "min_edge": 0.03, "min_sample": 8,
    "target_prob_low": 0.60, "target_prob_high": 0.82,
    "enabled_markets": ["shots", "shots_on_target", "saves", "fouls_committed", "fouls_drawn", "tackles", "cards", "goals", "assists"],
    "extra_league_ids": [],
    "voice": {"model_id": "eleven_multilingual_v2", "stability": 0.45, "similarity_boost": 0.80,
              "style": 0.15, "speed": 1.03, "use_speaker_boost": True, "attribution": True},
    "llm_provider": "anthropic", "monthly_budget_usd": 40, "keep_videos": 25,
    "instagram_autopublish": False, "brand": {"name": "TRIDENTE", "handle": "@tridente.datos"},
    "max_fixtures": 0, "history_matches": 20,   # 0 = sin límite; en plan gratuito: 5 partidos, 10 de historial
}


def get_settings() -> dict:
    rows = get_db().select("settings", "select=*&id=eq.1")
    s = dict(DEFAULT_SETTINGS)
    f = config.ROOT / "settings.json"
    if f.exists():  # ajustes editables desde GitHub (también desde el móvil)
        s.update({k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if not k.startswith("_")})
    if rows:
        s.update({k: v for k, v in rows[0].items() if v is not None})
    return s
