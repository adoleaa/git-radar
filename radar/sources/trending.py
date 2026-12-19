"""GitHub Trending page (no official API), parsed from HTML."""

from __future__ import annotations

import re
from html import unescape
from typing import List

from radar.common import http, log

ARTICLE_RE = re.compile(r'<article class="Box-row">(.*?)</article>', re.S)
NAME_RE = re.compile(r'<h2[^>]*>\s*<a[^>]*href="/([^"/]+/[^"/]+)"', re.S)
GAINED_RE = re.compile(r"([\d,]+)\s+stars?\s+(today|this week|this month)")


def parse(html: str, period: str, language: str) -> List[dict]:
    out = []
    for rank, block in enumerate(ARTICLE_RE.findall(html), start=1):
        m = NAME_RE.search(block)
        if not m:
            continue
        gained = GAINED_RE.search(block)
        out.append({
            "id": unescape(m.group(1)).strip(),
            "source": "github-trending",
            "period": period,
            "language_filter": language or "all",
            "rank": rank,
            "stars_gained": int(gained.group(1).replace(",", "")) if gained else 0,
        })
    return out


def collect(cfg: dict) -> List[dict]:
    out: List[dict] = []
    for period in cfg["collect"]["trending_periods"]:
        for lang in cfg["collect"]["trending_languages"]:
            path = f"/{lang}" if lang else ""
            url = f"https://github.com/trending{path}?since={period}"
            try:
                out += parse(http(url, headers={"Accept": "text/html"}).decode("utf-8", "replace"), period, lang)
            except Exception as e:  # one failed page must not stop the run
                log(f"trending {period}/{lang or 'all'} failed: {e}")
    return out
