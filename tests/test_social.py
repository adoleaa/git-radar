"""The daily social thread: what it may say, and that repeat runs never post twice."""

import datetime as dt
import json

import pytest

from radar import common, social
from radar.common import HttpError


@pytest.fixture
def data(tmp_path, monkeypatch):
    for mod in (common, social):
        monkeypatch.setattr(mod, "DATA", tmp_path, raising=False)
    monkeypatch.setenv("RADAR_TODAY", "2026-12-20")
    for k in ("BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD", "THREADS_ACCESS_TOKEN", "THREADS_TOKEN_ISSUED",
              "MASTODON_INSTANCE", "MASTODON_ACCESS_TOKEN", "GITHUB_TOKEN", "GH_TOKEN", "GITHUB_REPOSITORY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(social, "SLEEP", lambda s: None)
    (tmp_path / "entries").mkdir()
    (tmp_path / "days").mkdir()
    ids = []
    for i, (lang, kind) in enumerate([("Rust", None), ("Python", None), (None, "directory"), ("Go", None), ("C", None)]):
        e = {"id": f"o{i}/r{i}", "owner": f"o{i}", "name": f"r{i}", "title": f"r{i}", "language": lang,
             "summary": f"A tool number {i} that does one specific thing.", "stars": 5000, "stars_7d": 900}
        if kind:
            e["kind"] = kind
        (tmp_path / "entries" / f"o{i}__r{i}.json").write_text(json.dumps(e))
        ids.append(e["id"])
    (tmp_path / "days" / "2026-12-20.json").write_text(json.dumps(ids))
    yield tmp_path


def ledger(data):
    return json.loads((data / "social" / "2026-12-20.json").read_text())


class Fake:
    """Records every post; can be told to fail at one."""
    def __init__(self, name, fail_at=None):
        self.name, self.fail_at, self.sent = name, fail_at, []

    def post(self, post, day, i, reply):
        if i == self.fail_at:
            raise HttpError(502, "https://example.test")
        self.sent.append((i, social.plain(post, self.name), reply))
        return {"id": f"{self.name}-{i}", "reply": {"id": f"{self.name}-{i}"}}


# --- what a thread may say ---------------------------------------------------------------

def test_picks_follow_the_edition_and_skip_directory_and_paid(data, monkeypatch):
    cfg = social.config()
    cfg["promoted"] = [{"repo": "o1/r1", "starts": "2026-12-01", "ends": "2026-12-31"}]
    monkeypatch.setattr(social, "config", lambda: cfg)
    assert [e["id"] for e in social.pick("2026-12-20", 3)] == ["o0/r0", "o3/r3", "o4/r4"]


def test_posts_carry_no_figures_and_the_summary_word_for_word(data):
    entries = social.pick("2026-12-20", 3)
    posts = social.compose("2026-12-20", entries)
    assert len(posts) == 5, "opening post, three entries, closing note"
    for post in posts:
        text = social.plain(post, "mastodon")
        assert "5000" not in text and "900" not in text and "★" not in text
    assert entries[0]["summary"] in social.plain(posts[1], "mastodon")
    assert "written by an AI model" in social.plain(posts[-1], "mastodon")


def test_links_are_tagged_per_platform(data):
    posts = social.compose("2026-12-20", social.pick("2026-12-20", 2))
    assert "utm_source=bluesky&utm_medium=social&utm_campaign=daily-2026-12-20" in social.plain(posts[1], "bluesky")
    assert "utm_source=mastodon" in social.plain(posts[1], "mastodon")
    assert social.PLATFORM not in social.plain(posts[1], "threads")


def test_a_long_summary_is_cut_at_a_word_and_never_reworded(data, monkeypatch):
    words = "fast " * 120
    post = ["1/3 a/b · Rust", "\n\n", words.strip(), "\n\n", social.Link("git-radar.com/repo/a/b", "https://git-radar.com/repo/a/b")]
    out = social.fit(post, "bluesky")
    assert social.length(out, "bluesky") <= 300
    assert out[2].endswith("…") and set(out[2][:-1].split()) == {"fast"}


def test_bluesky_links_and_tags_use_byte_offsets(data):
    rec = social.bluesky_record(["Café ", social.Link("git-radar.com", "https://git-radar.com/?x=1"), " #opensource"], "d")
    text = rec["text"].encode("utf-8")
    link, tag = rec["facets"]
    assert text[link["index"]["byteStart"]:link["index"]["byteEnd"]] == b"git-radar.com"
    assert text[tag["index"]["byteStart"]:tag["index"]["byteEnd"]] == b"#opensource"
    assert link["features"][0]["uri"] == "https://git-radar.com/?x=1"


# --- posting -----------------------------------------------------------------------------

def auto(monkeypatch):
    cfg = social.config()
    cfg["social"] = {**cfg.get("social", {}), "mode": "auto", "platforms": ["mastodon"]}
    monkeypatch.setattr(social, "config", lambda: cfg)
    monkeypatch.setenv("MASTODON_INSTANCE", "example.social")
    monkeypatch.setenv("MASTODON_ACCESS_TOKEN", "t")


def test_without_credentials_the_thread_is_saved_and_nothing_posted(data):
    out = social.run()
    assert out["posts"] and "platforms" not in out
    assert ledger(data)["ids"] == ["o0/r0", "o1/r1", "o3/r3"]


def test_a_thread_is_posted_as_replies_and_a_rerun_posts_nothing(data, monkeypatch):
    auto(monkeypatch)
    fake = Fake("mastodon")
    factory = lambda: fake
    factory.configured = lambda: True
    monkeypatch.setitem(social.PLATFORMS, "mastodon", factory)
    social.run()
    assert [i for i, _, _ in fake.sent] == [0, 1, 2, 3, 4]
    assert fake.sent[0][2] is None and fake.sent[1][2] == {"id": "mastodon-0"}
    assert ledger(data)["platforms"]["mastodon"]["status"] == "posted"
    social.run()
    assert len(fake.sent) == 5, "a repeat run must not post again"


def test_a_broken_thread_resumes_after_the_last_post_that_went_out(data, monkeypatch):
    auto(monkeypatch)
    first = Fake("mastodon", fail_at=2)
    factory = lambda: first
    factory.configured = lambda: True
    monkeypatch.setitem(social.PLATFORMS, "mastodon", factory)
    social.run()
    assert ledger(data)["platforms"]["mastodon"]["status"].startswith("failed at post 3")
    second = Fake("mastodon")
    factory2 = lambda: second
    factory2.configured = lambda: True
    monkeypatch.setitem(social.PLATFORMS, "mastodon", factory2)
    social.run()
    assert [i for i, _, _ in second.sent] == [2, 3, 4]
    assert second.sent[0][2] == {"id": "mastodon-1"}, "it replies to the last post that went out"


def test_one_failing_platform_does_not_stop_another(data, monkeypatch):
    auto(monkeypatch)
    cfg = social.config()
    cfg["social"]["platforms"] = ["bluesky", "mastodon"]
    bad, good = Fake("bluesky", fail_at=0), Fake("mastodon")
    for name, f in (("bluesky", bad), ("mastodon", good)):
        factory = (lambda f=f: f)
        factory.configured = lambda: True
        monkeypatch.setitem(social.PLATFORMS, name, factory)
    social.run()
    assert len(good.sent) == 5
    assert ledger(data)["platforms"]["bluesky"]["status"].startswith("failed")


def test_too_few_entries_waits_for_a_later_run(data):
    (data / "days" / "2026-12-20.json").write_text(json.dumps(["o0/r0"]))
    assert social.run() == {"skipped": "not enough entries yet"}
    assert not (data / "social" / "2026-12-20.json").exists()


# --- review mode -------------------------------------------------------------------------

def review_setup(monkeypatch, labels, state="open", created_at=None):
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOSITORY", "adoleaa/git-radar")
    calls = []

    def gh(path, method="GET", payload=None):
        calls.append((method, path))
        if path == "/issues" and method == "POST":
            return {"number": 7}
        if path == "/issues/7" and method == "GET":
            return {"state": state, "labels": [{"name": n} for n in labels], "created_at": created_at}
        return {}

    monkeypatch.setattr(social, "_gh", gh)
    fake = Fake("mastodon")
    factory = lambda: fake
    factory.configured = lambda: True
    monkeypatch.setitem(social.PLATFORMS, "mastodon", factory)
    cfg = social.config()
    cfg["social"] = {**cfg.get("social", {}), "mode": "review", "platforms": ["mastodon"]}
    monkeypatch.setattr(social, "config", lambda: cfg)
    return calls, fake


def test_review_mode_opens_an_issue_and_posts_nothing(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL])
    social.run()
    assert ("POST", "/issues") in calls
    assert ledger(data)["review"]["issue"] == 7
    social.run()
    assert fake.sent == [], "no label, no post"


