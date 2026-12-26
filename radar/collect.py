"""Collect signals from all sources, enrich them from the GitHub API and save a star snapshot."""

from __future__ import annotations

import json
import urllib.parse
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from radar.common import DATA, config, entry_path, github_headers, http_json, log, read_json, today, write_json
from radar.sources import hackernews, reddit, search, suggestions, trending

REPO_FIELDS = (
    "full_name", "html_url", "description", "language", "stargazers_count", "forks_count",
    "open_issues_count", "subscribers_count", "created_at", "pushed_at", "homepage", "topics",
    "fork", "archived", "disabled", "default_branch", "owner",
)
GRAPHQL_URL = "https://api.github.com/graphql"
GRAPHQL_BATCH = 50  # repos per request; small enough that open issue counts on big repos do not time out
MAX_REST_FALLBACK = 400  # GitHub Actions gets 1,000 REST requests an hour, shared with the other jobs

REPO_QUERY = """
fragment R on Repository {
  nameWithOwner url description stargazerCount forkCount createdAt pushedAt homepageUrl
  isFork isArchived isDisabled
  primaryLanguage { name }
  licenseInfo { spdxId }
  defaultBranchRef { name }
  watchers { totalCount }
  issues(states: OPEN) { totalCount }
  pullRequests(states: OPEN) { totalCount }
  repositoryTopics(first: 20) { nodes { topic { name } } }
  owner { __typename login avatarUrl }
}
"""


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


def slim_graphql(n: dict) -> dict:
    """The same shape as slim_repo, from a GraphQL node."""
    owner = n.get("owner") or {}
    return {
        "full_name": n["nameWithOwner"],
        "html_url": n.get("url"),
        "description": n.get("description"),
        "language": (n.get("primaryLanguage") or {}).get("name"),
        "stargazers_count": n.get("stargazerCount"),
        "forks_count": n.get("forkCount"),
        # REST counts open pull requests as open issues; keep the number comparable.
        "open_issues_count": n["issues"]["totalCount"] + n["pullRequests"]["totalCount"],
        "subscribers_count": n["watchers"]["totalCount"],
        "created_at": n.get("createdAt"),
        "pushed_at": n.get("pushedAt"),
        "homepage": n.get("homepageUrl"),
        "topics": [t["topic"]["name"] for t in n["repositoryTopics"]["nodes"]],
        "fork": n.get("isFork"),
        "archived": n.get("isArchived"),
        "disabled": n.get("isDisabled"),
        "default_branch": (n.get("defaultBranchRef") or {}).get("name"),
        "license": (n.get("licenseInfo") or {}).get("spdxId"),
        "owner_login": owner.get("login"),
        "owner_avatar": owner.get("avatarUrl"),
        "owner_type": owner.get("__typename"),
    }


def fetch_batch(ids: List[str]) -> Dict[str, Optional[dict]]:
    """Up to GRAPHQL_BATCH repos in one request. None means GitHub says the repo is gone.

    An id missing from the answer failed for another reason and is worth asking for again.
    """
    parts = []
    for i, rid in enumerate(ids):
        owner, name = rid.split("/", 1)
        parts.append(f"r{i}: repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) {{ ...R }}")
    query = REPO_QUERY + "query {\n" + "\n".join(parts) + "\n}"
    resp = http_json(GRAPHQL_URL, method="POST", body=json.dumps({"query": query}).encode(),
                     headers={**github_headers(), "Content-Type": "application/json"})
    data = resp.get("data") or {}
    gone = {e["path"][0] for e in resp.get("errors") or [] if e.get("type") == "NOT_FOUND" and e.get("path")}
    out: Dict[str, Optional[dict]] = {}
    for i, rid in enumerate(ids):
        node = data.get(f"r{i}")
        if node:
            out[rid] = slim_graphql(node)
        elif f"r{i}" in gone:
            out[rid] = None
    return out


def fetch_repos(ids: List[str]) -> Tuple[Dict[str, dict], List[str]]:
    """Current data for every repo, in batches, and the ids GitHub says no longer exist.

    Whatever a batch misses is asked for one by one."""
    ids = [rid for rid in ids if rid.count("/") == 1]
    out: Dict[str, dict] = {}
    gone: List[str] = []
    missed: List[str] = []
    for i in range(0, len(ids), GRAPHQL_BATCH):
        chunk = ids[i : i + GRAPHQL_BATCH]
        try:
            got = fetch_batch(chunk)
        except Exception as e:
            log(f"batch of {len(chunk)} repos failed, asking one by one: {e}")
            got = {}
        out.update({rid: r for rid, r in got.items() if r})
        gone += [rid for rid, r in got.items() if r is None]
        missed += [rid for rid in chunk if rid not in got]
    if gone:
        log(f"no longer on GitHub: {', '.join(gone)}")
    for rid in missed[:MAX_REST_FALLBACK]:
        try:
            out[rid] = fetch_repo(rid)
        except Exception as e:
            log(f"enrich {rid} failed: {e}")
    if len(missed) > MAX_REST_FALLBACK:
        log(f"not refreshed this run: {len(missed) - MAX_REST_FALLBACK} repos over the one-by-one limit")
    return out, gone


def published_oldest_first() -> List[str]:
    """Published repos, the longest without fresh numbers first, so a run cut short is made up by the next."""
    seen = [(str((read_json(p, {}) or {}).get("last_updated") or ""), p.stem.replace("__", "/", 1))
            for p in (DATA / "entries").glob("*.json")]
    return [rid for _, rid in sorted(seen)]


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
    published = published_oldest_first()
    wanted = list(dict.fromkeys(list(by_repo) + published))

    repos: Dict[str, dict] = {}
    for s in signals:  # search results already include full repo data
        if s.get("repo"):
            raw = s.pop("repo")
            repos[raw["full_name"]] = slim_repo(raw)
    fetched, gone = fetch_repos([rid for rid in wanted if rid not in repos])
    repos.update(fetched)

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
    for rid, r in [*repos.items(), *merged.items()]:  # a renamed repo keeps its history under the name we published
        if r.get("stargazers_count") is not None:
            snapshot[rid] = r["stargazers_count"]
    write_json(snapshot_path, dict(sorted(snapshot.items())))

    pool = {"date": day, "repos": merged, "signals": sig_merged, "gone": gone}
    write_json(DATA / "candidates" / "pool.json", pool)
    log(f"collected {len(sig_merged)} signalled repos, enriched {len(merged)}, snapshot has {len(snapshot)}")
    fresh = sum(1 for rid in published if rid in repos)
    log(f"fresh numbers for {fresh} of {len(published)} published repos")
    return pool


if __name__ == "__main__":
    run()
