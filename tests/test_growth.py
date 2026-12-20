"""Measurement for the growth plan: tagged links and daily audience numbers.

The rule both follow is the site's own: a number is shown only when it was read from its
source, and a link is tagged only when it points at our own pages.
"""

import json

import pytest

from radar import common, metrics, newsletter
from radar.common import HttpError, utm


@pytest.fixture
def data(tmp_path, monkeypatch):
    for mod in (common, metrics, newsletter):
        monkeypatch.setattr(mod, "DATA", tmp_path, raising=False)
    monkeypatch.setenv("RADAR_TODAY", "2026-12-20")
    monkeypatch.setattr(metrics, "READERS", dict(metrics.READERS))
    yield tmp_path


# --- utm -------------------------------------------------------------------------------

def test_own_links_are_tagged():
    url = utm("https://git-radar.com/repo/a/b", "bluesky", "social", "daily-2026-12-20")
    assert url == ("https://git-radar.com/repo/a/b?utm_source=bluesky&utm_medium=social"
                   "&utm_campaign=daily-2026-12-20")


def test_other_peoples_links_are_left_alone():
    for url in ("https://github.com/a/b", "https://git-radar.com.evil.example/x", "https://example.com"):
        assert utm(url, "newsletter", "email", "x") == url


def test_existing_query_and_fragment_survive():
    url = utm("https://git-radar.com/new?lang=rust#top", "newsletter", "email", "c")
    assert url == "https://git-radar.com/new?lang=rust&utm_source=newsletter&utm_medium=email&utm_campaign=c#top"


def test_a_link_that_is_already_tagged_keeps_its_tags():
    url = "https://git-radar.com/?utm_source=reddit&utm_medium=ad&utm_campaign=test"
    assert utm(url, "newsletter", "email", "c") == url


def test_newsletter_links_to_our_pages_are_tagged_and_github_links_are_not():
    e = {"id": "a/b", "owner": "a", "name": "b", "title": "B", "summary": "Does a thing.",
         "language": "Rust", "stars": 10}
    body = newsletter.render("daily", [e], "2026-12-20")["body"]
    assert "git-radar.com/repo/a/b?utm_source=newsletter&utm_medium=email&utm_campaign=daily-2026-12-20" in body
    assert "github.com/a/b?" not in body


# --- metrics ---------------------------------------------------------------------------

def test_a_row_is_written_per_day_and_a_rerun_replaces_it(data):
    metrics.READERS.clear()
    metrics.register("newsletter_subscribers", lambda: 41)
    metrics.run()
    metrics.register("newsletter_subscribers", lambda: 42)
    metrics.run()
    rows = json.loads((data / "metrics" / "daily.json").read_text())
    assert rows == [{"date": "2026-12-20", "newsletter_subscribers": 42}]


def test_a_failed_read_is_named_and_not_filled_in(data):
    metrics.READERS.clear()

    def broken():
        raise HttpError(503, "https://api.buttondown.com/v1/subscribers")

    metrics.register("newsletter_subscribers", broken)
    metrics.register("bluesky_followers", lambda: 7)
    row = metrics.run()
    assert row == {"date": "2026-12-20", "bluesky_followers": 7, "failed": ["newsletter_subscribers"]}


def test_a_channel_that_is_not_set_up_is_simply_absent(data, monkeypatch):
    monkeypatch.delenv("BUTTONDOWN_API_KEY", raising=False)
    assert metrics.buttondown_subscribers() is None
    assert metrics.run() == {"date": "2026-12-20"}


def test_buttondown_count_is_read_from_the_api(monkeypatch):
    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    seen = {}

    def fake(url, **kw):
        seen["url"], seen["auth"] = url, kw["headers"]["Authorization"]
        return {"count": 123, "results": []}

    monkeypatch.setattr(metrics, "http_json", fake)
    assert metrics.buttondown_subscribers() == 123
    assert seen == {"url": "https://api.buttondown.com/v1/subscribers?type=regular", "auth": "Token k"}


def test_older_days_are_kept_in_order(data):
    (data / "metrics").mkdir()
    (data / "metrics" / "daily.json").write_text(json.dumps([{"date": "2026-12-18", "x": 1}]))
    metrics.READERS.clear()
    metrics.run()
    rows = json.loads((data / "metrics" / "daily.json").read_text())
    assert [r["date"] for r in rows] == ["2026-12-18", "2026-12-20"]
