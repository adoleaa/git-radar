"""Provider-agnostic LLM client with forced structured output, fallbacks and a daily cost cap.

Each agent role (editor, checker) has an ordered chain of {provider, model} entries in
config/radar.json. Providers without credentials are skipped, so the same config works
on a laptop (Ollama), on GitHub Actions (free hosted tiers) and with a paid Anthropic key.

Adapters:
  anthropic  Messages API with forced tool use.
  openai     Any OpenAI-compatible /chat/completions endpoint (Gemini, Groq, OpenRouter,
             GitHub Models, Mistral, LM Studio, vLLM, a custom URL). JSON output is requested,
             then parsed and validated here, because free models vary in schema support.
  ollama     Ollama /api/chat with the JSON schema passed in `format`.

Whatever the provider, the result is validated against the tool's schema and retried once
with the validation errors before the chain moves to the next provider.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from radar.common import DATA, HttpError, config, http, log, read_json, today, write_json

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


class BudgetExceeded(Exception):
    pass


class LLMUnavailable(Exception):
    pass


class BadOutput(Exception):
    """The model answered but not usefully. May carry token usage so the spend is still counted."""

    def __init__(self, msg: str, usage: Optional[dict] = None):
        super().__init__(msg)
        self.usage = usage or {}


# ---------------------------------------------------------------- spend

def _spend_path():
    return DATA / "health" / f"spend-{today()}.json"


def spent_today() -> float:
    return (read_json(_spend_path(), {}) or {}).get("usd", 0.0)


def _record(provider: str, model: str, usage: dict, paid: bool) -> float:
    usd = 0.0
    if paid:
        prices = config()["agents"].get("price_per_mtok", {}).get(model, {"input": 3.0, "output": 15.0})
        usd = usage.get("input_tokens", 0) / 1e6 * prices["input"] + usage.get("output_tokens", 0) / 1e6 * prices["output"]
    s = read_json(_spend_path(), {}) or {}
    s["usd"] = round(s.get("usd", 0.0) + usd, 4)
    s["calls"] = s.get("calls", 0) + 1
    s["input_tokens"] = s.get("input_tokens", 0) + usage.get("input_tokens", 0)
    s["output_tokens"] = s.get("output_tokens", 0) + usage.get("output_tokens", 0)
    by = s.setdefault("by_provider", {})
    key = f"{provider}/{model}"
    by[key] = by.get(key, 0) + 1
    write_json(_spend_path(), s)
    return usd


# ---------------------------------------------------------------- test hook

# Tests swap this for a fake: fn(model, system, user, tool) -> dict
_fake: Optional[Callable[..., dict]] = None
# What answered the last call of each role: {"editor": "gemini/xyz"}
last_used: Dict[str, str] = {}


def set_fake(fn: Optional[Callable[..., dict]]) -> None:
    global _fake
    _fake = fn
    last_used.clear()
    _cooldown.clear()


# ---------------------------------------------------------------- provider config

def _providers() -> dict:
    return config()["agents"]["providers"]


def _key(p: dict) -> str:
    return os.environ.get(p.get("key_env", ""), "") if p.get("key_env") else ""


def _base_url(p: dict) -> str:
    return (os.environ.get(p.get("base_url_env", ""), "") or p.get("base_url", "")).rstrip("/")


def configured(name: str) -> bool:
    """True when this provider has what it needs to be called."""
    p = _providers().get(name)
    if not p:
        return False
    t = p["type"]
    if t == "anthropic":
        return bool(_key(p))
    if t == "ollama":
        # Never assume localhost: on GitHub Actions there is no Ollama unless the user points to one.
        return bool(os.environ.get(p.get("base_url_env", "OLLAMA_BASE_URL"), ""))
    if t == "openai":
        if not _base_url(p):
            return False
        return bool(_key(p)) or bool(p.get("no_key"))
    return False


def chain_for(role: str) -> List[dict]:
    chain = config()["agents"][role]["chain"]
    return [c for c in chain if configured(c["provider"])]


def _usable(role: str) -> List[dict]:
    """Configured entries that are not cooling down after a quota error (unless nothing else is left)."""
    chain = chain_for(role)
    now = time.time()
    live = [c for c in chain if _cooldown.get(f"{c['provider']}/{c['model']}", 0) <= now]
    return live or chain


def available(role: Optional[str] = None) -> bool:
    if _fake is not None:
        return True
    roles = [role] if role else ["editor", "checker"]
    return all(bool(chain_for(r)) for r in roles)


def missing_message() -> str:
    names = sorted({c["provider"] for r in ("editor", "checker") for c in config()["agents"][r]["chain"]})
    envs = []
    for n in names:
        p = _providers().get(n, {})
        envs.append(p.get("key_env") or p.get("base_url_env") or n)
    return "no LLM provider configured; set one of: " + ", ".join(dict.fromkeys(envs)) + "; nothing written today"


# ---------------------------------------------------------------- schema validation

_TYPES = {"string": str, "array": list, "object": dict, "boolean": bool, "integer": int, "number": (int, float)}


def validate(value: Any, schema: dict, path: str = "$") -> List[str]:
    """Small JSON-schema subset: type, enum, required, properties, items, maxItems."""
    errs: List[str] = []
    t = schema.get("type")
    if t and not isinstance(value, _TYPES[t]) or (t in ("integer", "number") and isinstance(value, bool)):
        return [f"{path}: expected {t}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: must be one of {schema['enum']}")
    if t == "object":
        for r in schema.get("required", []):
            if r not in value:
                errs.append(f"{path}.{r}: missing")
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                errs += validate(value[k], sub, f"{path}.{k}")
    if t == "array":
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{path}: at most {schema['maxItems']} items")
        for i, v in enumerate(value):
            if "items" in schema:
                errs += validate(v, schema["items"], f"{path}[{i}]")
    return errs


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def parse_json(text: str) -> Any:
    """Parse model text as JSON, tolerating code fences and surrounding prose."""
    text = _FENCE.sub("", (text or "").strip())
    try:
        return json.loads(text)
    except ValueError:
        a, b = text.find("{"), text.rfind("}")
        if a >= 0 and b > a:
            return json.loads(text[a : b + 1])
        raise


def _json_instructions(tool: dict) -> str:
    """Ask an OpenAI-compatible provider for plain JSON.

    This path declares no tools, so the answer must not be a tool call. Naming the schema
    as a tool's input invited exactly that: Groq's gpt-oss-120b would sometimes emit a tool
    call and Groq would then reject its own model's answer with
    "Tool choice is none, but model called a tool", wasting the request. The schema is
    enough on its own, and the instruction now rules the tool call out explicitly.
    """
    return (
        "\n\nReply with ONE JSON object only. No prose, no code fences, and do not make a "
        "function or tool call: there are no tools here, only this reply. The object must "
        f"match this JSON Schema:\n{json.dumps(tool['input_schema'])}"
    )


# ---------------------------------------------------------------- adapters
# Each returns (parsed_dict, usage) where usage has input_tokens / output_tokens.

def _anthropic(p: dict, model: str, system: str, user: str, tool: dict, max_tokens: int) -> Tuple[dict, dict]:
    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "tools": [tool],
        "tool_choice": {"type": "tool", "name": tool["name"]},
    }).encode()
    resp = json.loads(http(ANTHROPIC_URL, method="POST", body=body, timeout=120, headers={
        "x-api-key": _key(p), "anthropic-version": "2023-06-01", "content-type": "application/json"}))
    for block in resp.get("content", []):
        if block.get("type") == "tool_use" and block.get("name") == tool["name"]:
            return block.get("input", {}), resp.get("usage", {})
    raise BadOutput(f"no tool call (stop_reason={resp.get('stop_reason')})")


def _openai(p: dict, model: str, system: str, user: str, tool: dict, max_tokens: int) -> Tuple[dict, dict]:
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user + _json_instructions(tool)}],
        # Reasoning models spend part of this budget on hidden thinking, so allow a floor.
        "max_tokens": max(max_tokens, p.get("min_max_tokens", 0)),
        "temperature": 0.2,
    }
    if p.get("reasoning_effort"):
        payload["reasoning_effort"] = p["reasoning_effort"]
    if not p.get("no_response_format"):
        payload["response_format"] = {"type": "json_object"}
    headers = {"content-type": "application/json", **p.get("extra_headers", {})}
    if _key(p):
        headers["authorization"] = f"Bearer {_key(p)}"
    resp = json.loads(http(_base_url(p) + "/chat/completions", method="POST", body=json.dumps(payload).encode(),
                           timeout=180, headers=headers))
    try:
        choice = resp["choices"][0]
        text = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise BadOutput("response had no message content")
    u = resp.get("usage", {})
    usage = {"input_tokens": u.get("prompt_tokens", 0), "output_tokens": u.get("completion_tokens", 0)}
    if choice.get("finish_reason") == "length":
        raise BadOutput("answer was cut off (raise min_max_tokens or lower reasoning_effort)", usage)
    try:
        return parse_json(text), usage
    except ValueError as e:
        raise BadOutput(f"not valid JSON: {str(e)[:80]}", usage)


def _ollama(p: dict, model: str, system: str, user: str, tool: dict, max_tokens: int) -> Tuple[dict, dict]:
    base = os.environ.get(p.get("base_url_env", "OLLAMA_BASE_URL"), "").rstrip("/")
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user + _json_instructions(tool)}],
        "format": tool["input_schema"],
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": max_tokens, "num_ctx": p.get("num_ctx", 8192)},
    }
    resp = json.loads(http(base + "/api/chat", method="POST", body=json.dumps(payload).encode(), timeout=600,
                           headers={"content-type": "application/json"}))
    text = (resp.get("message") or {}).get("content", "")
    usage = {"input_tokens": resp.get("prompt_eval_count", 0), "output_tokens": resp.get("eval_count", 0)}
    try:
        return parse_json(text), usage
    except ValueError as e:
        raise BadOutput(f"not valid JSON: {str(e)[:80]}", usage)


ADAPTERS = {"anthropic": _anthropic, "openai": _openai, "ollama": _ollama}

_last_call: Dict[str, float] = {}
# "provider/model" -> time until which it is skipped after a quota error (HTTP 429).
# Quotas are per model, so one exhausted model never sidelines the provider's others.
_cooldown: Dict[str, float] = {}
COOLDOWN_S = 90  # a per-minute request or token limit recovers quickly
# Daily free-tier quotas commonly reset at midnight US Pacific, which is 08:00 UTC.
QUOTA_RESET_UTC_HOUR = 8


def seconds_to_quota_reset(now: Optional[float] = None) -> float:
    now = now if now is not None else time.time()
    t = time.gmtime(now)
    secs_today = t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec
    target = QUOTA_RESET_UTC_HOUR * 3600
    return (target - secs_today) % 86400 or 86400


RETRY_HINT = re.compile(r"try again in ([0-9.]+)\s*(ms|s|m)\b", re.I)


def _cooldown_for(body: str) -> float:
    """A per-day quota is spent until it resets. A per-minute limit recovers in seconds."""
    if "PerDay" in body or "per day" in body.lower():
        return seconds_to_quota_reset()
    m = RETRY_HINT.search(body or "")
    if m:  # many providers say exactly how long to wait
        n = float(m.group(1))
        return min(900.0, n * {"ms": 0.001, "s": 1.0, "m": 60.0}[m.group(2).lower()] + 2)
    return COOLDOWN_S


def _throttle(name: str, p: dict) -> None:
    rpm = p.get("rpm")
    if not rpm:
        return
    gap = 60.0 / rpm
    wait = _last_call.get(name, 0) + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _last_call[name] = time.time()


# ---------------------------------------------------------------- public API

def _try(entry: dict, system: str, user: str, tool: dict, max_tokens: int) -> dict:
    """Call one provider; validate; retry once with the validation errors."""
    name, model = entry["provider"], entry["model"]
    p = _providers()[name]
    paid = not p.get("free", False)
    if paid and spent_today() >= config()["agents"]["max_daily_usd"]:
        raise BudgetExceeded(f"daily budget of ${config()['agents']['max_daily_usd']} reached")
    adapter = ADAPTERS[p["type"]]
    msg = user
    for attempt in (0, 1):
        _throttle(name, p)
        try:
            out, usage = adapter(p, model, system, msg, tool, max_tokens)
            errs = validate(out, tool["input_schema"]) if isinstance(out, dict) else ["output is not a JSON object"]
        except BadOutput as e:
            _record(name, model, e.usage, paid)
            out, errs = None, [str(e)]
            if attempt == 1:
                raise
        else:
            _record(name, model, usage, paid)
        if not errs:
            return out
        log(f"{name}/{model}: invalid output ({'; '.join(errs[:3])})")
        msg = user + "\n\nYour previous answer was invalid: " + "; ".join(errs[:5]) + ". Answer again."
    raise BadOutput("invalid output after retry")


def call_tool(role: str, system: str, user: str, tool: dict, max_tokens: int = 1200, avoid: Optional[str] = None) -> dict:
    """Run `role` ("editor" or "checker") and return the tool-input dict.

    `avoid` is a "provider/model" string to skip when another option exists, so the checker
    is not the same model that wrote the entry.
    """
    if _fake is not None:
        chain = config()["agents"][role]["chain"]
        first = chain[0] if chain else {"provider": "fake", "model": "fake"}
        last_used[role] = f"{first['provider']}/{first['model']}"
        return _fake(first["model"], system, user, tool)
    chain = _usable(role)
    if not chain:
        raise LLMUnavailable(missing_message())
    if avoid and any(f"{c['provider']}/{c['model']}" != avoid for c in chain):
        chain = [c for c in chain if f"{c['provider']}/{c['model']}" != avoid] + [c for c in chain if f"{c['provider']}/{c['model']}" == avoid]
    errors: List[str] = []
    for entry in chain:
        label = f"{entry['provider']}/{entry['model']}"
        try:
            out = _try(entry, system, user, tool, max_tokens)
            last_used[role] = label
            return out
        except BudgetExceeded as e:
            errors.append(f"{label}: {e}")
            budget = e
        except (HttpError, BadOutput, OSError, ValueError, KeyError) as e:
            if isinstance(e, HttpError) and e.status == 429:
                body = getattr(e, "body", "") or ""
                wait = _cooldown_for(body)
                _cooldown[label] = time.time() + wait
                log(f"{label} hit a rate limit, waiting {int(wait)}s: {body[:160]}")
            errors.append(f"{label}: {str(e)[:160]}")
            log(f"{label} failed, trying next: {str(e)[:160]}")
    if errors and all("daily budget" in e for e in errors):
        raise budget  # type: ignore[name-defined]
    raise LLMUnavailable("; ".join(errors))
