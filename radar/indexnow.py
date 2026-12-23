"""Tell Bing (and the other IndexNow engines) which pages changed, right after a deploy.

IndexNow is free and needs no account: the site proves ownership with a key file served
from its root (site/public/<key>.txt, the key itself is public by design). Bing's index
also feeds ChatGPT search and Copilot answers, so a new edition can be found within hours
instead of waiting for the next crawl.

Submitting a URL again is harmless, so this keeps no state: each deploy sends the home
page, the day listings, the latest edition and the repo pages in it. A failure is logged
and never fails the deploy.
"""

from __future__ import annotations

import json
import time
import urllib.parse

from radar.common import DATA, HttpError, config, http, log, read_json

ENDPOINT = "https://api.indexnow.org/indexnow"
SLEEP = time.sleep
# The site is published by Cloudflare's own build from the same push, which finishes a few
# minutes after this job. Submitting before the new pages are live would point the engines
# at 404s, so the run waits until the key file and the newest page answer.
WAIT_SECONDS = 15 * 60
STEP_SECONDS = 30


def latest_day() -> str:
    days = sorted(p.stem for p in (DATA / "days").glob("*.json"))
    return days[-1] if days else ""


def urls() -> list:
    site = config()["site"]["url"].rstrip("/")
    out = [f"{site}/", f"{site}/new/", f"{site}/directory/"]
    day = latest_day()
    if day:
        ids = read_json(DATA / "days" / f"{day}.json", []) or []
        live = [i for i in ids if "/" in i and (DATA / "entries" / f"{i.replace('/', '__', 1)}.json").exists()]
        if live:
            out.append(f"{site}/edition/{day}/")
            out += [f"{site}/repo/{i}/" for i in live]
    return out


def payload() -> dict:
    site = config()["site"]
    key = site.get("indexnow_key", "")
    host = urllib.parse.urlparse(site["url"]).netloc
    return {"host": host, "key": key, "keyLocation": f"{site['url'].rstrip('/')}/{key}.txt", "urlList": urls()}


def live(url: str) -> bool:
    try:
        http(url, retries=0, timeout=20)
        return True
    except (HttpError, OSError):
        return False


def wait_until_live(check: list) -> bool:
    waited = 0
    while True:
        if all(live(u) for u in check):
            return True
        if waited >= WAIT_SECONDS:
            return False
        SLEEP(STEP_SECONDS)
        waited += STEP_SECONDS


def run() -> str:
    body = payload()
    if not body["key"]:
        log("indexnow: no site.indexnow_key in config; nothing sent")
        return "skipped"
    newest = next((u for u in body["urlList"] if "/edition/" in u), body["urlList"][0])
    if not wait_until_live([body["keyLocation"], newest]):
        log(f"indexnow: {newest} or the key file was not live after {WAIT_SECONDS // 60} minutes; nothing sent")
        return "not live"
    try:
        http(ENDPOINT, method="POST", body=json.dumps(body).encode(),
             headers={"Content-Type": "application/json; charset=utf-8"}, retries=1)
    except (HttpError, OSError) as e:
        detail = f" said: {e.body[:300]}" if isinstance(e, HttpError) and e.body else ""
        log(f"indexnow: not accepted: {e}{detail}")
        return "failed"
    log(f"indexnow: submitted {len(body['urlList'])} URLs")
    return "sent"
