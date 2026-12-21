"""Offline tests for the 6-month directory: search windows, batching, labelling and newsletter separation."""

import json

import pytest

import radar.agents.llm as llm
import radar.backfill as backfill
import radar.newsletter as newsletter
from radar.agents import editor
from radar.sources import backfill as source


def test_months_back_clamps_short_months():
    assert source.months_back("2026-12-19", 6) == "2026-06-19"
    assert source.months_back("2026-03-31", 6) == "2025-09-30"  # September has 30 days
    assert source.months_back("2027-01-15", 6) == "2026-07-15"


def test_windows_cover_the_whole_period_without_gaps():
    w = source.windows("2026-12-19", 6)
    assert w[0][1] == "2026-06-19" and w[-1][2] == "2026-12-19"
    assert [label for label, _, _ in w] == ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    for (_, _, end), (_, nxt_start, _) in zip(w, w[1:]):
        assert (int(nxt_start[8:]) == 1) and end < nxt_start  # months meet, never overlap


def test_search_queries_are_bounded_by_the_window(monkeypatch):
    seen = []
    monkeypatch.setattr(source.time, "sleep", lambda s: None)
    monkeypatch.setattr(source, "_search", lambda q, n: seen.append(q) or [])
    cfg = {"directory": {"months": 6, "min_stars": 400, "lang_min_stars": 150, "per_query": 100, "languages": ["Rust"]}}
    source.collect(cfg, "2026-12-19")
    assert len(seen) == 14  # 7 windows, each on its own and once per language
    assert all("fork:false archived:false" in q and q.startswith("created:") for q in seen)
    assert any('language:"Rust"' in q for q in seen)


@pytest.fixture
def repo():
    return {"full_name": "acme/rocket", "description": "A rocket engine for agents", "stargazers_count": 9000,
            "forks_count": 400, "open_issues_count": 20, "created_at": "2026-08-02T00:00:00Z",
            "pushed_at": "2026-12-18T00:00:00Z", "language": "Python", "license": {"spdx_id": "MIT"},
            "topics": ["agents"], "html_url": "https://github.com/acme/rocket", "homepage": "",
            "owner": {"login": "acme", "type": "Organization", "avatar_url": "a.png"},
            "fork": False, "archived": False, "disabled": False}


def draft_out():
    return {"decision": "publish", "title": "Rocket", "summary": "A rocket engine for AI agents.",
            "why_trending": "It drew a large following after launch for running agents in parallel.",
            "highlights": ["Runs agents in parallel"], "category": "ai-agents", "tags": ["agents"],
            "install_command": "pip install rocket", "alternatives": []}


@pytest.fixture
def wired(tmp_path, monkeypatch, repo):
    import radar.collect as collect
    import radar.common as common
    import radar.publish as publish
    import radar.score as score
    for mod in (backfill, common, publish, score, llm, newsletter):
        monkeypatch.setattr(mod, "DATA", tmp_path, raising=False)
    for sub in ("entries", "days", "health", "candidates", "snapshots", "rejected", "newsletter"):
        (tmp_path / sub).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(backfill, "POOL", tmp_path / "candidates" / "directory.json")
    monkeypatch.setattr(backfill, "STATE", tmp_path / "health" / "directory.json")
    monkeypatch.setenv("RADAR_TODAY", "2026-12-19")
    monkeypatch.setattr(source, "collect", lambda cfg, base="": [
        {"id": "acme/rocket", "source": "github-backfill", "launch_month": "2026-08", "query": "created 2026-08", "repo": repo}])
    monkeypatch.setattr(backfill, "fetch_repo", lambda rid: collect.slim_repo(repo))
    monkeypatch.setattr(editor, "fetch_readme", lambda rid, limit: "Install with `pip install rocket`")
    monkeypatch.setattr(backfill.factcheck, "verify_alternatives", lambda alts, rid: [])
    monkeypatch.setattr(backfill, "is_suspicious", lambda *a, **kw: None)
    return tmp_path


def run_with(fake, tmp_path):
    llm.set_fake(fake)
    try:
        return backfill.run()
    finally:
        llm.set_fake(None)


