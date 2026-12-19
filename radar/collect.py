"""Collect signals from all sources, enrich them from the GitHub API and save a star snapshot."""

from __future__ import annotations

import urllib.parse
from collections import defaultdict
from typing import Dict, List

from radar.common import DATA, config, entry_path, github_headers, http_json, log, read_json, today, write_json
from radar.sources import hackernews, reddit, search, suggestions, trending

REPO_FIELDS = (
    "full_name", "html_url", "description", "language", "stargazers_count", "forks_count",
    "open_issues_count", "subscribers_count", "created_at", "pushed_at", "homepage", "topics",
    "fork", "archived", "disabled", "default_branch", "owner",
)
MAX_ENRICH = 400


def slim_repo(r: dict) -> dict:
    out = {k: r.get(k) for k in REPO_FIELDS if k != "owner"}
    out["license"] = (r.get("license") or {}).get("spdx_id")
    owner = r.get("owner") or {}
    out["owner_login"] = owner.get("login")
    out["owner_avatar"] = owner.get("avatar_url")
    out["owner_type"] = owner.get("type")
    return out


def fetch_repo(repo_id: str) -> dict:
    return slim_repo(http_json(f"https://api.github.com/repos/{urllib.parse.quote(repo_id)}", headers=github_headers()))


def gather(cfg: dict) -> List[dict]:
    signals: List[dict] = []
    for name, mod in (("trending", trending), ("search", search), ("hackernews", hackernews), ("reddit", reddit), ("suggestions", suggestions)):
        got = mod.collect(cfg)
        log(f"{name}: {len(got)} signals")
        signals += got
    return signals


def run() -> dict:
    cfg = config()
    day = today()
    signals = gather(cfg)

    by_repo: Dict[str, List[dict]] = defaultdict(list)
    for s in signals:
        by_repo[s["id"].strip().strip("/")].append(s)

    # Repos already on the site keep getting fresh numbers.
    published = [p.stem.replace("__", "/", 1) for p in (DATA / "entries").glob("*.json")]
    wanted = list(dict.fromkeys(list(by_repo) + published))

    repos: Dict[str, dict] = {}
    for s in signals:  # search results already include full repo data
        if s.get("repo"):
            raw = s.pop("repo")
            repos[raw["full_name"]] = slim_repo(raw)
    calls = 0
    for rid in wanted:
        if rid in repos or calls >= MAX_ENRICH:
            continue
        try:
            repos[rid] = fetch_repo(rid)
        except Exception as e:
            log(f"enrich {rid} failed: {e}")
        calls += 1

    # Renamed repos come back under a new full_name; follow it.
    canonical = {rid: r["full_name"] for rid, r in list(repos.items()) if r.get("full_name")}
    merged: Dict[str, dict] = {}
    for rid, r in repos.items():
        cid = canonical.get(rid, rid)
        merged[cid] = r
    sig_merged: Dict[str, List[dict]] = defaultdict(list)
    for rid, sigs in by_repo.items():
        sig_merged[canonical.get(rid, rid)] += [{k: v for k, v in s.items() if k != "repo"} for s in sigs]

    snapshot_path = DATA / "snapshots" / f"{day}.json"
    snapshot = read_json(snapshot_path, {}) or {}
    for rid, r in merged.items():
        if r.get("stargazers_count") is not None:
            snapshot[rid] = r["stargazers_count"]
    write_json(snapshot_path, dict(sorted(snapshot.items())))

    pool = {"date": day, "repos": merged, "signals": sig_merged}
    write_json(DATA / "candidates" / "pool.json", pool)
    log(f"collected {len(sig_merged)} signalled repos, enriched {len(merged)}, snapshot has {len(snapshot)}")
    return pool


if __name__ == "__main__":
    run()
