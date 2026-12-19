"""Hacker News via the official Algolia API: stories that link to a GitHub repo."""

from __future__ import annotations

import time
import urllib.parse
from typing import List

from radar.common import http_json, log
from radar.sources import repo_from_url


def parse(payload: dict, min_points: int) -> List[dict]:
    out = []
    for hit in payload.get("hits", []):
        repo = repo_from_url(hit.get("url") or "")
        if not repo or (hit.get("points") or 0) < min_points:
            continue
        out.append({
            "id": repo,
            "source": "hackernews",
            "points": hit.get("points") or 0,
            "comments": hit.get("num_comments") or 0,
            "title": hit.get("title") or "",
            "link": f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
        })
    return out


def collect(cfg: dict) -> List[dict]:
    since = int(time.time()) - 3 * 86400
    out: List[dict] = []
    for tags in ("story", "show_hn"):
        url = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode({
            "tags": tags,
            "query": "github.com",
            "restrictSearchableAttributes": "url",
            "numericFilters": f"created_at_i>{since}",
            "hitsPerPage": 200,
        })
        try:
            out += parse(http_json(url), cfg["collect"]["hackernews_min_points"])
        except Exception as e:
            log(f"hackernews {tags} failed: {e}")
    return out
