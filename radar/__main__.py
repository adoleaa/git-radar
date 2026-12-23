"""Command line: python -m radar <collect|score|publish|newsletter [daily|weekly]|social|metrics|indexnow|health|providers [--ping]|backfill [--rebuild]|promoted|all>."""

import sys

from radar import backfill, collect, indexnow, metrics, newsletter, promoted, publish, score, social
from radar.agents import llm
from radar.common import DATA, config, log, read_json, today, write_json


def health() -> dict:
    entries = list((DATA / "entries").glob("*.json"))
    pub = read_json(DATA / "health" / "latest-publish.json", {}) or {}
    spend = read_json(DATA / "health" / f"spend-{today()}.json", {}) or {}
    directory = read_json(DATA / "health" / "directory.json", {}) or {}
    skipped = (read_json(DATA / "candidates" / "latest.json", {}) or {}).get("skipped") or []
    # The publish report can be days old: the backfill and collect jobs also write this file,
    # and stamping today's date on yesterday's numbers is how a dead pipeline looks healthy.
    # Figures from the daily edition are reported only when they are actually from today.
    fresh = pub.get("date") == today()
    h = {
        "date": today(),
        "last_publish": pub.get("date"),
        "publish_is_today": fresh,
        "entries_total": len(entries),
        "published_today": int(pub.get("published_total", len(pub.get("published", [])))) if fresh else 0,
        "rejected_today": len(pub.get("rejected", [])) if fresh else 0,
        "errors_today": len(pub.get("errors", [])) if fresh else 0,
        "stopped": pub.get("stopped") if fresh else None,
        "filtered_as_suspicious": len(skipped),
        "filtered_as_batches": sum(1 for x in skipped if "bought stars" in (x.get("reason") or "")),
        "spend_usd_today": spend.get("usd", 0.0),
        "budget_usd": config()["agents"]["max_daily_usd"],
        "directory_total": directory.get("total", 0),
        "directory_target": config()["directory"]["target_entries"],
        "directory_complete": bool(directory.get("complete")),
        "directory_window_from": directory.get("window_from"),
    }
    write_json(DATA / "health" / "latest.json", h)
    log(f"health: {h}")
    return h


def providers(ping: bool) -> int:
    """Show which providers each role will use, and optionally test each with one tiny call."""
    cfg = config()["agents"]
    ok = True
    probe = {"name": "ping", "description": "Reply with ok=true.", "input_schema": {
        "type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}}
    for role in ("editor", "checker"):
        print(f"{role}:")
        for c in cfg[role]["chain"]:
            name = c["provider"]
            label = cfg["providers"].get(name, {}).get("label", name)
            if not llm.configured(name):
                print(f"  - {label} / {c['model']}: not configured (skipped)")
                continue
            if not ping:
                print(f"  - {label} / {c['model']}: configured")
                continue
            try:
                llm._try(c, "You answer with the tool only.", "Call the ping tool with ok=true.", probe, 50)
                print(f"  - {label} / {c['model']}: OK")
            except Exception as e:  # report and keep testing the rest
                ok = False
                # The body is where the reason lives: an unknown model, a bad argument, a
                # quota. Without it this check only says something is wrong, not what.
                body = getattr(e, "body", "") or ""
                detail = f"{str(e)[:120]}{' said: ' + body[:300] if body else ''}"
                print(f"  - {label} / {c['model']}: FAILED ({detail})")
        if not llm.chain_for(role):
            ok = False
            print("  no provider configured for this role")
    return 0 if ok else 1


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "all"
    if cmd == "collect":
        collect.run()
    elif cmd == "score":
        score.run()
    elif cmd == "publish":
        publish.run()
        health()
    elif cmd == "newsletter":
        issue = newsletter.run(argv[2] if len(argv) > 2 else "auto")
        if str(issue.get("result", "")).startswith("not sent"):
            return 1  # the archive is saved either way; a non-zero exit is how GitHub tells you
    elif cmd == "social":
        out = social.run()
        failed = [k for k, v in (out.get("platforms") or {}).items() if str(v.get("status", "")).startswith("failed")]
        if failed:
            return 1  # the ledger is saved and the next run resumes; a red run is how GitHub tells you
    elif cmd == "indexnow":
        indexnow.run()  # never fails the deploy
    elif cmd == "metrics":
        metrics.run()  # never fails the job: a missing number is recorded, not fatal
    elif cmd == "health":
        health()
    elif cmd == "providers":
        return providers("--ping" in argv)
    elif cmd == "backfill":
        backfill.run("--rebuild" in argv)
    elif cmd == "promoted":
        promoted.run()
        health()
    elif cmd == "all":
        collect.run()
        score.run()
        publish.run()
        health()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
