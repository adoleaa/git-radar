"""Offline tests for the provider layer: adapters, validation retry, fallbacks, budget and checker independence."""

import json

import pytest

import radar.agents.llm as llm
from radar.common import HttpError

TOOL = {"name": "verdict", "description": "d", "input_schema": {
    "type": "object",
    "properties": {"verdict": {"type": "string", "enum": ["pass", "fail"]}, "problems": {"type": "array", "items": {"type": "string"}, "maxItems": 2}},
    "required": ["verdict", "problems"]}}

ENV_KEYS = ["ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "GITHUB_MODELS_TOKEN",
            "OLLAMA_BASE_URL", "CUSTOM_LLM_BASE_URL", "CUSTOM_LLM_API_KEY"]


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    for k in ENV_KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(llm, "DATA", tmp_path)
    (tmp_path / "health").mkdir()
    monkeypatch.setattr(llm, "_fake", None)
    monkeypatch.setattr(llm, "_last_call", {})
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    llm.last_used.clear()


def chat(content, usage=None):
    return json.dumps({"choices": [{"message": {"content": content}}], "usage": usage or {"prompt_tokens": 10, "completion_tokens": 5}}).encode()


def test_validate_subset():
    assert llm.validate({"verdict": "pass", "problems": []}, TOOL["input_schema"]) == []
    errs = llm.validate({"verdict": "maybe", "problems": ["a", "b", "c"]}, TOOL["input_schema"])
    assert any("one of" in e for e in errs) and any("at most" in e for e in errs)
    assert llm.validate({"verdict": "pass"}, TOOL["input_schema"]) == ["$.problems: missing"]
    assert llm.validate(True, {"type": "integer"})


def test_parse_json_tolerates_fences_and_prose():
    assert llm.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json('Sure! {"a": 1} hope that helps') == {"a": 1}


def test_unconfigured_providers_are_skipped(monkeypatch):
    assert not llm.available()
    assert "set one of" in llm.missing_message()
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert llm.available()
    chain = llm.chain_for("editor")
    assert chain and {c["provider"] for c in chain} == {"gemini"}
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    assert [c["provider"] for c in llm.chain_for("editor")][0] == "ollama"


