"""The daily edition as a short thread on Bluesky, Threads and Mastodon.

A thread says nothing the site does not already say. The opening post names the day, each
following post is one entry's fact-checked summary word for word (shortened at a word
boundary only if a platform's limit demands it), and the last post says how the summaries
are made. No figures go in the prose, no praise is added, and paid placements are never
posted as picks.

The thread is composed once per day and stored in data/social/<date>.json, together with
every post id each platform returns. That ledger is what makes the three daily schedules
safe: a repeat run posts nothing already posted, and a thread that broke half way resumes
from the post after the last one that went out.

Review mode (`social.mode` = "review" in config/radar.json) holds every thread for a person:
the run opens a GitHub issue showing the posts, and nothing is posted until that issue has
the `approve-social` label. Approval counts for that day's thread only.
With `social.auto_approve_minutes` set, a thread nobody has acted on by then is approved by
the bot: it adds the label and says so on the issue, so the record shows who approved what.
Closing the issue or adding the `hold` label first stops that.

Each platform is used only when its credentials are set, so a missing secret skips that
platform and never stops the others.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import time
import urllib.parse
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Union

from radar.common import DATA, HttpError, config, github_headers, http, http_json, log, read_json, today, utm, write_json

APPROVE_LABEL = "approve-social"
# Stands in for utm_source until a post is rendered for one platform.
PLATFORM = "__platform__"
REVIEW_LABEL = "social-review"
# Added within the wait, this stops the automatic approval of that day's thread.
HOLD_LABEL = "hold"
SLEEP: Callable[[float], None] = time.sleep


# --- composing ---------------------------------------------------------------------------

@dataclass
class Link:
    """A link shown as short text. Bluesky can show the short text and link the full URL;
    the other platforms get the full URL, which Mastodon counts as 23 characters."""
    display: str
    url: str


Part = Union[str, Link]


def social_config() -> dict:
    return config().get("social", {}) or {}


def auto_approve_minutes() -> int:
    """Minutes a review issue waits for a person before the bot approves it; 0 turns it off."""
    try:
        return max(0, int(social_config().get("auto_approve_minutes", 0) or 0))
    except (TypeError, ValueError):
        return 0


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _output(name: str, value: str) -> None:
    """Hands a value to the next workflow step, when running in GitHub Actions."""
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def _promoted_repos(day: str) -> set:
    out = set()
    for p in config().get("promoted", []) or []:
        if p.get("repo") and p.get("starts", "") <= day <= p.get("ends", ""):
            out.add(p["repo"])
    return out


def pick(day: str, n: int) -> List[dict]:
    """The day's edition in its published order: daily entries only, never a paid slot."""
    ids = read_json(DATA / "days" / f"{day}.json", []) or []
    paid = _promoted_repos(day)
    out = []
    for rid in ids:
        if rid in paid or "/" not in rid:
            continue
        owner, name = rid.split("/", 1)
        e = read_json(DATA / "entries" / f"{owner}__{name}.json")
        if not e or e.get("kind") == "directory" or not e.get("summary"):
            continue
        out.append(e)
        if len(out) == n:
            break
    return out


def compose(day: str, entries: List[dict]) -> List[List[Part]]:
    site = config()["site"]["url"].rstrip("/")
    host = urllib.parse.urlparse(site).netloc
    campaign = f"daily-{day}"
    n = len(entries)
    word = {2: "Two", 3: "Three", 4: "Four", 5: "Five"}.get(n, str(n))
    pretty = dt.date.fromisoformat(day).strftime("%a %d %b %Y")
    tags = " ".join(f"#{t}" for t in social_config().get("hashtags", []))
    posts: List[List[Part]] = [[
        f"Git Radar, {pretty}. {word} projects from today's edition of the open-source repos developers "
        "are starting to use.\n\nThe full edition: ",
        Link(f"{host}/edition/{day}", utm(f"{site}/edition/{day}/", PLATFORM, "social", campaign)),
        f"\n\n{tags}" if tags else "",
    ]]
    for i, e in enumerate(entries, 1):
        head = f"{i}/{n} {e['id']}" + (f" · {e['language']}" if e.get("language") else "")
        page = f"{site}/repo/{e['owner']}/{e['name']}"
        posts.append([head, "\n\n", e["summary"].strip(), "\n\n",
                      Link(f"{host}/repo/{e['owner']}/{e['name']}", utm(page, PLATFORM, "social", campaign))])
    posts.append([
        "Each summary is written by an AI model and checked against the project's README and GitHub data "
        "before it is published. One email a morning: ",
        Link(f"{host}/newsletter", utm(f"{site}/newsletter", PLATFORM, "social", campaign)),
    ])
    return [[p for p in post if p != ""] for post in posts]


