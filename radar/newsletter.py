"""The Daily 5 and the weekly Top 10, built from the same entries as the website.

Each issue is saved to data/newsletter/ (the site shows them as an archive) and, when
BUTTONDOWN_API_KEY is set, sent through Buttondown.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from typing import List

from radar.common import DATA, HttpError, config, days_ago, http, log, read_json, today, utm, write_json

NL = DATA / "newsletter"


def all_entries() -> List[dict]:
    return [read_json(p) for p in (DATA / "entries").glob("*.json")]


def fmt_num(n: int) -> str:
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
MAX_PITCH = 200


def active_promotions(day: str, placement: str = "newsletter") -> List[dict]:
    """Paid placements running on `day`. Anything malformed stays off rather than running
    forever: a placement nobody can switch off is worse than one that never appears."""
    out = []
    for p in config().get("promoted", []) or []:
        pitch = p.get("pitch") or ""
        if not (p.get("sponsor") and REPO_RE.match(p.get("repo") or "") and pitch and len(pitch) <= MAX_PITCH):
            continue
        starts, ends = p.get("starts", ""), p.get("ends", "")
        if not (DATE_RE.match(starts) and DATE_RE.match(ends)) or ends < starts:
            continue
        if placement not in (p.get("placements") or ["site", "newsletter"]):
            continue
        if starts <= day <= ends:
            out.append(p)
    return out


def promo_lines(day: str) -> List[str]:
    """One clearly labelled block per active sponsor, for the end of the issue.

    The numbers come from the same promoted.json the site reads, so a sponsor's block in
    the mail cannot claim a star count the site would contradict. A placement whose repo
    has not been fetched yet, or that was blocked, is left out rather than guessed at."""
    data = read_json(DATA / "promoted.json", {}) or {}
    lines: List[str] = []
    for p in active_promotions(day):
        repo = data.get(p["repo"])
        if not repo or repo.get("blocked"):
            continue
        stars = f" · ★ {repo.get('stars', 0):,}" if repo.get("stars") else ""
        name = p["repo"].split("/")[1]
        lines += ["---", f"**SPONSORED** · paid placement by {p['sponsor']}", "",
                  f"### [{name}](https://github.com/{p['repo']})", "",
                  f"*{p['repo']}{stars}*", "", p["pitch"], ""]
        if repo.get("description"):
            lines += [f"On GitHub: {repo['description']}", ""]
        if p.get("url"):
            lines += [f"[More from {p['sponsor']}]({p['url']})", ""]
    return lines


def pick_daily(entries: List[dict], day: str, sent: List[str], n: int = 5) -> List[dict]:
    # Directory entries are back catalogue, not news, so they never go in the Daily 5.
    recent = [e for e in entries if e["first_seen"] >= days_ago(3, day) and e["id"] not in sent
              and e.get("kind") != "directory"]
    # Stars then id break score ties, so the same day always produces the same issue.
    recent.sort(key=lambda e: (e["first_seen"] == day, e["score"], e.get("stars", 0), e["id"]), reverse=True)
    return recent[:n]


def pick_weekly(entries: List[dict], day: str, n: int = 10) -> List[dict]:
    pool = [e for e in entries if e.get("last_updated", "") >= days_ago(2, day)]
    pool.sort(key=lambda e: (e.get("stars_7d", 0), e.get("stars", 0), e["id"]), reverse=True)
    return pool[:n]


def render(kind: str, picks: List[dict], day: str) -> dict:
    cfg = config()["site"]
    pretty = dt.date.fromisoformat(day).strftime("%a %d %b %Y")
    if kind == "weekly":
        subject = f"Top {len(picks)} open-source projects of the week ({pretty})"
        intro = "The repositories that gained the most stars over the last seven days."
    else:
        lead = picks[0]["title"] if picks else ""
        subject = f"The Daily 5: {lead} and {len(picks) - 1} more" if picks else "The Daily 5"
        n = len(picks)
        word = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}.get(n, str(n))
        noun = "project" if n == 1 else "projects"
        intro = f"{word} open-source {noun} developers started paying attention to this week. {pretty}."
    lines = [intro, ""]
    campaign = f"{kind}-{day}"
    for i, e in enumerate(picks, 1):
        page = utm(f"{cfg['url']}/repo/{e['owner']}/{e['name']}", "newsletter", "email", campaign)
        meta = " · ".join(filter(None, [e.get("language"), f"★ {fmt_num(e['stars'])}",
                                        f"+{fmt_num(e.get('stars_7d', 0))} this week" if e.get("stars_7d") else ""]))
        lines += [f"## {i}. [{e['title']}]({page})", f"*{e['id']} · {meta}*", "", e["summary"], ""]
        if e.get("why_trending"):
            lines += [f"**Why now:** {e['why_trending']}", ""]
        if e.get("install_command"):
            lines += ["```", e["install_command"], "```", ""]
    lines += promo_lines(day)
    lines += ["---", f"Browse everything at [{cfg['name']}]({utm(cfg['url'], 'newsletter', 'email', campaign)}). Summaries are written by an AI model, named on each project's page, and checked against the project's README and GitHub data. Share them freely under CC BY 4.0 with a link back."]
    return {"date": day, "kind": kind, "subject": subject, "body": "\n".join(lines), "ids": [e["id"] for e in picks]}


def send(issue: dict) -> str:
    key = os.environ.get("BUTTONDOWN_API_KEY")
    if not key:
        return "not sent: BUTTONDOWN_API_KEY not set"
    status = os.environ.get("NEWSLETTER_STATUS", "about_to_send").strip().lower()
    if status not in ("draft", "about_to_send"):
        status = "draft"
    live = os.environ.get("NEWSLETTER_LIVE", "").strip().lower() in ("1", "true", "yes")
    headers = {"Authorization": f"Token {key}", "Content-Type": "application/json"}
    if status != "draft":
        # Buttondown asks once per API key before it will send real email to real people.
        # That confirmation is the newsletter owner's to give, so it comes from a repository
        # variable rather than being baked in here.
        if not live:
            return ("not sent: this would email your subscribers immediately. Set the repository variable "
                    "NEWSLETTER_LIVE to true to confirm, or NEWSLETTER_STATUS to draft to review each issue "
                    "in Buttondown first")
        headers["X-Buttondown-Live-Dangerously"] = "true"
    body = json.dumps({"subject": issue["subject"], "body": issue["body"], "status": status}).encode()
    try:
        http("https://api.buttondown.com/v1/emails", method="POST", body=body, headers=headers)
    except (HttpError, OSError) as e:
        # Never raise: the issue is already archived, and the reason must reach the log.
        return f"not sent: {e}" + (f" said: {e.body[:400]}" if isinstance(e, HttpError) and e.body else "")
    return f"sent to Buttondown with status {status}"


def run(kind: str = "auto") -> dict:
    day = today()
    if kind == "auto":
        kind = "weekly" if dt.date.fromisoformat(day).weekday() == 0 else "daily"
    archive = NL / "issues" / f"{day}-{kind}.json"
    done = read_json(archive, {}) or {}
    if str(done.get("result", "")).startswith("sent to Buttondown"):
        # A missed schedule is retried later the same day; an issue that already reached
        # Buttondown must not be built and sent a second time.
        log(f"the {kind} issue for {day} has already gone out, nothing to do")
        return {"skipped": f"the {kind} issue for {day} has already gone out"}

    entries = all_entries()
    state = read_json(NL / "sent.json", {"ids": []}) or {"ids": []}
    picks = pick_weekly(entries, day) if kind == "weekly" else pick_daily(entries, day, state["ids"])
    if len(picks) < 3:
        log(f"only {len(picks)} entries available; skipping the {kind} issue")
        return {"skipped": True}
    issue = render(kind, picks, day)
    result = send(issue)
    issue["result"] = result
    # Archived with its outcome, so a later run of the same day can tell sent from not sent.
    write_json(archive, issue)
    # Only remember what actually reached Buttondown. A repo in an issue that never went out
    # must stay eligible for the next one, or nobody ever hears about it.
    if kind == "daily" and not result.startswith("not sent"):
        state["ids"] = (state["ids"] + issue["ids"])[-500:]
        write_json(NL / "sent.json", state)
    log(f"{kind} issue '{issue['subject']}': {result}")
    return issue


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "auto")