def test_backfill_writes_a_directory_entry(wired):
    seen = {}

    def fake(model, system, user, tool):
        seen[tool["name"]] = system
        return {"verdict": "pass", "problems": []} if tool["name"] == "verdict" else dict(draft_out())

    rep = run_with(fake, wired)
    assert [a["id"] for a in rep["added"]] == ["acme/rocket"]
    e = json.loads((wired / "entries" / "acme__rocket.json").read_text())
    assert e["kind"] == "directory" and e["launch_month"] == "2026-08"
    assert e["stars"] == 9000  # from the API, not the model
    note = seen["write_entry"]
    assert "directory of projects launched" in note  # editor was told this is back catalogue
    assert "Never claim it is trending" in note and "gained a following" in note
    assert "directory of projects launched" not in seen["verdict"]
    state = json.loads((wired / "health" / "directory.json").read_text())
    assert state["total"] == 1 and state["complete"] is False
    assert not (wired / "days" / "2026-12-19.json").exists()  # never shown as published today


def test_rejected_repos_are_not_retried(wired):
    rep = run_with(lambda m, s, u, t: {"decision": "reject", "reject_reason": "piracy tool", "title": "", "summary": "",
                                       "why_trending": "", "category": "other", "tags": [], "install_command": ""}, wired)
    assert rep["added"] == [] and rep["rejected"][0]["by"] == "editor"
    state = json.loads((wired / "health" / "directory.json").read_text())
    assert state["rejected"] == ["acme/rocket"]
    rep2 = run_with(lambda m, s, u, t: pytest.fail("must not ask the model about a rejected repo again"), wired)
    assert rep2["added"] == [] and rep2.get("remaining") == 0


def test_batch_size_and_target_are_respected(wired, monkeypatch, repo):
    many = [{"id": f"acme/r{i}", "source": "github-backfill", "launch_month": "2026-08", "query": "q",
             "repo": {**repo, "full_name": f"acme/r{i}", "stargazers_count": 9000 - i}} for i in range(9)]
    monkeypatch.setattr(source, "collect", lambda cfg, base="": many)
    monkeypatch.setattr(backfill, "fetch_repo", lambda rid: {**__import__("radar.collect", fromlist=["x"]).slim_repo(repo), "full_name": rid})
    cfg = backfill.config()
    cfg["directory"] = {**cfg["directory"], "per_run": 3, "target_entries": 5}
    monkeypatch.setattr(backfill, "config", lambda: cfg)

    def fake(model, system, user, tool):
        return {"verdict": "pass", "problems": []} if tool["name"] == "verdict" else dict(draft_out())

    assert len(run_with(fake, wired)["added"]) == 3
    assert len(run_with(fake, wired)["added"]) == 2  # stops at the target, not at the batch size
    rep = run_with(fake, wired)
    assert rep["added"] == [] and "full" in rep["stopped"]


def test_directory_entries_stay_out_of_the_daily_newsletter():
    today = "2026-12-19"
    daily = {"id": "a/b", "first_seen": today, "score": 90, "title": "B"}
    direct = {"id": "c/d", "first_seen": today, "score": 95, "title": "D", "kind": "directory"}
    picks = newsletter.pick_daily([daily, direct], today, sent=[], n=5)
    assert [p["id"] for p in picks] == ["a/b"]


def test_a_failed_send_is_reported_not_raised(monkeypatch):
    from radar.common import HttpError
    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    monkeypatch.setenv("NEWSLETTER_STATUS", "draft")

    def boom(url, **kw):
        raise HttpError(400, url, '{"detail": "subject is required", "code": "invalid"}')

    monkeypatch.setattr(newsletter, "http", boom)
    out = newsletter.send({"subject": "s", "body": "b"})
    assert out.startswith("not sent") and "subject is required" in out


def test_send_is_skipped_without_a_key(monkeypatch):
    monkeypatch.delenv("BUTTONDOWN_API_KEY", raising=False)
    monkeypatch.setattr(newsletter, "http", lambda *a, **k: pytest.fail("must not call Buttondown without a key"))
    assert newsletter.send({"subject": "s", "body": "b"}) == "not sent: BUTTONDOWN_API_KEY not set"


def test_live_sending_needs_the_owners_confirmation(monkeypatch):
    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    monkeypatch.delenv("NEWSLETTER_STATUS", raising=False)
    monkeypatch.delenv("NEWSLETTER_LIVE", raising=False)
    monkeypatch.setattr(newsletter, "http", lambda *a, **k: pytest.fail("must not email subscribers unconfirmed"))
    out = newsletter.send({"subject": "s", "body": "b"})
    assert out.startswith("not sent") and "NEWSLETTER_LIVE" in out and "draft" in out