def test_openai_adapter_sends_schema_and_auth(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret")
    seen = {}

    def fake_http(url, **kw):
        seen.update(url=url, headers=kw["headers"], body=json.loads(kw["body"]))
        return chat('```json\n{"verdict": "pass", "problems": []}\n```')

    monkeypatch.setattr(llm, "http", fake_http)
    out = llm.call_tool("checker", "sys", "user", TOOL)
    assert out == {"verdict": "pass", "problems": []}
    assert seen["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert seen["headers"]["authorization"] == "Bearer secret"
    assert "JSON Schema" in seen["body"]["messages"][1]["content"]
    assert seen["body"]["response_format"] == {"type": "json_object"}


def test_invalid_output_is_retried_with_feedback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    calls = []

    def fake_http(url, **kw):
        calls.append(json.loads(kw["body"])["messages"][1]["content"])
        return chat('{"verdict": "maybe", "problems": []}' if len(calls) == 1 else '{"verdict": "fail", "problems": ["x"]}')

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("checker", "s", "u", TOOL)["verdict"] == "fail"
    assert len(calls) == 2 and "previous answer was invalid" in calls[1]


def test_falls_back_when_provider_errors(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    hosts = []

    def fake_http(url, **kw):
        hosts.append(url)
        if "generativelanguage" in url:
            raise HttpError(429, url, "quota")
        return chat('{"verdict": "pass", "problems": []}')

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("checker", "s", "u", TOOL)["verdict"] == "pass"
    assert llm.last_used["checker"].startswith("groq/")
    assert any("groq" in h for h in hosts)


def test_all_providers_failing_raises_unavailable(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(llm, "http", lambda url, **kw: (_ for _ in ()).throw(HttpError(500, url, "boom")))
    with pytest.raises(llm.LLMUnavailable):
        llm.call_tool("editor", "s", "u", TOOL)


def test_ollama_passes_schema_in_format(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://box:11434/")
    seen = {}

    def fake_http(url, **kw):
        seen.update(url=url, body=json.loads(kw["body"]))
        return json.dumps({"message": {"content": '{"verdict": "pass", "problems": []}'}, "prompt_eval_count": 7, "eval_count": 3}).encode()

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("editor", "s", "u", TOOL)["verdict"] == "pass"
    assert seen["url"] == "http://box:11434/api/chat"
    assert seen["body"]["format"] == TOOL["input_schema"] and seen["body"]["stream"] is False
    assert llm.last_used["editor"].startswith("ollama/")


def test_anthropic_uses_forced_tool_and_is_paid(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    seen = {}

    def fake_http(url, **kw):
        seen["body"] = json.loads(kw["body"])
        return json.dumps({"content": [{"type": "tool_use", "name": "verdict", "input": {"verdict": "pass", "problems": []}}],
                           "usage": {"input_tokens": 1_000_000, "output_tokens": 0}}).encode()

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("checker", "s", "u", TOOL)["verdict"] == "pass"
    assert seen["body"]["tool_choice"] == {"type": "tool", "name": "verdict"}
    assert llm.spent_today() == 1.0  # claude-haiku-5-5 input price from config


def test_free_providers_cost_nothing_and_ignore_budget(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setattr(llm, "http", lambda url, **kw: chat('{"verdict": "pass", "problems": []}', {"prompt_tokens": 9_000_000, "completion_tokens": 9_000_000}))
    for _ in range(3):
        llm.call_tool("checker", "s", "u", TOOL)
    assert llm.spent_today() == 0.0


def test_paid_budget_cap_stops_calls(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    llm.write_json(llm._spend_path(), {"usd": 999.0})
    monkeypatch.setattr(llm, "http", lambda *a, **k: pytest.fail("must not call the API over budget"))
    with pytest.raises(llm.BudgetExceeded):
        llm.call_tool("checker", "s", "u", TOOL)


def test_checker_avoids_the_editor_model(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    urls = []
    monkeypatch.setattr(llm, "http", lambda url, **kw: (urls.append(url), chat('{"verdict": "pass", "problems": []}'))[1])
    editor_model = llm.chain_for("checker")[0]
    avoid = f"{editor_model['provider']}/{editor_model['model']}"
    llm.call_tool("checker", "s", "u", TOOL, avoid=avoid)
    assert llm.last_used["checker"] != avoid
    # When it is the only option, it is still used rather than failing.
    monkeypatch.delenv("GROQ_API_KEY")
    monkeypatch.setattr(llm, "http", lambda url, **kw: chat('{"verdict": "pass", "problems": []}'))
    llm.call_tool("checker", "s", "u", TOOL, avoid="gemini/gemini-3-flash-preview")
    assert llm.last_used["checker"].startswith("gemini/")


def test_truncated_answer_is_retried_then_succeeds(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    n = {"i": 0}

    def fake_http(url, **kw):
        n["i"] += 1
        if n["i"] == 1:
            return json.dumps({"choices": [{"message": {"content": '{"verdict": "pa'}, "finish_reason": "length"}], "usage": {"prompt_tokens": 5, "completion_tokens": 4096}}).encode()
        return chat('{"verdict": "pass", "problems": []}')

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("checker", "s", "u", TOOL)["verdict"] == "pass" and n["i"] == 2


def test_unparseable_json_is_retried_and_then_falls_back(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GROQ_API_KEY", "k")

    def fake_http(url, **kw):
        return chat("sorry, I cannot do that") if "generativelanguage" in url else chat('{"verdict": "pass", "problems": []}')

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("checker", "s", "u", TOOL)["verdict"] == "pass"
    assert llm.last_used["checker"].startswith("groq/")


def test_reasoning_effort_and_token_floor_are_sent(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    seen = {}
    monkeypatch.setattr(llm, "http", lambda url, **kw: (seen.update(body=json.loads(kw["body"])), chat('{"verdict": "pass", "problems": []}'))[1])
    llm.call_tool("checker", "s", "u", TOOL, max_tokens=500)
    assert seen["body"]["reasoning_effort"] == "low" and seen["body"]["max_tokens"] >= 4096


def test_daily_quota_cools_down_until_reset_not_an_hour(monkeypatch):
    import time as _t
    # 10:00 UTC, so the next 08:00 UTC reset is 22 hours away.
    monkeypatch.setattr(llm.time, "gmtime", lambda *a: _t.struct_time((2026, 12, 19, 10, 0, 0, 5, 353, 0)))
    assert llm.seconds_to_quota_reset(0) == 22 * 3600
    assert llm._cooldown_for('{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}') == 22 * 3600
    assert llm._cooldown_for("too many requests, slow down") == llm.COOLDOWN_S
    assert llm.COOLDOWN_S <= 120  # a per-minute limit must not sideline a provider for the whole run


def test_retry_after_hint_is_honoured():
    assert llm._cooldown_for("Rate limit reached. Please try again in 20.5s.") == pytest.approx(22.5)
    assert llm._cooldown_for("try again in 500ms") == pytest.approx(2.5)
    assert llm._cooldown_for("try again in 3m") == pytest.approx(182)
    assert llm._cooldown_for("try again in 999m") == 900  # never longer than a quarter of an hour


def test_one_exhausted_model_does_not_sideline_the_providers_others(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    used = []

    def fake_http(url, **kw):
        model = json.loads(kw["body"])["model"]
        used.append(model)
        if model == "gemini-3.5-flash-lite":
            raise HttpError(429, url, '{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}')
        return chat('{"verdict": "pass", "problems": []}')

    monkeypatch.setattr(llm, "http", fake_http)
    assert llm.call_tool("checker", "s", "u", TOOL)["verdict"] == "pass"
    assert llm.last_used["checker"] == "gemini/gemini-3.1-flash-lite"
    llm.call_tool("checker", "s", "u", TOOL)
    assert used.count("gemini-3.5-flash-lite") == 1  # the spent model is skipped, its sibling still runs


def test_the_json_instruction_does_not_invite_a_tool_call():
    # The OpenAI-compatible path declares no tools, so a model that answers with a tool
    # call gets its own answer rejected by the provider. Describing the schema as a tool's
    # input was enough to make Groq's gpt-oss-120b do exactly that.
    text = llm._json_instructions({"name": "write_entry", "input_schema": {"type": "object"}})
    assert "tool call" in text, "the instruction must rule a tool call out"
    assert "`write_entry` tool" not in text, "do not tell the model there is a tool to call"


# --- what an entry may say, and what the checker is shown ------------------------------

def test_a_number_the_readme_states_is_allowed():
    from radar.agents import factcheck as fc
    readme = "Ships with 40 built-in languages and needs Python 3.11 or newer."
    assert fc.numbers_supported("Supports 40 languages.", [1200, 50], readme)
    assert not fc.numbers_supported("Supports 97 languages.", [1200, 50], readme)


def test_a_number_from_the_signal_data_is_still_allowed():
    from radar.agents import factcheck as fc
    assert fc.numbers_supported("It has 1,210 stars.", [1200], "")


def test_a_number_from_nowhere_is_refused():
    from radar.agents import factcheck as fc
    assert not fc.numbers_supported("Used by 5000 companies.", [1200], "a readme with no such claim")


def test_a_number_must_match_whole_not_as_a_substring():
    from radar.agents import factcheck as fc
    # "40" must not be satisfied by the "40" inside "1402" in the README.
    assert not fc.numbers_supported("Supports 40 languages.", [], "version 1402 of the spec")


def test_the_editor_is_told_not_to_quote_popularity_figures():
    from radar.agents import editor
    assert "popularity figure" in editor.SYSTEM
    assert "Do not state star counts or other numbers unless" not in editor.SYSTEM


def test_the_checker_is_given_the_same_signals_as_the_editor(monkeypatch):
    from radar.agents import factcheck as fc
    seen = {}

    def fake(role, system, user, tool, max_tokens=1200, avoid=None):
        seen["system"], seen["user"] = system, user
        return {"verdict": "pass", "problems": []}

    monkeypatch.setattr(fc, "call_tool", fake)
    candidate = {"id": "a/b", "stars": 1200, "stars_7d": 300, "age_days": 20,
                 "repo": {"description": "d", "license": "MIT"},
                 "signals": [{"source": "hackernews", "title": "Show HN: b", "points": 240, "comments": 31}]}
    d = {"title": "b", "summary": "s", "why_trending": "w", "highlights": ["h"], "category": "tools"}
    fc.review(d, candidate)
    assert "<SIGNALS>" in seen["user"]
    assert "stars_gained_last_7_days: 300" in seen["user"], "the checker can now verify a growth claim"
    assert "hacker_news" in seen["user"], "and a claim about where it was discussed"
    assert "SIGNALS block is not" in seen["system"], "it is told the signals are measured, not untrusted"


# --- batches of bought stars -----------------------------------------------------------

def _cand(rid, stars, fresh=None):
    return {"id": rid, "stars": stars, "stars_7d": stars if fresh is None else fresh, "score": 67.0}


def test_a_batch_of_look_alike_repos_is_dropped():
    from radar.score import star_clusters, DEFAULT_FILTERS
    # The shape of the real campaign: many repos, 71 or 72 stars each, all gained this week.
    batch = [_cand(f"burner{i}/id-validator", 71 + (i % 2)) for i in range(20)]
    out = star_clusters(batch, {"signals": {}}, DEFAULT_FILTERS)
    assert len(out) == 20
    assert "bought stars" in out["burner0/id-validator"]
    assert "71 to 72" in out["burner0/id-validator"]


def test_a_few_unrelated_new_repos_are_left_alone():
    from radar.score import star_clusters, DEFAULT_FILTERS
    spread = [_cand("a/one", 40), _cand("b/two", 71), _cand("c/three", 140), _cand("d/four", 900)]
    assert star_clusters(spread, {"signals": {}}, DEFAULT_FILTERS) == {}


def test_an_established_repo_is_not_judged_on_its_total():
    from radar.score import star_clusters, DEFAULT_FILTERS
    # Four mature projects can sit near each other by coincidence; what matters is whether
    # the stars all arrived at once.
    mature = [_cand(f"real{i}/project", 2000 + i, fresh=30) for i in range(6)]
    assert star_clusters(mature, {"signals": {}}, DEFAULT_FILTERS) == {}


def test_a_repo_people_actually_discussed_is_not_in_a_cluster():
    from radar.score import star_clusters, DEFAULT_FILTERS
    batch = [_cand(f"burner{i}/thing", 71) for i in range(6)]
    pool = {"signals": {"burner3/thing": [{"source": "hackernews"}]}}
    out = star_clusters(batch, pool, DEFAULT_FILTERS)
    assert "burner3/thing" not in out
    assert len(out) == 5


def test_the_cluster_needs_more_than_a_pair():
    from radar.score import star_clusters, DEFAULT_FILTERS
    assert star_clusters([_cand("a/x", 71), _cand("b/y", 72)], {"signals": {}}, DEFAULT_FILTERS) == {}