def test_the_approve_label_posts_the_thread_and_closes_the_issue(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL, social.APPROVE_LABEL])
    social.run()  # opens the issue
    social.run()  # sees the label
    assert len(fake.sent) == 5
    assert ("PATCH", "/issues/7") in calls


def test_review_mode_without_github_access_posts_nothing(data, monkeypatch):
    fake = Fake("mastodon")
    factory = lambda: fake
    factory.configured = lambda: True
    monkeypatch.setitem(social.PLATFORMS, "mastodon", factory)
    social.run()
    assert fake.sent == []


def test_threads_token_warning(data, monkeypatch):
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "t")
    monkeypatch.setenv("THREADS_TOKEN_ISSUED", "2026-10-26")
    assert social.Threads.token_days_left("2026-12-20") == 5
    social.run()
    assert "expires in 5 days" in ledger(data)["warnings"][0]


# --- the real clients, against a recorded HTTP layer -------------------------------------

def test_clients_send_what_each_api_expects(data, monkeypatch):
    sent = []

    def fake_http(url, method="GET", headers=None, body=None, timeout=30, retries=2):
        sent.append((url, method, body, retries))
        if url.endswith("createSession"):
            return b'{"did": "did:plc:x", "accessJwt": "jwt"}'
        if url.endswith("createRecord"):
            return b'{"uri": "at://p/1", "cid": "c1"}'
        return b'{"id": "99"}'

    monkeypatch.setattr(social, "http", fake_http)
    monkeypatch.setattr(social, "http_json", lambda url, **kw: {"status": "FINISHED"})
    monkeypatch.setenv("BLUESKY_HANDLE", "gitradar.bsky.social")
    monkeypatch.setenv("BLUESKY_APP_PASSWORD", "pw")
    monkeypatch.setenv("THREADS_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("MASTODON_INSTANCE", "fosstodon.org")
    monkeypatch.setenv("MASTODON_ACCESS_TOKEN", "mt")
    post = ["hello ", social.Link("git-radar.com", "https://git-radar.com/?utm_source=__platform__")]

    out = social.Bluesky().post(post, "2026-12-20", 0, None)
    assert out["reply"]["root"] == {"uri": "at://p/1", "cid": "c1"}
    social.Bluesky().post(post, "2026-12-20", 1, out["reply"])
    rec = json.loads(sent[-1][2])["record"]
    assert rec["reply"]["parent"]["uri"] == "at://p/1"

    social.Threads().post(post, "2026-12-20", 1, {"id": "5"})
    create = [s for s in sent if s[0].endswith("/me/threads")][0]
    assert b"reply_to_id=5" in create[2] and b"utm_source%3Dthreads" in create[2]

    social.Mastodon().post(post, "2026-12-20", 0, None)
    assert sent[-1][0] == "https://fosstodon.org/api/v1/statuses"
    assert b"visibility=public" in sent[-1][2]
    assert all(r == 0 for u, m, b, r in sent if m == "POST"), "posts are never retried blindly"


def test_closing_without_the_label_skips_the_day(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL], state="closed")
    social.run()
    social.run()
    assert fake.sent == [] and ledger(data)["review"]["skipped"] is True


