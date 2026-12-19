"""GitHub Search over the last N months: the projects that launched and took off.

GitHub cannot sort by stars gained in a period, only by total stars, so the directory
is built from repositories *created* inside the window. That is a claim we can verify
from the API (created_at plus stargazers_count) rather than estimate.

Search returns at most 1000 results per query, so the window is split into calendar
months and queried again per language, which also gives smaller ecosystems a chance.
"""

from __future__ import annotations

import datetime as dt
import time
import urllib.parse
from typing import List, Tuple

from radar.common import github_headers, http_json, log, today

SEARCH_URL = "https://api.github.com/search/repositories"
SEARCH_GAP_S = 2.2  # the search API allows 30 requests a minute


def months_back(base: str, months: int) -> str:
    """The same day-of-month `months` earlier, clamped to the end of a shorter month."""
    d = dt.date.fromisoformat(base)
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12
        y -= 1
    last = [31, 29 if y % 4 == 0 and (y % 100 != 0 or y % 400 == 0) else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return dt.date(y, m, min(d.day, last)).isoformat()


def windows(base: str, months: int) -> List[Tuple[str, str, str]]:
    """(label, start, end) per calendar month from the cutoff to today. First one may be partial."""
    start = dt.date.fromisoformat(months_back(base, months))
    end = dt.date.fromisoformat(base)
    out: List[Tuple[str, str, str]] = []
    cur = start
    while cur <= end:
        nxt = dt.date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        stop = min(nxt - dt.timedelta(days=1), end)
        out.append((f"{cur.year:04d}-{cur.month:02d}", cur.isoformat(), stop.isoformat()))
        cur = nxt
    return out


def _search(q: str, per_page: int) -> List[dict]:
    url = SEARCH_URL + "?" + urllib.parse.urlencode(
        {"q": q, "sort": "stars", "order": "desc", "per_page": per_page})
    return http_json(url, headers=github_headers()).get("items", [])


def collect(cfg: dict, base: str = "") -> List[dict]:
    """Signal dicts in the same shape the other sources produce."""
    d = cfg["directory"]
    base = base or today()
    out: List[dict] = []
    seen = set()
    queries: List[Tuple[str, str, str]] = []
    for label, start, end in windows(base, d["months"]):
        span = f"created:{start}..{end} fork:false archived:false"
        queries.append((label, "", f"{span} stars:>={d['min_stars']}"))
        for lang in d["languages"]:
            queries.append((label, lang, f'{span} language:"{lang}" stars:>={d["lang_min_stars"]}'))

    for i, (label, lang, q) in enumerate(queries):
        if i:
            time.sleep(SEARCH_GAP_S)
        try:
            items = _search(q, d["per_query"])
        except Exception as e:
            log(f"directory search {label} {lang or 'all'} failed: {e}")
            continue
        for item in items:
            rid = item["full_name"]
            if rid in seen:
                continue
            seen.add(rid)
            out.append({"id": rid, "source": "github-backfill", "launch_month": label,
                        "query": f"created {label}" + (f", {lang}" if lang else ""), "repo": item})
    log(f"directory search: {len(out)} repos across {len(queries)} queries")
    return out
