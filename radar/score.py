"""Score candidates (no AI) and refresh the numbers on published entries."""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
from typing import Dict, Iterable, List, Optional

from radar.common import DATA, config, days_ago, entry_path, log, read_json, today, write_json

SPAM_RE = re.compile(r"\b(airdrop|giveaway|free\s+robux|crack(ed)?|keygen|hack\s+tool|cheat|aimbot|"
                     r"spoofer|free\s+v-?bucks|wallet\s+drainer|sniper\s+bot|pump\s*fun)\b", re.I)


def star_on(day: str, rid: str) -> Optional[int]:
    snap = read_json(DATA / "snapshots" / f"{day}.json", {}) or {}
    return snap.get(rid)


def history(rid: str, days: int = 30, base: Optional[str] = None) -> List[dict]:
    out = []
    for i in range(days, -1, -1):
        d = days_ago(i, base)
        s = star_on(d, rid)
        if s is not None:
            out.append({"date": d, "stars": s})
    return out


def age_days(created_at: Optional[str], base: str) -> int:
    if not created_at:
        return 9999
    c = dt.date.fromisoformat(created_at[:10])
    return (dt.date.fromisoformat(base) - c).days


def growth_7d(rid: str, repo: dict, sigs: List[dict], base: str) -> int:
    now = repo.get("stargazers_count") or 0
    week_ago = None
    for back in range(7, 10):  # tolerate a missing day
        week_ago = star_on(days_ago(back, base), rid)
        if week_ago is not None:
            break
    if week_ago is not None:
        return max(0, now - week_ago)
    weekly = [s["stars_gained"] for s in sigs if s["source"] == "github-trending" and s.get("period") == "weekly"]
    if weekly:
        return max(weekly)
    daily = [s["stars_gained"] for s in sigs if s["source"] == "github-trending" and s.get("period") == "daily"]
    if daily:
        return max(daily) * 5  # conservative estimate
    if age_days(repo.get("created_at"), base) <= 7:
        return now
    return 0


# Public defaults. The live values come from the RADAR_FILTERS repository secret (JSON),
# so people selling fake stars cannot read the exact thresholds. See SETUP.md.
DEFAULT_FILTERS = {
    "ratio_min_stars": 150,          # fork ratio check applies from this many stars
    "min_fork_ratio": 0.005,         # forks / stars below this looks bought
    "filler_topics_min": 2,          # this many filler topics marks a download lure
    "spike_stars_7d": 800,           # weekly gain that triggers the spike check
    "spike_fork_ratio": 0.008,
    "new_owner_min_stars": 200,
    "new_owner_max_repo_age": 14,    # days
    "new_owner_max_account_age": 30, # days
    "new_owner_max_repos": 3,
    "extra_spam_terms": [],          # extra words or phrases, case-insensitive
    # A batch of repos whose star counts match almost exactly, all of whose stars arrived
    # at once, and none of which anyone discussed anywhere. Organic projects do not turn up
    # in groups with the same total, so the group itself is the evidence.
    "cluster_min_repos": 4,          # this many alike is a cluster
    "cluster_star_window": 4,        # stars within this of each other count as the same
    "cluster_fresh_ratio": 0.9,      # this much of the stars gained in the last week
}


def filters() -> dict:
    f = dict(DEFAULT_FILTERS)
    raw = os.environ.get("RADAR_FILTERS", "").strip()
    if raw:
        try:
            f.update({k: v for k, v in json.loads(raw).items() if k in DEFAULT_FILTERS})
        except (ValueError, AttributeError):
            log("RADAR_FILTERS is not valid JSON; using public defaults")
    return f


FILLER_TOPIC_RE = re.compile(r"^(beginner|advanced|tutorial|free|download|crack|full|latest)-|-(tutorial|download|free|crack)$")