def test_draft_status_needs_no_confirmation_and_no_danger_header(monkeypatch):
    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    monkeypatch.setenv("NEWSLETTER_STATUS", "draft")
    seen = {}
    monkeypatch.setattr(newsletter, "http", lambda url, **kw: seen.update(kw) or b"{}")
    assert newsletter.send({"subject": "s", "body": "b"}) == "sent to Buttondown with status draft"
    assert "X-Buttondown-Live-Dangerously" not in seen["headers"]
    assert json.loads(seen["body"])["status"] == "draft"


def test_unknown_status_falls_back_to_draft_without_live_confirmation(monkeypatch):
    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    monkeypatch.setenv("NEWSLETTER_STATUS", "true")
    monkeypatch.delenv("NEWSLETTER_LIVE", raising=False)
    seen = {}
    monkeypatch.setattr(newsletter, "http", lambda url, **kw: seen.update(kw) or b"{}")
    assert newsletter.send({"subject": "s", "body": "b"}) == "sent to Buttondown with status draft"
    assert "X-Buttondown-Live-Dangerously" not in seen["headers"]
    assert json.loads(seen["body"])["status"] == "draft"


def test_confirmed_live_send_carries_the_header(monkeypatch):
    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    monkeypatch.delenv("NEWSLETTER_STATUS", raising=False)
    monkeypatch.setenv("NEWSLETTER_LIVE", "true")
    seen = {}
    monkeypatch.setattr(newsletter, "http", lambda url, **kw: seen.update(kw) or b"{}")
    assert "sent" in newsletter.send({"subject": "s", "body": "b"})
    assert seen["headers"]["X-Buttondown-Live-Dangerously"] == "true"
    assert json.loads(seen["body"])["status"] == "about_to_send"


def test_intro_counts_the_actual_picks(monkeypatch):
    picks = [{"title": f"P{i}", "id": f"a/p{i}", "owner": "a", "name": f"p{i}", "summary": "s",
              "stars": 10, "stars_7d": 1, "language": "Python", "why_trending": "", "install_command": ""}
             for i in range(4)]
    issue = newsletter.render("daily", picks, "2026-12-19")
    assert issue["body"].startswith("Four open-source projects")
    assert "and 3 more" in issue["subject"]
    assert newsletter.render("daily", picks[:1], "2026-12-19")["body"].startswith("One open-source project ")


def test_an_issue_that_never_sent_leaves_its_repos_eligible(tmp_path, monkeypatch):
    monkeypatch.setattr(newsletter, "NL", tmp_path)
    monkeypatch.setattr(newsletter, "DATA", tmp_path)
    (tmp_path / "entries").mkdir()
    for i in range(4):
        (tmp_path / "entries" / f"a__p{i}.json").write_text(json.dumps(
            {"id": f"a/p{i}", "owner": "a", "name": f"p{i}", "title": f"P{i}", "summary": "s", "stars": 10,
             "stars_7d": 1, "language": "Python", "why_trending": "", "install_command": "",
             "first_seen": "2026-12-19", "last_updated": "2026-12-19", "score": 50 - i}))
    monkeypatch.setenv("RADAR_TODAY", "2026-12-19")
    monkeypatch.delenv("BUTTONDOWN_API_KEY", raising=False)
    out = newsletter.run("daily")
    assert out["result"].startswith("not sent")
    assert not (tmp_path / "sent.json").exists()  # nothing recorded, so they go in the next issue

    monkeypatch.setenv("BUTTONDOWN_API_KEY", "k")
    monkeypatch.setenv("NEWSLETTER_STATUS", "draft")
    monkeypatch.setattr(newsletter, "http", lambda url, **kw: b"{}")
    out2 = newsletter.run("daily")
    assert out2["result"].startswith("sent")
    assert len(json.loads((tmp_path / "sent.json").read_text())["ids"]) == 4


def test_equal_scores_break_on_stars_so_issues_are_reproducible():
    base = {"first_seen": "2026-12-19", "score": 82.0, "kind": "daily"}
    a = {**base, "id": "a/small", "stars": 925}
    b = {**base, "id": "b/big", "stars": 3899}
    assert [e["id"] for e in newsletter.pick_daily([a, b], "2026-12-19", [], 2)] == ["b/big", "a/small"]
    assert [e["id"] for e in newsletter.pick_daily([b, a], "2026-12-19", [], 2)] == ["b/big", "a/small"]


# --- paid placements: repo-only, GitHub-sourced, fail closed ---------------------------

PROMO = {"sponsor": "Acme Inc", "repo": "acme/devtools", "pitch": "A faster way to ship.",
         "starts": "2026-12-01", "ends": "2027-01-01"}
REPO_DATA = {"acme/devtools": {"id": "acme/devtools", "stars": 4210, "description": "Build tools.",
                               "url": "https://github.com/acme/devtools", "blocked": None}}


