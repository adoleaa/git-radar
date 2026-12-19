"""Open "suggestion" issues in this repo (from the site's Suggest a repo button).

Suggestions only add a signal; they still have to pass scoring and both checks.
"""

from __future__ import annotations

import os
from typing import List

from radar.common import github_headers, http_json, log
from radar.sources import repo_from_url


def collect(cfg: dict) -> List[dict]:
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return []
    try:
        issues = http_json(f"https://api.github.com/repos/{repo}/issues?labels=suggestion&state=open&per_page=50",
                           headers=github_headers())
    except Exception as e:
        log(f"suggestions failed: {e}")
        return []
    out = []
    for i in issues:
        rid = repo_from_url(i.get("body") or "") or repo_from_url(i.get("title") or "")
        if rid and rid.lower() != repo.lower():
            out.append({"id": rid, "source": "suggestion", "link": i.get("html_url"), "title": "Suggested by a reader"})
    return out