def test_the_label_posts_even_after_the_issue_was_closed(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL], state="closed")
    social.run()
    social.run()  # closed, no label: skipped for now
    review_setup(monkeypatch, labels=[social.REVIEW_LABEL, social.APPROVE_LABEL], state="closed")
    fake2 = social.PLATFORMS["mastodon"]()
    social.run()
    assert len(fake2.sent) == 5
    assert "skipped" not in ledger(data)["review"]


def test_the_opening_post_links_to_the_dated_edition(data):
    posts = social.compose("2026-12-20", social.pick("2026-12-20", 2))
    assert "https://git-radar.com/edition/2026-12-20/?utm_source=threads" in social.plain(posts[0], "threads")
    assert "git-radar.com/edition/2026-12-20" in social.bluesky_record(posts[0], "x")["text"]


# --- automatic approval --------------------------------------------------------------------

def at(monkeypatch, iso):
    monkeypatch.setattr(social, "now", lambda: dt.datetime.fromisoformat(iso))


def test_an_unreviewed_issue_is_approved_by_the_bot_after_the_wait(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL], created_at="2026-12-27T14:45:00Z")
    at(monkeypatch, "2026-12-27T14:56:00+00:00")
    social.run()  # opens the issue
    social.run()  # 11 minutes on, nobody acted
    assert ("POST", "/issues/7/labels") in calls
    assert ("POST", "/issues/7/comments") in calls
    assert len(fake.sent) == 5
    review = ledger(data)["review"]
    assert review["approved"] is True and review["auto_approved"]


def test_within_the_wait_nothing_is_posted(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL], created_at="2026-12-27T14:45:00Z")
    at(monkeypatch, "2026-12-27T14:52:00+00:00")
    social.run()
    social.run()
    assert fake.sent == [] and ("POST", "/issues/7/labels") not in calls


def test_the_hold_label_stops_the_automatic_approval(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL, social.HOLD_LABEL],
                               created_at="2026-12-27T10:00:00Z")
    at(monkeypatch, "2026-12-27T23:00:00+00:00")
    social.run()
    social.run()
    assert fake.sent == [] and ("POST", "/issues/7/labels") not in calls


def test_a_closed_issue_is_never_approved_by_the_bot(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL], state="closed",
                               created_at="2026-12-27T10:00:00Z")
    at(monkeypatch, "2026-12-27T23:00:00+00:00")
    social.run()
    social.run()
    assert fake.sent == [] and ledger(data)["review"]["skipped"] is True


def test_zero_minutes_turns_automatic_approval_off(data, monkeypatch):
    calls, fake = review_setup(monkeypatch, labels=[social.REVIEW_LABEL], created_at="2026-12-27T10:00:00Z")
    cfg = social.config()
    cfg["social"]["auto_approve_minutes"] = 0
    at(monkeypatch, "2026-12-27T23:00:00+00:00")
    social.run()
    social.run()
    assert fake.sent == []


def test_opening_an_issue_tells_the_workflow_to_start_the_wait(data, monkeypatch, tmp_path):
    out = tmp_path / "out.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    review_setup(monkeypatch, labels=[social.REVIEW_LABEL])
    social.run()
    assert "review_opened=7" in out.read_text()
