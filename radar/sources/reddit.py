"""Reddit public JSON listings: posts that link to a GitHub repo.

In GitHub Actions, set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET (a free "script" app)
to use the official OAuth API, which Reddit requires for automated access.
"""

from __future__ import annotations

import base64
import os
import urllib.parse
from typing import List, Optional

from radar.common import http, http_json, log
from radar.sources import repo_from_url


def parse(payload: dict, subreddit: str, min_score: int) -> List[dict]:
    out = []
    for child in payload.get("data", {}).get("children", []):
        p = child.get("data", {})
        repo = repo_from_url(p.get("url") or "") or repo_from_url(p.get("selftext") or "")
        if not repo or (p.get("score") or 0) < min_score:
            continue
        out.append({
            "id": repo,
            "source": "reddit",
            "subreddit": subreddit,
            "score": p.get("score") or 0,
            "comments": p.get("num_comments") or 0,
            "title": p.get("title") or "",
            "link": "https://www.reddit.com" + (p.get("permalink") or ""),
        })
    return out


def _token() -> Optional[str]:
    cid, secret = os.environ.get("REDDIT_CLIENT_ID"), os.environ.get("REDDIT_CLIENT_SECRET")
    if not (cid and secret):
        return None
    auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    body = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    import json
    raw = http("https://www.reddit.com/api/v1/access_token", method="POST", body=body,
               headers={"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"})
    return json.loads(raw).get("access_token")


def collect(cfg: dict) -> List[dict]:
    c = cfg["collect"]
    try:
        token = _token()
    except Exception as e:
        log(f"reddit auth failed: {e}")
        return []
    if not token:
        log("reddit skipped: REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET not set")
        return []
    out: List[dict] = []
    for sub in c["reddit_subreddits"]:
        url = f"https://oauth.reddit.com/r/{sub}/top?t=week&limit=100"
        try:
            out += parse(http_json(url, headers={"Authorization": f"Bearer {token}"}), sub, c["reddit_min_score"])
        except Exception as e:
            log(f"reddit r/{sub} failed: {e}")
    return out