def to_json(posts: List[List[Part]]) -> list:
    return [[{"link": p.display, "url": p.url} if isinstance(p, Link) else p for p in post] for post in posts]


def from_json(raw: list) -> List[List[Part]]:
    return [[Link(p["link"], p["url"]) if isinstance(p, dict) else p for p in post] for post in raw]


# --- rendering per platform --------------------------------------------------------------

def _shorten(post: List[Part], too_long_by: int) -> List[Part]:
    """Trim the longest plain-text part (the summary) at a word boundary. Words are only
    removed, never changed, so the post still says nothing the fact-checker did not pass."""
    texts = [(len(p), i) for i, p in enumerate(post) if isinstance(p, str)]
    _, i = max(texts)
    s = post[i]
    keep = max(0, len(s) - too_long_by - 1)
    cut = s[:keep].rsplit(" ", 1)[0].rstrip(" ,.;:") if keep else ""
    out = list(post)
    out[i] = cut + "…"
    return out


def plain(post: List[Part], platform: str) -> str:
    return "".join(p.url.replace(PLATFORM, platform) if isinstance(p, Link) else p for p in post)


def length(post: List[Part], platform: str) -> int:
    if platform == "bluesky":
        return sum(len(p.display) if isinstance(p, Link) else len(p) for p in post)
    if platform == "mastodon":
        return sum(23 if isinstance(p, Link) else len(p) for p in post)
    return len(plain(post, platform))


def fit(post: List[Part], platform: str) -> List[Part]:
    limit = int(social_config().get("limits", {}).get(platform, 300))
    over = length(post, platform) - limit
    return _shorten(post, over) if over > 0 else post


