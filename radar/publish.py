"""Run the editor and fact-checker on today's candidates and publish the ones that pass."""

from __future__ import annotations

from typing import List

from radar.agents import editor, factcheck, llm
from radar.common import DATA, config, entry_path, log, read_json, today, write_json
from radar.score import history


def build_entry(c: dict, d: dict, day: str) -> dict:
    r = c["repo"]
    links = [{"source": s["source"], "title": s.get("title", ""), "url": s["link"]}
             for s in c["signals"] if s.get("link")]
    return {
        "id": c["id"],
        "url": r.get("html_url") or f"https://github.com/{c['id']}",
        "owner": c["id"].split("/")[0],
        "name": c["id"].split("/")[1],
        "owner_avatar": r.get("owner_avatar"),
        "title": d["title"],
        "description": r.get("description") or "",
        "summary": d["summary"],
        "why_trending": d["why_trending"],
        "highlights": d["highlights"],
        "category": d["category"],
        "tags": d["tags"],
        "language": r.get("language"),
        "license": r.get("license"),
        "topics": r.get("topics") or [],
        "homepage": r.get("homepage") or "",
        "install_command": d.get("install_command", ""),
        "alternatives": d.get("alternatives", []),
        "stars": c["stars"],
        "stars_7d": c["stars_7d"],
        "forks": r.get("forks_count") or 0,
        "created_at": r.get("created_at"),
        "pushed_at": r.get("pushed_at"),
        "sources": c["sources"],
        "discussions": links[:4],
        "score": c["score"],
        "first_seen": day,
        "last_updated": day,
        "stars_history": history(c["id"], 30, day),
    }


def report_path():
    """Resolved on each call, so it follows DATA rather than freezing it at import."""
    return DATA / "health" / "latest-publish.json"


def published_count(day: str) -> int:
    """How many entries today's runs have published so far, across all of them.

    A dropped schedule is retried later the same day, so a run has to know what earlier
    runs already did. Without this, the second run of the day would publish a whole second
    batch instead of finishing the first one.
    """
    prev = read_json(report_path(), {}) or {}
    if prev.get("date") != day:
        return 0
    return int(prev.get("published_total", len(prev.get("published") or [])))


def run() -> dict:
    cfg = config()
    day = today()
    report = {"date": day, "published": [], "rejected": [], "errors": [], "stopped": None}

    limit = cfg["agents"]["max_new_entries_per_day"]
    done_today = published_count(day)
    if done_today >= limit:
        # Today is finished. Say so and leave the real report in place rather than
        # overwriting it with an empty one.
        log(f"nothing to do: {done_today} of {limit} already published today")
        return {**report, "skipped": f"{done_today} of {limit} already published today", "published_total": done_today}

    if not llm.available():
        report["stopped"] = llm.missing_message()
        log(report["stopped"])
        write_json(report_path(), report)
        return report

    cands: List[dict] = (read_json(DATA / "candidates" / "latest.json", {}) or {}).get("candidates", [])
    # What is left of today's quota, so a retry finishes the batch instead of doubling it.
    remaining = limit - done_today
    streak = 0
    for c in cands:
        if len(report["published"]) >= remaining:
            break
        try:
            d = editor.draft(c)
            streak = 0
            if d.get("decision") != "publish":
                report["rejected"].append({"id": c["id"], "by": "editor", "reason": d.get("reject_reason", "no reason given")})
                continue
            why, d = factcheck.deterministic(d, c)
            if why:
                report["rejected"].append({"id": c["id"], "by": "checks", "reason": why})
                continue
            d["alternatives"] = factcheck.verify_alternatives(d.get("alternatives", []), c["id"])
            ok, problems = factcheck.review(d, c)
            if not ok:
                report["rejected"].append({"id": c["id"], "by": "fact-checker", "reason": "; ".join(problems)[:400]})
                continue
            entry = build_entry(c, d, day)
            entry["written_by"] = {"editor": llm.last_used.get("editor", ""), "checker": llm.last_used.get("checker", "")}
            write_json(entry_path(c["id"]), entry)
            report["published"].append({"id": c["id"], "score": c["score"]})
            log(f"published {c['id']}")
        except llm.LLMUnavailable as e:
            # One bad answer must not end the day, but repeated failures mean the providers are down or out of quota.
            report["errors"].append({"id": c["id"], "error": str(e)[:300]})
            log(f"no provider could answer for {c['id']}: {str(e)[:200]}")
            streak += 1
            if streak >= 3:
                report["stopped"] = f"3 failures in a row, stopping: {str(e)[:300]}"
                break
            continue
        except llm.BudgetExceeded as e:
            report["stopped"] = str(e)
            log(str(e))
            break
        except Exception as e:  # keep going; one bad repo must not stop the day
            report["errors"].append({"id": c["id"], "error": str(e)[:300]})
            log(f"error on {c['id']}: {e}")

    day_file = DATA / "days" / f"{day}.json"
    prev = read_json(day_file, []) or []
    ids = list(dict.fromkeys(prev + [p["id"] for p in report["published"]]))
    write_json(day_file, ids)
    if report["rejected"]:
        rej = read_json(DATA / "rejected" / f"{day}.json", []) or []
        write_json(DATA / "rejected" / f"{day}.json", rej + report["rejected"])
    report["spend_usd"] = llm.spent_today()
    prev_report = read_json(report_path(), {}) or {}
    report["published_total"] = done_today + len(report["published"])
    report["runs_today"] = int((prev_report.get("runs_today", 0) if prev_report.get("date") == day else 0)) + 1
    write_json(report_path(), report)
    log(f"published {len(report['published'])} ({report['published_total']} today), rejected {len(report['rejected'])}, errors {len(report['errors'])}, spend ${report['spend_usd']}")
    return report


if __name__ == "__main__":
    run()