def _promo(monkeypatch, promos, data=REPO_DATA):
    cfg = newsletter.config()
    monkeypatch.setattr(newsletter, "config", lambda: {**cfg, "promoted": promos})
    monkeypatch.setattr(newsletter, "read_json", lambda p, d=None: data if "promoted" in str(p) else d)


def test_a_sponsored_repo_appears_with_its_real_star_count(monkeypatch):
    _promo(monkeypatch, [PROMO])
    body = "\n".join(newsletter.promo_lines("2026-12-24"))
    assert "**SPONSORED** · paid placement by Acme Inc" in body
    assert "github.com/acme/devtools" in body
    assert "4,210" in body, "the star count comes from GitHub, not from the sponsor"
    assert "A faster way to ship." in body


def test_a_placement_with_no_github_data_yet_shows_nothing(monkeypatch):
    _promo(monkeypatch, [PROMO], data={})
    assert newsletter.promo_lines("2026-12-24") == []


def test_a_blocked_repo_cannot_buy_its_way_in(monkeypatch):
    _promo(monkeypatch, [PROMO], data={"acme/devtools": {"id": "acme/devtools", "blocked": "spam keywords"}})
    assert newsletter.promo_lines("2026-12-24") == []


def test_free_text_placements_are_no_longer_accepted(monkeypatch):
    _promo(monkeypatch, [{"sponsor": "Acme", "title": "Acme", "summary": "x", "url": "https://acme.dev",
                          "starts": "2026-12-01", "ends": "2027-01-01"}])
    assert newsletter.active_promotions("2026-12-24") == [], "a placement must name a repo"


def test_an_over_long_pitch_is_refused(monkeypatch):
    _promo(monkeypatch, [{**PROMO, "pitch": "x" * 201}])
    assert newsletter.active_promotions("2026-12-24") == []


def test_a_site_only_placement_stays_out_of_the_newsletter(monkeypatch):
    _promo(monkeypatch, [{**PROMO, "placements": ["site"]}])
    assert newsletter.promo_lines("2026-12-24") == []


def test_a_placement_outside_its_window_does_not_run(monkeypatch):
    _promo(monkeypatch, [PROMO])
    assert newsletter.active_promotions("2027-01-02") == []
    assert newsletter.active_promotions("2026-11-30") == []


def test_the_sponsored_block_sits_after_the_projects(monkeypatch):
    _promo(monkeypatch, [PROMO])
    picks = [{"title": "P", "id": "a/p", "owner": "a", "name": "p", "summary": "s", "stars": 10,
              "stars_7d": 1, "language": "Python", "why_trending": "", "install_command": ""}]
    body = newsletter.render("daily", picks, "2026-12-24")["body"]
    assert body.index("P") < body.index("**SPONSORED**")
    assert body.index("**SPONSORED**") < body.index("Browse everything at")


def test_spam_and_lures_are_blocked_from_a_paid_slot():
    from radar import promoted as pr
    assert pr.blocked_reason({"full_name": "x/claimer", "description": "Claim your airdrop", "topics": []})
    assert pr.blocked_reason({"full_name": "x/keygen", "description": "", "topics": []})
    assert pr.blocked_reason({"full_name": "x/tool", "description": "d", "topics": [], "archived": True})
    assert pr.blocked_reason({"full_name": "x/t", "description": "d", "topics": []}) is None


def test_a_popular_repo_with_few_forks_is_still_allowed_to_buy_a_slot():
    from radar import promoted as pr
    # The fake-star heuristics judge whether something is trending. A paid slot makes no
    # such claim, so a real company project must not be refused by them.
    assert pr.blocked_reason({"full_name": "corp/sdk", "description": "Official SDK.", "topics": [],
                              "stargazers_count": 40000, "forks_count": 3}) is None


def test_only_placements_in_or_near_their_window_are_fetched():
    from radar import promoted as pr
    ps = [{**PROMO, "starts": "2026-12-01", "ends": "2026-12-31"},
          {**PROMO, "repo": "b/later", "starts": "2027-06-01", "ends": "2027-06-30"},
          {**PROMO, "repo": "c/past", "starts": "2026-01-01", "ends": "2026-02-01"},
          {**PROMO, "repo": "not-a-repo", "starts": "2026-12-01", "ends": "2026-12-31"}]
    assert pr.due(ps, "2026-12-20") == ["acme/devtools"]
    assert pr.due(ps, "2027-05-28") == ["b/later"], "a slot is fetched before its first morning"
