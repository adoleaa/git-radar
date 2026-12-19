"""Build the directory of projects launched in the last months, a batch at a time.

The daily pipeline only knows about today. This fills in the back catalogue: every
repository created inside the window that passed the spam filters, written up by the
same editor and fact-checker, ranked by the stars it has gained since launch.

It runs in batches so a free model quota is never blown in one go, and stops by itself
once the target is reached or the candidate pool is used up.
"""

from __future__ import annotations

from typing import Dict, List

from radar.agents import editor, factcheck, llm
from radar.collect import fetch_repo, slim_repo
from radar.common import DATA, config, days_ago, entry_path, log, read_json, today, write_json
from radar.publish import build_entry
from radar.score import is_suspicious, score_one
from radar.sources import backfill as source

POOL = DATA / "candidates" / "directory.json"
STATE = DATA / "health" / "directory.json"


def published_ids() -> set:
    return {p.stem.replace("__", "/", 1) for p in (DATA / "entries").glob("*.json")}


def refresh_pool(cfg: dict, base: str, force: bool = False) -> dict:
    """Search GitHub for the window's repos and cache them, scored and ranked by stars."""
    pool = read_json(POOL, {}) or {}
    age_ok = pool.get("built") and pool["built"] >= days_ago(cfg["directory"]["rebuild_after_days"], base)
    if pool.get("candidates") and age_ok and not force:
        return pool

    signals = source.collect(cfg, base)
    cands: List[dict] = []
    for s in signals:
        repo = slim_repo(s["repo"])
        if repo.get("fork") or repo.get("archived") or repo.get("disabled"):
            continue
        sig = [{k: v for k, v in s.items() if k != "repo"}]
        c = score_one(s["id"], repo, sig, base)
        c["launch_month"] = s["launch_month"]
        cands.append(c)
    cands.sort(key=lambda c: c["stars"], reverse=True)
    cands = cands[: cfg["directory"]["keep_candidates"]]  # plenty of headroom over the target, small in git
    pool = {"built": base, "window_from": source.months_back(base, cfg["directory"]["months"]),
            "candidates": cands}
    write_json(POOL, pool)
    log(f"directory pool: {len(cands)} candidates since {pool['window_from']}")
    return pool


def run(force_pool: bool = False) -> dict:
    cfg = config()
    d = cfg["directory"]
    base = today()
    report: Dict[str, object] = {"date": base, "added": [], "rejected": [], "errors": [], "stopped": None}

    state = read_json(STATE, {}) or {}
    handled = set(state.get("rejected", []))
    done = published_ids()

    pool = refresh_pool(cfg, base, force_pool)
    in_directory = [p.stem.replace("__", "/", 1) for p in (DATA / "entries").glob("*.json")
                    if (read_json(p, {}) or {}).get("kind") == "directory"]
    report["directory_total"] = len(in_directory)

    if len(in_directory) >= d["target_entries"]:
        report["stopped"] = f"directory is full ({len(in_directory)} of {d['target_entries']})"
        log(report["stopped"])
        write_json(STATE, {**state, "last_run": base, "total": len(in_directory), "complete": True})
        return report

    if not llm.available():
        report["stopped"] = llm.missing_message()
        log(report["stopped"])
        return report

    todo = [c for c in pool["candidates"] if c["id"] not in done and c["id"] not in handled]
    report["remaining"] = len(todo)
    streak = 0

    room = d["target_entries"] - len(in_directory)
    for c in todo[: d["per_run"]]:
        if len(report["added"]) >= room:
            break
        try:
            # The cached repo data is from the last pool build; refresh the numbers before writing.
            try:
                fresh = score_one(c["id"], fetch_repo(c["id"]), c["signals"], base)
                c = {**c, **fresh}
            except Exception as e:
                log(f"could not refresh {c['id']}: {e}")
            why = is_suspicious(c["repo"], c["signals"], c["stars_7d"], base)
            if why:
                report["rejected"].append({"id": c["id"], "by": "filters", "reason": why})
                handled.add(c["id"])
                continue

            draft = editor.draft(c, mode="directory")
            streak = 0
            if draft.get("decision") != "publish":
                report["rejected"].append({"id": c["id"], "by": "editor", "reason": draft.get("reject_reason", "no reason given")})
                handled.add(c["id"])
                continue
            problem, draft = factcheck.deterministic(draft, c)
            if problem:
                report["rejected"].append({"id": c["id"], "by": "checks", "reason": problem})
                handled.add(c["id"])
                continue
            draft["alternatives"] = factcheck.verify_alternatives(draft.get("alternatives", []), c["id"])
            ok, problems = factcheck.review(draft, c)
            if not ok:
                report["rejected"].append({"id": c["id"], "by": "fact-checker", "reason": "; ".join(problems)[:400]})
                handled.add(c["id"])
                continue

            entry = build_entry(c, draft, base)
            entry["kind"] = "directory"
            entry["launch_month"] = c["launch_month"]
            entry["written_by"] = {"editor": llm.last_used.get("editor", ""), "checker": llm.last_used.get("checker", "")}
            write_json(entry_path(c["id"]), entry)
            report["added"].append({"id": c["id"], "stars": c["stars"]})
            log(f"directory: added {c['id']} ({c['stars']} stars)")
        except llm.BudgetExceeded as e:
            report["stopped"] = str(e)
            log(str(e))
            break
        except llm.LLMUnavailable as e:
            report["errors"].append({"id": c["id"], "error": str(e)[:300]})
            log(f"no provider could answer for {c['id']}: {str(e)[:200]}")
            streak += 1
            if streak >= 3:
                report["stopped"] = f"3 failures in a row, stopping: {str(e)[:300]}"
                break
            continue
        except Exception as e:  # one bad repo must not stop the batch
            report["errors"].append({"id": c["id"], "error": str(e)[:300]})
            log(f"error on {c['id']}: {e}")

    total = len(in_directory) + len(report["added"])
    write_json(STATE, {"last_run": base, "total": total, "target": d["target_entries"],
                       "remaining_candidates": max(0, len(todo) - d["per_run"]),
                       "window_from": pool.get("window_from"),
                       "complete": total >= d["target_entries"],
                       "rejected": sorted(handled)})
    report["directory_total"] = total
    write_json(DATA / "health" / "latest-backfill.json", report)
    log(f"directory: added {len(report['added'])}, rejected {len(report['rejected'])}, "
        f"errors {len(report['errors'])}, total {total} of {d['target_entries']}")
    return report


if __name__ == "__main__":
    run()
