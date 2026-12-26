"""Offline tests for refreshing repo numbers in batches."""

import json
import re

import pytest

import radar.collect as collect
import radar.score as score


def node(full, stars=100):
    owner = full.split("/")[0]
    return {"nameWithOwner": full, "url": f"https://github.com/{full}", "description": "d", "stargazerCount": stars,
            "forkCount": 7, "createdAt": "2026-08-02T00:00:00Z", "pushedAt": "2026-12-18T00:00:00Z", "homepageUrl": "",
            "isFork": False, "isArchived": False, "isDisabled": False, "primaryLanguage": {"name": "Rust"},
            "licenseInfo": {"spdxId": "MIT"}, "defaultBranchRef": {"name": "main"}, "watchers": {"totalCount": 3},
            "issues": {"totalCount": 4}, "pullRequests": {"totalCount": 2},
            "repositoryTopics": {"nodes": [{"topic": {"name": "cli"}}]},
            "owner": {"__typename": "User", "login": owner, "avatarUrl": "a.png"}}


def github(monkeypatch, gone=(), failing=(), renamed=None, broken=False):
    """A fake GitHub. Returns the list of (kind, detail) requests it received."""
    calls = []

    def http_json(url, **kw):
        if url == collect.GRAPHQL_URL:
            q = json.loads(kw["body"])["query"]
            ids = [f"{o}/{n}" for o, n in re.findall(r'repository\(owner: "([^"]+)", name: "([^"]+)"\)', q)]
            calls.append(("batch", len(ids)))
            if broken:
                raise OSError("bad gateway")
            data, errors = {}, []
            for i, rid in enumerate(ids):
                if rid in gone or rid in failing:
                    data[f"r{i}"] = None
                    errors.append({"type": "NOT_FOUND" if rid in gone else "RESOURCE_LIMITS_EXCEEDED", "path": [f"r{i}"]})
                else:
                    data[f"r{i}"] = node((renamed or {}).get(rid, rid))
            return {"data": data, "errors": errors}
        rid = url.split("/repos/")[1]
        calls.append(("rest", rid))
        return {"full_name": rid, "stargazers_count": 55, "owner": {"login": "x"}}

    monkeypatch.setattr(collect, "http_json", http_json)
    return calls


def test_more_repos_than_the_old_cap_are_all_fetched(monkeypatch):
    calls = github(monkeypatch)
    ids = [f"o/r{i}" for i in range(1210)]
    assert set(collect.fetch_repos(ids)[0]) == set(ids)
    assert len(calls) == 25 and all(kind == "batch" for kind, _ in calls)


def test_batch_data_has_the_same_shape_as_a_single_fetch():
    slim = collect.slim_graphql(node("acme/rocket", 9000))
    assert set(slim) == set(collect.slim_repo({}))
    assert slim["stargazers_count"] == 9000 and slim["license"] == "MIT" and slim["topics"] == ["cli"]
    assert slim["open_issues_count"] == 6  # REST counts pull requests too


def test_a_deleted_repo_is_skipped_and_a_failed_one_is_retried_alone(monkeypatch):
    calls = github(monkeypatch, gone={"a/gone"}, failing={"a/slow"})
    out, missing = collect.fetch_repos(["a/ok", "a/gone", "a/slow"])
    assert set(out) == {"a/ok", "a/slow"} and missing == ["a/gone"]
    assert [c for c in calls if c[0] == "rest"] == [("rest", "a/slow")]


def test_a_broken_batch_falls_back_within_the_rest_limit(monkeypatch):
    calls = github(monkeypatch, broken=True)
    monkeypatch.setattr(collect, "MAX_REST_FALLBACK", 60)
    out, _ = collect.fetch_repos([f"o/r{i}" for i in range(100)])
    assert len(out) == 60 and sum(kind == "rest" for kind, _ in calls) == 60


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(collect, "DATA", tmp_path)
    monkeypatch.setenv("RADAR_TODAY", "2026-12-26")
    (tmp_path / "entries").mkdir()
    for name, day in (("new", "2026-12-26"), ("old", "2026-12-22"), ("mid", "2026-12-24")):
        (tmp_path / "entries" / f"acme__{name}.json").write_text(json.dumps({"id": f"acme/{name}", "last_updated": day}))
    return tmp_path


def test_the_longest_unrefreshed_come_first(site):
    assert collect.published_oldest_first() == ["acme/old", "acme/mid", "acme/new"]


def test_a_run_snapshots_every_published_repo_and_follows_renames(site, monkeypatch):
    github(monkeypatch, renamed={"hn/before": "hn/after", "acme/old": "acme/moved"})
    monkeypatch.setattr(collect, "gather", lambda cfg: [{"id": "hn/before", "source": "hackernews"}])
    pool = collect.run()
    snap = json.loads((site / "snapshots" / "2026-12-26.json").read_text())
    assert {"acme/old", "acme/mid", "acme/new", "acme/moved", "hn/after"} <= set(snap)
    assert "hn/after" in pool["signals"]


def test_a_project_gone_from_github_is_marked_once_and_cleared_if_it_returns(site, monkeypatch):
    monkeypatch.setattr(score, "DATA", site)
    entry = lambda: json.loads((site / "entries" / "acme__old.json").read_text())
    monkeypatch.setattr(collect, "gather", lambda cfg: [])

    github(monkeypatch, gone={"acme/old"})
    pool = collect.run()
    assert pool["gone"] == ["acme/old"]
    score.refresh_entries("2026-12-26", pool["gone"])
    score.refresh_entries("2026-12-27", pool["gone"])
    assert entry()["gone_since"] == "2026-12-26" and entry()["last_updated"] == "2026-12-22"
    assert "gone_since" not in json.loads((site / "entries" / "acme__new.json").read_text())

    github(monkeypatch)
    score.refresh_entries("2026-12-26", collect.run()["gone"])
    assert "gone_since" not in entry() and entry()["stars"] == 100
