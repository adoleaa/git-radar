"""Command line: python -m radar <collect|score|publish|newsletter [daily|weekly]|health|all>."""

import sys

from radar import collect, newsletter, publish, score
from radar.common import DATA, config, log, read_json, today, write_json


def health() -> dict:
    entries = list((DATA / "entries").glob("*.json"))
    pub = read_json(DATA / "health" / "latest-publish.json", {}) or {}
    spend = read_json(DATA / "health" / f"spend-{today()}.json", {}) or {}
    h = {
        "date": today(),
        "entries_total": len(entries),
        "published_today": len(pub.get("published", [])),
        "rejected_today": len(pub.get("rejected", [])),
        "errors_today": len(pub.get("errors", [])),
        "stopped": pub.get("stopped"),
        "spend_usd_today": spend.get("usd", 0.0),
        "budget_usd": config()["agents"]["max_daily_usd"],
    }
    write_json(DATA / "health" / "latest.json", h)
    log(f"health: {h}")
    return h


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
        newsletter.run(argv[2] if len(argv) > 2 else "auto")
    elif cmd == "health":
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
