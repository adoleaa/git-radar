"""Minimal Anthropic Messages API client with forced tool output and a daily cost cap."""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Optional

from radar.common import DATA, config, http, log, read_json, today, write_json

API_URL = "https://api.anthropic.com/v1/messages"


class BudgetExceeded(Exception):
    pass


class LLMUnavailable(Exception):
    pass


def _spend_path():
    return DATA / "health" / f"spend-{today()}.json"


def spent_today() -> float:
    return (read_json(_spend_path(), {}) or {}).get("usd", 0.0)


def _record(model: str, usage: dict) -> float:
    prices = config()["agents"]["price_per_mtok"].get(model, {"input": 3.0, "output": 15.0})
    usd = usage.get("input_tokens", 0) / 1e6 * prices["input"] + usage.get("output_tokens", 0) / 1e6 * prices["output"]
    s = read_json(_spend_path(), {"usd": 0.0, "calls": 0, "input_tokens": 0, "output_tokens": 0}) or {}
    s["usd"] = round(s.get("usd", 0.0) + usd, 4)
    s["calls"] = s.get("calls", 0) + 1
    s["input_tokens"] = s.get("input_tokens", 0) + usage.get("input_tokens", 0)
    s["output_tokens"] = s.get("output_tokens", 0) + usage.get("output_tokens", 0)
    write_json(_spend_path(), s)
    return usd


# Tests swap this for a fake: fn(model, system, user, tool) -> dict
_fake: Optional[Callable[..., dict]] = None


def set_fake(fn: Optional[Callable[..., dict]]) -> None:
    global _fake
    _fake = fn


def available() -> bool:
    return _fake is not None or bool(os.environ.get("ANTHROPIC_API_KEY"))


def call_tool(model: str, system: str, user: str, tool: dict, max_tokens: int = 1200) -> dict:
    """Call Claude and force it to answer through `tool`. Returns the tool input dict."""
    if _fake is not None:
        return _fake(model, system, user, tool)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise LLMUnavailable("ANTHROPIC_API_KEY is not set")
    cap = config()["agents"]["max_daily_usd"]
    if spent_today() >= cap:
        raise BudgetExceeded(f"daily budget of ${cap} reached")
    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "tools": [tool],
        "tool_choice": {"type": "tool", "name": tool["name"]},
    }).encode()
    raw = http(API_URL, method="POST", body=body, timeout=120, headers={
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    })
    resp: Any = json.loads(raw)
    _record(model, resp.get("usage", {}))
    for block in resp.get("content", []):
        if block.get("type") == "tool_use" and block.get("name") == tool["name"]:
            return block.get("input", {})
    log(f"model returned no tool call (stop_reason={resp.get('stop_reason')})")
    return {}