def owner_is_new(repo: dict, base: str, f: Optional[dict] = None) -> bool:
    """True when the owner is a personal account under 30 days old with few repos (lure pattern)."""
    login = repo.get("owner_login")
    if not login or repo.get("owner_type") == "Organization":
        return False
    try:
        from radar.common import github_headers, http_json
        u = http_json(f"https://api.github.com/users/{login}", headers=github_headers())
    except Exception:
        return False  # unknown, do not punish
    f = f or filters()
    return age_days(u.get("created_at"), base) < f["new_owner_max_account_age"] and (u.get("public_repos") or 0) <= f["new_owner_max_repos"]


def is_suspicious(repo: dict, sigs: List[dict], g7: int, base: Optional[str] = None) -> Optional[str]:
    f = filters()
    text = " ".join(filter(None, [repo.get("full_name"), repo.get("description")]))
    if SPAM_RE.search(text) or any(t.lower() in text.lower() for t in f["extra_spam_terms"] if t):
        return "spam keywords"
    stars = repo.get("stargazers_count") or 0
    forks = repo.get("forks_count") or 0
    social = {s["source"] for s in sigs} & {"hackernews", "reddit"}
    if stars >= f["ratio_min_stars"] and forks / stars < f["min_fork_ratio"] and not social:
        return "possible fake stars (many stars but almost no forks, and no discussion anywhere)"
    filler = [t for t in repo.get("topics") or [] if FILLER_TOPIC_RE.search(t)]
    if len(filler) >= f["filler_topics_min"]:
        return f"filler topics typical of download lures: {', '.join(filler[:3])}"
    if g7 > f["spike_stars_7d"] and stars and forks / stars < f["spike_fork_ratio"] and not social and (repo.get("open_issues_count") or 0) == 0:
        return "possible fake stars (fast growth, almost no forks or issues, no discussion anywhere)"
    if (base and stars >= f["new_owner_min_stars"] and age_days(repo.get("created_at"), base) <= f["new_owner_max_repo_age"]
            and owner_is_new(repo, base, f)):
        return "brand-new owner account with a sudden star spike"
    return None


def star_clusters(scored: List[dict], pool: dict, f: dict) -> Dict[str, str]:
    """Find candidates that arrived as a batch of near-identical repositories.

    Every other check here has a star floor, because a fork ratio or an owner age means
    little on a repo with nine stars. That leaves a gap: enough stars to rank, too few to
    be looked at. Bought stars sit in it. What gives a batch away is not any one repo but
    the shape of the group: twenty repositories that all have seventy-one stars, all gained
    in the same week, none of them discussed anywhere. Nothing organic looks like that.

    Returns {repo id: reason} for every member of every cluster found.
    """
    watch = []
    for s in scored:
        stars = s.get("stars") or 0
        if stars <= 0 or s.get("stars_7d", 0) < f["cluster_fresh_ratio"] * stars:
            continue  # an established repo's total says nothing about this week
        if {sig["source"] for sig in pool["signals"].get(s["id"], [])} & {"hackernews", "reddit"}:
            continue  # somebody actually talked about it
        watch.append(s)

    watch.sort(key=lambda s: s["stars"])
    out: Dict[str, str] = {}
    i = 0
    while i < len(watch):
        j = i
        while j + 1 < len(watch) and watch[j + 1]["stars"] - watch[i]["stars"] <= f["cluster_star_window"]:
            j += 1
        group = watch[i:j + 1]
        if len(group) >= f["cluster_min_repos"]:
            lo, hi = group[0]["stars"], group[-1]["stars"]
            span = f"{lo}" if lo == hi else f"{lo} to {hi}"
            reason = (f"one of {len(group)} new repositories that appeared together with {span} stars each, "
                      "all gained this week and none discussed anywhere, which is what bought stars look like")
            for s in group:
                out[s["id"]] = reason
            i = j + 1
        else:
            i += 1
    return out


