"""Peticiones HTTP con reintentos y backoff exponencial."""
from __future__ import annotations

import time
import logging

import requests

log = logging.getLogger("tridente.http")

RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}


class HttpError(RuntimeError):
    def __init__(self, status: int, body: str, url: str):
        super().__init__(f"HTTP {status} en {url}: {body[:300]}")
        self.status = status
        self.body = body


def request(method: str, url: str, *, retries: int = 4, backoff: float = 2.0,
            timeout: float = 60, **kw) -> requests.Response:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            r = requests.request(method, url, timeout=timeout, **kw)
            if r.status_code in RETRY_STATUS and attempt < retries:
                wait = float(r.headers.get("Retry-After", backoff ** (attempt + 1)))
                log.warning("HTTP %s en %s, reintento %s en %.0fs", r.status_code, url, attempt + 1, wait)
                time.sleep(min(wait, 60))
                continue
            if r.status_code >= 400:
                raise HttpError(r.status_code, r.text, url)
            return r
        except (requests.ConnectionError, requests.Timeout) as e:
            last = e
            if attempt < retries:
                time.sleep(backoff ** (attempt + 1))
                continue
            raise
    raise last or RuntimeError("request failed")
