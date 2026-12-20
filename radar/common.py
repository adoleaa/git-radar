"""Shared helpers: config, paths, HTTP and JSON files. Standard library only."""

from __future__ import annotations

import datetime as dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONFIG_PATH = ROOT / "config" / "radar.json"
USER_AGENT = "git-radar/1.0 (+https://github.com/adoleaa/git-radar)"


def config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def today() -> str:
    return os.environ.get("RADAR_TODAY") or dt.datetime.now(dt.timezone.utc).date().isoformat()


def days_ago(n: int, base: Optional[str] = None) -> str:
    d = dt.date.fromisoformat(base or today())
    return (d - dt.timedelta(days=n)).isoformat()


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def entry_path(repo_id: str) -> Path:
    owner, name = repo_id.split("/", 1)
    return DATA / "entries" / f"{owner}__{name}.json"


class HttpError(Exception):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} for {url}")
        self.status, self.url, self.body = status, url, body


def http(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[dict] = None,
    body: Optional[bytes] = None,
    timeout: int = 30,
    retries: int = 2,
) -> bytes:
    """Small HTTP client with retries on 429/5xx."""
    h = {"User-Agent": USER_AGENT, **(headers or {})}
    last: Exception = RuntimeError("no attempt")
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, headers=h, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")[:500]
            last = HttpError(e.code, url, text)
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise last
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    raise last


def http_json(url: str, **kw: Any) -> Any:
    return json.loads(http(url, **kw).decode("utf-8"))


def github_headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def utm(url: str, source: str, medium: str, campaign: str) -> str:
    """Tag a link to our own site so Cloudflare's referrer list can say which channel sent the visit.

    Links to anywhere else are returned unchanged: we have no business tagging other people's
    URLs, and GitHub or a sponsor would only see noise. A link that already carries its own
    utm_ values keeps them."""
    site = config()["site"]["url"].rstrip("/")
    if not (url == site or url.startswith(site + "/")) or "utm_source=" in url:
        return url
    base, _, frag = url.partition("#")
    params = urllib.parse.urlencode({"utm_source": source, "utm_medium": medium, "utm_campaign": campaign})
    return f"{base}{'&' if '?' in base else '?'}{params}" + (f"#{frag}" if frag else "")


def log(msg: str) -> None:
    print(f"[radar] {msg}", flush=True)