def bluesky_record(post: List[Part], day: str) -> dict:
    text, facets = "", []
    for p in post:
        if isinstance(p, Link):
            start = len(text.encode("utf-8"))
            text += p.display
            facets.append({"index": {"byteStart": start, "byteEnd": len(text.encode("utf-8"))},
                           "features": [{"$type": "app.bsky.richtext.facet#link",
                                         "uri": p.url.replace(PLATFORM, "bluesky")}]})
        else:
            for m in re.finditer(r"(?<!\w)#(\w+)", p):
                start = len((text + p[:m.start()]).encode("utf-8"))
                facets.append({"index": {"byteStart": start, "byteEnd": start + len(m.group(0).encode("utf-8"))},
                               "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1)}]})
            text += p
    rec = {"$type": "app.bsky.feed.post", "text": text, "langs": ["en"],
           "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}
    if facets:
        rec["facets"] = facets
    return rec


# --- platforms ---------------------------------------------------------------------------

def _json_post(url: str, payload: dict, headers: Optional[dict] = None) -> dict:
    # No retries on a post: a 502 after the platform accepted it would post it twice.
    raw = http(url, method="POST", body=json.dumps(payload).encode(),
               headers={"Content-Type": "application/json", **(headers or {})}, retries=0)
    return json.loads(raw.decode("utf-8") or "{}")


def _form_post(url: str, fields: dict, headers: Optional[dict] = None) -> dict:
    raw = http(url, method="POST", body=urllib.parse.urlencode(fields).encode(),
               headers={"Content-Type": "application/x-www-form-urlencoded", **(headers or {})}, retries=0)
    return json.loads(raw.decode("utf-8") or "{}")


class Bluesky:
    name = "bluesky"

    def __init__(self) -> None:
        self.pds = os.environ.get("BLUESKY_PDS", "https://bsky.social").rstrip("/")
        self.session: Optional[dict] = None

    @staticmethod
    def configured() -> bool:
        return bool(os.environ.get("BLUESKY_HANDLE") and os.environ.get("BLUESKY_APP_PASSWORD"))

    def _login(self) -> dict:
        if not self.session:
            self.session = _json_post(f"{self.pds}/xrpc/com.atproto.server.createSession", {
                "identifier": os.environ["BLUESKY_HANDLE"], "password": os.environ["BLUESKY_APP_PASSWORD"]})
        return self.session

    def post(self, post: List[Part], day: str, i: int, reply: Optional[dict]) -> dict:
        s = self._login()
        rec = bluesky_record(post, day)
        if reply:
            rec["reply"] = reply
        out = _json_post(f"{self.pds}/xrpc/com.atproto.repo.createRecord",
                         {"repo": s["did"], "collection": "app.bsky.feed.post", "record": rec},
                         {"Authorization": f"Bearer {s['accessJwt']}"})
        ref = {"uri": out["uri"], "cid": out["cid"]}
        root = (reply or {}).get("root") or ref
        return {"id": ref, "reply": {"root": root, "parent": ref}}

    @staticmethod
    def followers() -> Optional[int]:
        handle = os.environ.get("BLUESKY_HANDLE")
        if not handle:
            return None
        out = http_json("https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor="
                        + urllib.parse.quote(handle))
        return int(out["followersCount"])


class Threads:
    name = "threads"
    base = "https://graph.threads.net/v1.0"

    @staticmethod
    def configured() -> bool:
        return bool(os.environ.get("THREADS_ACCESS_TOKEN"))

    def post(self, post: List[Part], day: str, i: int, reply: Optional[dict]) -> dict:
        tok = os.environ["THREADS_ACCESS_TOKEN"]
        fields = {"media_type": "TEXT", "text": plain(post, self.name), "access_token": tok}
        if reply:
            fields["reply_to_id"] = reply["id"]
        container = _form_post(f"{self.base}/me/threads", fields)["id"]
        # Meta asks for a container to finish processing before it is published.
        for _ in range(20):
            st = http_json(f"{self.base}/{container}?fields=status,error_message&access_token={urllib.parse.quote(tok)}")
            if st.get("status") in ("FINISHED", "PUBLISHED"):
                break
            if st.get("status") in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Threads container {st.get('status')}: {st.get('error_message', '')}")
            SLEEP(3)
        out = _form_post(f"{self.base}/me/threads_publish", {"creation_id": container, "access_token": tok})
        return {"id": out["id"], "reply": {"id": out["id"]}}

    @staticmethod
    def token_days_left(day: str) -> Optional[int]:
        """Long-lived Threads tokens last 60 days. The date you created it, set as the
        repository variable THREADS_TOKEN_ISSUED, turns that into a warning in good time."""
        issued = os.environ.get("THREADS_TOKEN_ISSUED", "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", issued):
            return None
        return 60 - (dt.date.fromisoformat(day) - dt.date.fromisoformat(issued)).days


class Mastodon:
    name = "mastodon"

    @staticmethod
    def configured() -> bool:
        return bool(os.environ.get("MASTODON_INSTANCE") and os.environ.get("MASTODON_ACCESS_TOKEN"))

    @staticmethod
    def _base() -> str:
        inst = os.environ["MASTODON_INSTANCE"].strip().rstrip("/")
        return inst if inst.startswith("https://") else f"https://{inst}"

    def post(self, post: List[Part], day: str, i: int, reply: Optional[dict]) -> dict:
        fields = {"status": plain(post, self.name), "language": "en",
                  # The opening post is public; replies stay off the local timelines.
                  "visibility": "unlisted" if reply else "public"}
        if reply:
            fields["in_reply_to_id"] = reply["id"]
        out = _form_post(f"{self._base()}/api/v1/statuses", fields, {
            "Authorization": f"Bearer {os.environ['MASTODON_ACCESS_TOKEN']}",
            # Mastodon drops a repeat of the same key for an hour: a second guard against doubles.
            "Idempotency-Key": f"git-radar-{day}-{i}"})
        return {"id": out["id"], "reply": {"id": out["id"]}}

    @staticmethod
    def followers() -> Optional[int]:
        if not Mastodon.configured():
            return None
        out = http_json(f"{Mastodon._base()}/api/v1/accounts/verify_credentials",
                        headers={"Authorization": f"Bearer {os.environ['MASTODON_ACCESS_TOKEN']}"})
        return int(out["followers_count"])


PLATFORMS = {"bluesky": Bluesky, "threads": Threads, "mastodon": Mastodon}


# --- review through a GitHub issue -------------------------------------------------------

def _gh(path: str, method: str = "GET", payload: Optional[dict] = None):
    repo = os.environ["GITHUB_REPOSITORY"]
    body = json.dumps(payload).encode() if payload is not None else None
    raw = http(f"https://api.github.com/repos/{repo}{path}", method=method, body=body,
               headers={**github_headers(), "Content-Type": "application/json"}, retries=0)
    return json.loads(raw.decode("utf-8") or "null")


def review_body(day: str, posts: List[List[Part]], platforms: List[str]) -> str:
    lines = [f"The social thread for {day} is waiting for you. Nothing is posted until this issue has "
             f"the `{APPROVE_LABEL}` label; adding it posts the thread within a few minutes."]
    wait = auto_approve_minutes()
    if wait:
        lines += ["", f"If nobody acts on this issue within {wait} minutes, the bot adds the label itself and "
                      f"posts the thread. To stop that, close this issue or add the `{HOLD_LABEL}` label."]
    lines += ["", f"Platforms with credentials set: {', '.join(platforms) or 'none yet'}.", ""]
    for i, post in enumerate(posts, 1):
        lines += [f"**Post {i}**", "", "```", plain(post, "review").strip(), "```", ""]
    lines += ["To skip today, close this issue. To edit, change `data/social/" + day + ".json` on main before approving."]
    return "\n".join(lines)


def approved(ledger: dict, platforms: List[str]) -> bool:
    """True once the day's review issue carries the approval label. Opens the issue on the
    first call. Without GitHub access nothing can be approved, so nothing is posted."""
    review = ledger.setdefault("review", {})
    if review.get("approved"):
        return True
    if not (os.environ.get("GITHUB_REPOSITORY") and (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"))):
        log("social: review mode needs GITHUB_TOKEN and GITHUB_REPOSITORY; nothing posted")
        return False
    if not review.get("issue"):
        for name, color, desc in ((REVIEW_LABEL, "c5def5", "A social thread waiting for review"),
                                  (APPROVE_LABEL, "0e8a16", "Post this social thread"),
                                  (HOLD_LABEL, "d93f0b", "Do not approve this social thread automatically")):
            try:
                _gh("/labels", "POST", {"name": name, "color": color, "description": desc})
            except HttpError as e:
                if e.status != 422:  # 422 = the label already exists
                    raise
        issue = _gh("/issues", "POST", {"title": f"Social thread for {ledger['date']}",
                                        "body": review_body(ledger["date"], from_json(ledger["posts"]), platforms),
                                        "labels": [REVIEW_LABEL]})
        review["issue"] = issue["number"]
        log(f"social: opened issue #{issue['number']} for review")
        _output("review_opened", str(issue["number"]))
        return False
    issue = _gh(f"/issues/{review['issue']}")
    # The label is the decision. It counts even on an issue that was closed first, because
    # closing and then labelling (as happened on 21 Dec) plainly means "post it".
    if any(lb.get("name") == APPROVE_LABEL for lb in issue.get("labels", [])):
        review["approved"] = True
        review.pop("skipped", None)
        return True
    if issue.get("state") == "closed":
        review["skipped"] = True
        return False
    if auto_approved(review, issue):
        return True
    return False


def auto_approved(review: dict, issue: dict) -> bool:
    """Approves an open, unlabelled review issue once it has waited long enough. The label and
    a comment go on the issue, so it is plain afterwards that the bot approved it, not a person."""
    wait = auto_approve_minutes()
    names = {lb.get("name") for lb in issue.get("labels", [])}
    if not wait or HOLD_LABEL in names or not issue.get("created_at"):
        return False
    opened = dt.datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))
    waited = (now() - opened).total_seconds() / 60
    if waited < wait:
        return False
    number = review["issue"]
    _gh(f"/issues/{number}/labels", "POST", {"labels": [APPROVE_LABEL]})
    _gh(f"/issues/{number}/comments", "POST", {
        "body": f"Auto-approved: nobody acted on this issue within {wait} minutes, so the bot added "
                f"`{APPROVE_LABEL}`. Add `{HOLD_LABEL}` within the wait to stop this on a later day."})
    review["approved"] = True
    review["auto_approved"] = now().isoformat(timespec="seconds")
    log(f"social: auto-approved issue #{number} after {int(waited)} minutes with no review")
    return True


def close_review(ledger: dict) -> None:
    number = (ledger.get("review") or {}).get("issue")
    if not number or ledger["review"].get("closed") or not os.environ.get("GITHUB_REPOSITORY"):
        return
    done = [f"- {k}: {v.get('status')}" for k, v in sorted(ledger.get("platforms", {}).items())]
    _gh(f"/issues/{number}/comments", "POST", {"body": "Posted.\n\n" + "\n".join(done)})
    _gh(f"/issues/{number}", "PATCH", {"state": "closed", "state_reason": "completed"})
    ledger["review"]["closed"] = True


# --- the run -----------------------------------------------------------------------------

def ledger_path(day: str):
    return DATA / "social" / f"{day}.json"


def post_thread(client, ledger: dict) -> None:
    day, posts = ledger["date"], from_json(ledger["posts"])
    state = ledger.setdefault("platforms", {}).setdefault(client.name, {"ids": [], "status": "not started"})
    path = ledger_path(day)
    for i in range(len(state["ids"]), len(posts)):
        reply = state.get("reply") if i > 0 else None
        try:
            out = client.post(fit(posts[i], client.name), day, i, reply)
        except (HttpError, OSError, KeyError, ValueError, RuntimeError) as e:
            detail = f" said: {e.body[:300]}" if isinstance(e, HttpError) and e.body else ""
            state["status"] = f"failed at post {i + 1}: {e}{detail}"
            write_json(path, ledger)
            log(f"social: {client.name} {state['status']}")
            return
        state["ids"].append(out["id"])
        state["reply"] = out["reply"]
        state["status"] = "posted" if len(state["ids"]) == len(posts) else f"posted {len(state['ids'])} of {len(posts)}"
        # Saved after every post, so a crash part way resumes from the next one.
        write_json(path, ledger)
    state["at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    write_json(path, ledger)
    log(f"social: {client.name} {state['status']}")


def run() -> dict:
    day = today()
    cfg = social_config()
    path = ledger_path(day)
    ledger = read_json(path)
    if not ledger:
        entries = pick(day, int(cfg.get("entries_per_thread", 3)))
        if len(entries) < 2:
            log(f"social: {len(entries)} entries in today's edition so far; trying again on the next run")
            return {"skipped": "not enough entries yet"}
        ledger = {"date": day, "mode": cfg.get("mode", "review"), "posts": to_json(compose(day, entries)),
                  "ids": [e["id"] for e in entries]}
        write_json(path, ledger)

    warnings = []
    left = Threads.token_days_left(day)
    if Threads.configured() and left is not None and left <= 10:
        warnings.append(f"Threads token expires in {left} days; create a new one and update "
                        "THREADS_ACCESS_TOKEN and THREADS_TOKEN_ISSUED")
    ledger["warnings"] = warnings

    names = [n for n in cfg.get("platforms", list(PLATFORMS)) if n in PLATFORMS]
    ready = [n for n in names if PLATFORMS[n].configured()]
    if not ready:
        write_json(path, ledger)
        log("social: no platform has credentials set; the thread is composed and saved, nothing posted")
        return ledger
    if ledger.get("mode", "review") == "review" and not approved(ledger, ready):
        write_json(path, ledger)
        if not ledger.get("review", {}).get("skipped"):
            wait = auto_approve_minutes()
            log(f"social: waiting for the {APPROVE_LABEL} label on issue #{ledger.get('review', {}).get('issue')}"
                + (f" (approved automatically {wait} minutes after it opened, unless held)" if wait else ""))
        return ledger
    for n in ready:
        state = ledger.get("platforms", {}).get(n, {})
        if state.get("status") == "posted":
            continue
        post_thread(PLATFORMS[n](), ledger)
    if all(ledger["platforms"].get(n, {}).get("status") == "posted" for n in ready):
        try:
            close_review(ledger)
        except (HttpError, OSError) as e:
            log(f"social: could not close the review issue: {e}")
    write_json(path, ledger)
    for w in warnings:
        log(f"social: WARNING {w}")
    return ledger
