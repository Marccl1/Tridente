"""Proveedor de LLM intercambiable (Anthropic u OpenAI) devolviendo JSON."""
from __future__ import annotations

import json
import re

from .. import config, log
from ..http import request


class LLMUnavailable(RuntimeError):
    pass


def _extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("La respuesta del LLM no contiene JSON")
    return json.loads(m.group(0))


def complete_json(system: str, user: str, provider: str = "anthropic", max_tokens: int = 1500) -> dict:
    if provider == "anthropic" and config.ANTHROPIC_API_KEY:
        r = request("POST", "https://api.anthropic.com/v1/messages", retries=3, timeout=120, headers={
            "x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": config.ANTHROPIC_MODEL, "max_tokens": max_tokens, "system": system,
                  "messages": [{"role": "user", "content": user}]}).json()
        u = r.get("usage", {})
        cost = u.get("input_tokens", 0) / 1e6 * config.PRICES["anthropic_in_mtok"] + \
            u.get("output_tokens", 0) / 1e6 * config.PRICES["anthropic_out_mtok"]
        log.usage("anthropic", u.get("input_tokens", 0) + u.get("output_tokens", 0), "tokens", cost)
        return _extract_json("".join(b.get("text", "") for b in r.get("content", [])))
    if provider == "openai" and config.OPENAI_API_KEY:
        r = request("POST", "https://api.openai.com/v1/chat/completions", retries=3, timeout=120, headers={
            "Authorization": f"Bearer {config.OPENAI_API_KEY}"},
            json={"model": config.OPENAI_MODEL, "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).json()
        u = r.get("usage", {})
        cost = u.get("prompt_tokens", 0) / 1e6 * config.PRICES["openai_in_mtok"] + \
            u.get("completion_tokens", 0) / 1e6 * config.PRICES["openai_out_mtok"]
        log.usage("openai", u.get("total_tokens", 0), "tokens", cost)
        return _extract_json(r["choices"][0]["message"]["content"])
    raise LLMUnavailable(f"Proveedor LLM '{provider}' sin clave configurada")
