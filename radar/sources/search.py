"""GitHub Search API: young repos that are already gaining stars."""

from __future__ import annotations

import urllib.parse
from typing import List

from radar.common import days_ago, github_headers, http_json, log


def _search(q: str, per_page: int = 50) -> List[dict]:
    url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
        {"q": q, "sort": "stars", "order": "desc", "per_page": per_page}
    )
    return http_json(url, headers=github_headers()).get("items", [])


def collect(cfg: dict) -> List[dict]:
    c = cfg["collect"]
    since = days_ago(c["search_created_within_days"])
    queries = [("new", f"created:>{since} stars:>{c['search_min_stars']} fork:false archived:false")]
    queries += [
        (f"topic:{t}", f"topic:{t} created:>{since} stars:>{c['search_min_stars'] // 2} fork:false archived:false")
        for t in c["search_topics"]
    ]
    out: List[dict] = []
    for label, q in queries:
        try:
            for item in _search(q):
                out.append({"id": item["full_name"], "source": "github-search", "query": label, "repo": item})
        except Exception as e:
            log(f"search {label} failed: {e}")
    return out
