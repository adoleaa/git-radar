"""IndexNow: the right pages are submitted, and a refusal never fails the deploy."""

import json

import pytest

from radar import common, indexnow
from radar.common import HttpError


@pytest.fixture
def data(tmp_path, monkeypatch):
    for mod in (common, indexnow):
        monkeypatch.setattr(mod, "DATA", tmp_path, raising=False)
    (tmp_path / "days").mkdir()
    (tmp_path / "entries").mkdir()
    (tmp_path / "days" / "2026-12-21.json").write_text(json.dumps(["old/one"]))
    (tmp_path / "days" / "2026-12-22.json").write_text(json.dumps(["a/b", "gone/repo"]))
    (tmp_path / "entries" / "a__b.json").write_text("{}")
    yield tmp_path


def test_the_latest_edition_and_its_live_repos_are_submitted(data):
    urls = indexnow.urls()
    assert "https://git-radar.com/edition/2026-12-22/" in urls
    assert "https://git-radar.com/repo/a/b/" in urls
    assert not any("gone/repo" in u or "old/one" in u for u in urls), "removed or older entries are not sent"


def test_the_key_file_named_in_the_payload_is_served_by_the_site():
    p = indexnow.payload()
    key = p["key"]
    assert p["host"] == "git-radar.com" and len(key) >= 8
    assert p["keyLocation"] == f"https://git-radar.com/{key}.txt"
    assert (common.ROOT / "site" / "public" / f"{key}.txt").read_text().strip() == key


def test_a_refusal_is_logged_not_raised(data, monkeypatch):
    monkeypatch.setattr(indexnow, "live", lambda url: True)

    def refuse(*a, **kw):
        raise HttpError(422, indexnow.ENDPOINT, "bad key")

    monkeypatch.setattr(indexnow, "http", refuse)
    assert indexnow.run() == "failed"


def test_a_good_submission(data, monkeypatch):
    monkeypatch.setattr(indexnow, "live", lambda url: True)
    sent = {}
    monkeypatch.setattr(indexnow, "http", lambda url, **kw: sent.update(url=url, body=json.loads(kw["body"])) or b"")
    assert indexnow.run() == "sent"
    assert sent["url"] == "https://api.indexnow.org/indexnow" and sent["body"]["urlList"]


def test_nothing_is_sent_until_the_new_pages_are_live(data, monkeypatch):
    checks = []
    monkeypatch.setattr(indexnow, "SLEEP", lambda s: None)
    monkeypatch.setattr(indexnow, "live", lambda url: checks.append(url) or len(checks) > 4)
    sent = []
    monkeypatch.setattr(indexnow, "http", lambda url, **kw: sent.append(url) or b"")
    assert indexnow.run() == "sent"
    assert any(u.endswith(".txt") for u in checks) and any("/edition/2026-12-22/" in u for u in checks)
    assert sent == [indexnow.ENDPOINT]


def test_a_site_that_never_goes_live_gets_no_submission(data, monkeypatch):
    monkeypatch.setattr(indexnow, "SLEEP", lambda s: None)
    monkeypatch.setattr(indexnow, "live", lambda url: False)
    monkeypatch.setattr(indexnow, "http", lambda url, **kw: pytest.fail("must not submit"))
    assert indexnow.run() == "not live"
