"""A dropped schedule is retried later the same day, so a repeat run must be harmless.

GitHub treats a scheduled workflow as best effort and never retries one it drops, which is
why the daily edition and the newsletter each fire three times a day. These tests cover the
other half of that arrangement: that running twice does not publish a second batch, does not
mail a second issue, and does not report a stale run as today's.
"""

import json

import pytest

from radar import __main__ as cli
from radar import common, newsletter, publish, score
from radar.agents import llm


@pytest.fixture
def data(tmp_path, monkeypatch):
    for mod in (common, score, publish, llm, newsletter, cli):
        monkeypatch.setattr(mod, "DATA", tmp_path, raising=False)
    monkeypatch.setattr(newsletter, "NL", tmp_path / "newsletter", raising=False)
    monkeypatch.setenv("RADAR_TODAY", "2026-12-20")
    for d in ("entries", "days", "rejected", "health", "snapshots", "candidates", "newsletter"):
        (tmp_path / d).mkdir()
    (tmp_path / "newsletter" / "issues").mkdir()
    yield tmp_path
    llm.set_fake(None)


def write_report(data, **kw):
    (data / "health" / "latest-publish.json").write_text(json.dumps({"date": "2026-12-20", **kw}))


# --- the daily edition -----------------------------------------------------------------

def test_a_second_run_counts_what_the_first_one_published(data):
    write_report(data, published=[{"id": "a/one"}, {"id": "b/two"}], published_total=2)
    assert publish.published_count("2026-12-20") == 2


def test_yesterdays_report_does_not_count_against_today(data):
    (data / "health" / "latest-publish.json").write_text(json.dumps({"date": "2026-12-19", "published_total": 5}))
    assert publish.published_count("2026-12-20") == 0


def test_a_repeat_run_on_a_finished_day_does_nothing(data):
    limit = publish.config()["agents"]["max_new_entries_per_day"]
    write_report(data, published=[], published_total=limit)
    out = publish.run()
    assert "already published" in out["skipped"]
    assert out["published"] == []


def test_the_skipped_run_leaves_the_real_report_alone(data):
    limit = publish.config()["agents"]["max_new_entries_per_day"]
    write_report(data, published=[{"id": "a/one"}], published_total=limit, stopped="ran out of quota")
    publish.run()
    kept = json.loads((data / "health" / "latest-publish.json").read_text())
    assert kept["stopped"] == "ran out of quota", "a no-op run must not erase the record of the real one"
    assert kept["published"] == [{"id": "a/one"}]


def test_a_run_that_stopped_early_is_allowed_to_finish_later(data):
    limit = publish.config()["agents"]["max_new_entries_per_day"]
    write_report(data, published=[{"id": "a/one"}], published_total=1, stopped="3 failures in a row")
    assert publish.published_count("2026-12-20") == 1 < limit
    out = publish.run()
    # It gets past the guard; with no providers configured it stops for that reason instead.
    assert "skipped" not in out


# --- the newsletter --------------------------------------------------------------------

def test_an_issue_that_already_went_out_is_not_sent_again(data, monkeypatch):
    (data / "newsletter" / "issues" / "2026-12-20-daily.json").write_text(
        json.dumps({"subject": "x", "body": "y", "ids": [], "result": "sent to Buttondown with status draft"}))
    sent = []
    monkeypatch.setattr(newsletter, "send", lambda i: sent.append(i) or "sent to Buttondown with status draft")
    out = newsletter.run("daily")
    assert "already gone out" in out["skipped"]
    assert sent == [], "no second issue reaches Buttondown"


def test_an_issue_that_failed_to_send_is_tried_again(data, monkeypatch):
    (data / "newsletter" / "issues" / "2026-12-20-daily.json").write_text(
        json.dumps({"subject": "x", "body": "y", "ids": [], "result": "not sent: HTTP 500"}))
    monkeypatch.setattr(newsletter, "all_entries", lambda: [])
    out = newsletter.run("daily")
    # It gets past the guard and stops on there being too few entries, not on the archive.
    assert out.get("skipped") is True


def test_the_outcome_is_archived_with_the_issue(data, monkeypatch):
    entries = [{"id": f"a/{i}", "title": f"P{i}", "owner": "a", "name": str(i), "summary": "s", "stars": 10,
                "stars_7d": 1, "language": "Python", "why_trending": "", "install_command": "",
                "first_seen": "2026-12-20", "score": 50.0} for i in range(4)]
    monkeypatch.setattr(newsletter, "all_entries", lambda: entries)
    monkeypatch.setattr(newsletter, "send", lambda i: "not sent: BUTTONDOWN_API_KEY not set")
    newsletter.run("daily")
    saved = json.loads((data / "newsletter" / "issues" / "2026-12-20-daily.json").read_text())
    assert saved["result"] == "not sent: BUTTONDOWN_API_KEY not set", "the archive records what happened"


# --- the status report -----------------------------------------------------------------

def test_a_stale_publish_report_is_not_reported_as_todays(data):
    (data / "health" / "latest-publish.json").write_text(json.dumps(
        {"date": "2026-12-19", "published": [1, 2, 3, 4, 5], "rejected": [1], "errors": [1],
         "stopped": "ran out of quota yesterday"}))
    h = cli.health()
    assert h["last_publish"] == "2026-12-19"
    assert h["publish_is_today"] is False
    assert h["published_today"] == 0, "yesterday's five are not today's five"
    assert h["stopped"] is None, "yesterday's failure is not reported as today's"


def test_todays_publish_report_is_reported_in_full(data):
    (data / "health" / "latest-publish.json").write_text(json.dumps(
        {"date": "2026-12-20", "published": [1, 2], "published_total": 4, "rejected": [1], "errors": [],
         "stopped": "ran out of quota"}))
    h = cli.health()
    assert h["publish_is_today"] is True
    assert h["published_today"] == 4, "the day's total, not just the last run's share"
    assert h["stopped"] == "ran out of quota"