def score_one(rid: str, repo: dict, sigs: List[dict], base: str) -> dict:
    stars = repo.get("stargazers_count") or 0
    g7 = growth_7d(rid, repo, sigs, base)
    momentum = min(40.0, 40 * math.log10(1 + g7) / math.log10(1 + 5000))
    relative = min(1.0, g7 / max(stars, 1))
    momentum = min(40.0, momentum * (0.75 + 0.5 * relative))

    sources = {s["source"] for s in sigs}
    hn_points = max([s.get("points", 0) for s in sigs if s["source"] == "hackernews"] or [0])
    rd_score = max([s.get("score", 0) for s in sigs if s["source"] == "reddit"] or [0])
    buzz = min(25.0, 7 * len(sources) + min(8, hn_points / 50) + min(5, rd_score / 200))

    pushed_days = age_days(repo.get("pushed_at"), base)
    health = (10 if pushed_days <= 7 else 6 if pushed_days <= 30 else 0)
    health += 5 if repo.get("license") and repo["license"] != "NOASSERTION" else 0
    health += 5 if repo.get("description") else 0

    age = age_days(repo.get("created_at"), base)
    novelty = 15 if age <= 30 else 10 if age <= 90 else 4 if age <= 365 else 0

    return {
        "id": rid,
        "score": round(momentum + buzz + health + novelty, 1),
        "stars": stars,
        "stars_7d": g7,
        "age_days": age,
        "sources": sorted(sources),
        "signals": sigs,
        "repo": repo,
    }


def refresh_entries(base: str, gone: Iterable[str] = ()) -> int:
    """Update the numbers on published entries, and note the ones GitHub no longer has."""
    gone = set(gone)
    n = 0
    for p in (DATA / "entries").glob("*.json"):
        e = read_json(p)
        rid = e["id"]
        if rid in gone:
            if not e.get("gone_since"):
                e["gone_since"] = base  # the day we noticed; GitHub does not say when it went
                write_json(p, e)
            continue
        now = star_on(base, rid)
        if now is None:
            continue
        e.pop("gone_since", None)  # it came back
        hist = history(rid, 30, base)
        week = next((h["stars"] for h in reversed(hist) if h["date"] <= days_ago(7, base)), None)
        e["stars"] = now
        if week is not None:
            e["stars_7d"] = max(0, now - week)
        e["stars_history"] = hist
        e["last_updated"] = base
        write_json(p, e)
        n += 1
    return n


def run() -> List[dict]:
    cfg = config()
    base = today()
    pool = read_json(DATA / "candidates" / "pool.json", {"repos": {}, "signals": {}})
    published = {p.stem.replace("__", "/", 1) for p in (DATA / "entries").glob("*.json")}
    rejected_recent = set()
    for i in range(0, 14):
        for r in read_json(DATA / "rejected" / f"{days_ago(i, base)}.json", []) or []:
            rejected_recent.add(r["id"])

    scored, skipped = [], []
    for rid, sigs in pool["signals"].items():
        repo = pool["repos"].get(rid)
        if not repo or rid in published or rid in rejected_recent:
            continue
        if repo.get("fork") or repo.get("archived") or repo.get("disabled"):
            continue
        if (repo.get("stargazers_count") or 0) < cfg["score"]["min_stars"]:
            continue
        s = score_one(rid, repo, sigs, base)
        why = is_suspicious(repo, sigs, s["stars_7d"], base if s["score"] >= 50 else None)
        if why:
            skipped.append({"id": rid, "reason": why})
            continue
        scored.append(s)

    clustered = star_clusters(scored, pool, filters())
    if clustered:
        skipped += [{"id": rid, "reason": why} for rid, why in clustered.items()]
        scored = [s for s in scored if s["id"] not in clustered]
        log(f"dropped {len(clustered)} repos that arrived as look-alike batches")

    scored.sort(key=lambda s: s["score"], reverse=True)
    top = scored[: cfg["score"]["keep_top"]]
    write_json(DATA / "candidates" / "latest.json", {"date": base, "candidates": top, "skipped": skipped})
    refreshed = refresh_entries(base, pool.get("gone", []))
    log(f"scored {len(scored)}, kept {len(top)}, skipped {len(skipped)} as suspicious, refreshed {refreshed} entries")
    return top


if __name__ == "__main__":
    run()
