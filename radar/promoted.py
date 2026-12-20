"""Live GitHub data for paid placements.

A sponsor buys the slot, not the words. Everything factual on a sponsored card (stars,
language, licence, the link itself) is read from the GitHub API on the same schedule as
every other entry, so a placement cannot carry a number the sponsor chose. The only text
they supply is one sentence, shown under a label that says who paid for it.

Two checks run before a repo is allowed into a slot: the spam and download-lure patterns
that keep malware off the rest of the site, and whether the repo still exists and is live.
The fake-star heuristics used for editorial entries are deliberately not applied here,
because those exist to judge whether something is genuinely trending, and a paid slot
makes no such claim; a real company with a popular repo and few forks should not be
refused a placement it paid for.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Dict, List, Optional

from radar.collect import fetch_repo
from radar.common import DATA, config, log, today, write_json
from radar.score import FILLER_TOPIC_RE, SPAM_RE, filters

FILE = DATA / "promoted.json"
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Fetch a little before a campaign starts, so a slot is never empty on its first morning.
LOOKAHEAD_DAYS = 7


def _shift(day: str, days: int) -> str:
    return (dt.date.fromisoformat(day) + dt.timedelta(days=days)).isoformat()


def blocked_reason(repo: dict) -> Optional[str]:
    """Why this repo may not hold a paid slot, or None when it may."""
    if repo.get("archived") or repo.get("disabled"):
        return "the repository is archived or disabled on GitHub"
    f = filters()
    text = " ".join(filter(None, [repo.get("full_name"), repo.get("description")]))
    if SPAM_RE.search(text) or any(t.lower() in text.lower() for t in f["extra_spam_terms"] if t):
        return "spam keywords in the name or description"
    filler = [t for t in repo.get("topics") or [] if FILLER_TOPIC_RE.search(t)]
    if len(filler) >= f["filler_topics_min"]:
        return f"filler topics typical of download lures: {', '.join(filler[:3])}"
    return None


def due(placements: List[dict], day: str) -> List[str]:
    """Repo ids worth fetching today: running now, or starting within the lookahead."""
    horizon = _shift(day, LOOKAHEAD_DAYS)
    out: List[str] = []
    for p in placements or []:
        rid = (p.get("repo") or "").strip().strip("/")
        if not REPO_RE.match(rid):
            continue
        starts, ends = p.get("starts") or "", p.get("ends") or ""
        if not (DATE_RE.match(starts) and DATE_RE.match(ends)) or ends < starts:
            continue
        if ends < day or starts > horizon:
            continue
        if rid not in out:
            out.append(rid)
    return out


def run() -> dict:
    cfg = config()
    day = today()
    placements = cfg.get("promoted") or []
    report: Dict[str, object] = {"date": day, "fetched": [], "blocked": [], "errors": []}

    for p in placements:
        rid = (p.get("repo") or "").strip().strip("/")
        if rid and not REPO_RE.match(rid):
            report["errors"].append(f"{p.get('sponsor') or 'a placement'}: '{rid}' is not owner/name")

    out: Dict[str, dict] = {}
    for rid in due(placements, day):
        try:
            repo = fetch_repo(rid)
        except Exception as e:  # a deleted or renamed repo must not take the whole run down
            report["errors"].append(f"{rid}: {e}")
            continue
        reason = blocked_reason(repo)
        if reason:
            out[rid] = {"id": rid, "blocked": reason, "refreshed": day}
            report["blocked"].append(f"{rid}: {reason}")
            log(f"promoted: {rid} blocked, {reason}")
            continue
        out[rid] = {
            "id": repo.get("full_name") or rid,
            "url": repo.get("html_url") or f"https://github.com/{rid}",
            "description": repo.get("description") or "",
            "language": repo.get("language"),
            "license": repo.get("license"),
            "stars": repo.get("stargazers_count") or 0,
            "owner_avatar": repo.get("owner_avatar"),
            "created_at": repo.get("created_at"),
            "refreshed": day,
            "blocked": None,
        }
        report["fetched"].append(rid)

    write_json(FILE, out)
    log(f"promoted: {len(report['fetched'])} ready, {len(report['blocked'])} blocked, {len(report['errors'])} errors")
    return report
