"""Audience numbers, one row per day, so growth can be judged against a baseline.

Every figure is read from the service that holds it (Buttondown for subscribers, the social
platforms for followers) on the day of the run. Nothing is estimated: a source that cannot be
read today leaves its field out of today's row rather than carrying yesterday's number forward,
because a stale figure dressed as today's is how a stalled channel looks healthy.

A repeat run on the same day replaces that day's row, so the three daily schedules are harmless.
"""

from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional

from radar.common import DATA, HttpError, http_json, log, read_json, today, write_json
from radar.social import Bluesky, Mastodon

KEEP_DAYS = 730


def path():
    return DATA / "metrics" / "daily.json"


def buttondown_subscribers() -> Optional[int]:
    key = os.environ.get("BUTTONDOWN_API_KEY")
    if not key:
        return None
    # type=regular counts people who are subscribed now: not unsubscribed, not unconfirmed.
    out = http_json("https://api.buttondown.com/v1/subscribers?type=regular",
                    headers={"Authorization": f"Token {key}"})
    count = out.get("count") if isinstance(out, dict) else None
    return int(count) if isinstance(count, int) else None


# Each reader returns a number, or None when the channel is not set up. A reader that fails
# raises; collect() records the failure by name and keeps going with the others.
READERS: Dict[str, Callable[[], Optional[int]]] = {
    "newsletter_subscribers": buttondown_subscribers,
    "bluesky_followers": Bluesky.followers,
    "mastodon_followers": Mastodon.followers,
    # Threads follower counts need the extra threads_manage_insights permission, so they are
    # left out rather than shown as a daily failure.
}


def register(name: str, reader: Callable[[], Optional[int]]) -> None:
    READERS[name] = reader


def collect() -> dict:
    row: dict = {"date": today()}
    failed: List[str] = []
    for name, reader in READERS.items():
        try:
            value = reader()
        except (HttpError, OSError, ValueError) as e:
            failed.append(name)
            log(f"metrics: could not read {name}: {e}")
            continue
        if value is not None:
            row[name] = value
    if failed:
        row["failed"] = failed
    return row


def history() -> List[dict]:
    return read_json(path(), []) or []


def run() -> dict:
    row = collect()
    rows = [r for r in history() if r.get("date") != row["date"]] + [row]
    rows.sort(key=lambda r: r["date"])
    write_json(path(), rows[-KEEP_DAYS:])
    log(f"metrics: {row}")
    return row
