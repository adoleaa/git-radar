"""Fill data/entries for a local preview WITHOUT calling Claude.

Runs the real publish pipeline (checks, entry building, day files) with a stand-in
model that reuses each repo's own GitHub description. Use it only to preview the site;
the scheduled workflow replaces these entries' wording when it runs with a real key.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from radar import publish  # noqa: E402
from radar.agents import llm  # noqa: E402

CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
GUESS = [
    ("ai-agents", ("agent", "mcp", "claude", "codex", "copilot")),
    ("llm-infra", ("llm", "inference", "model", "gpu", "fine-tun")),
    ("ai-apps", ("voice", "image", "video", "chat", "assistant", "ai")),
    ("self-hosted", ("self-host", "server", "stream")),
    ("security", ("security", "vulnerab", "exploit", "identity")),
    ("systems", ("language", "compiler", "rust", "kernel", "esp32", "firmware")),
    ("science-robotics", ("robot", "sim", "physics", "weather")),
    ("dev-tools", ("cli", "editor", "package", "developer", "app store")),
]


def fake(model, system, user, tool):
    if tool["name"] == "verdict":
        return {"verdict": "pass", "problems": []}
    desc = re.search(r"^Description: (.*)$", user, re.M).group(1).strip()
    repo = re.search(r"^Repository: (.*)$", user, re.M).group(1).strip()
    topics = [t for t in re.search(r"^Topics: (.*)$", user, re.M).group(1).split(", ") if t]
    if not desc or CJK.search(desc) or len(desc) < 25:
        return {"decision": "reject", "reject_reason": "preview: no usable English description",
                "title": "", "summary": "", "why_trending": "", "category": "other", "tags": [], "install_command": ""}
    desc = EMOJI.sub("", desc).replace("\u2014", ",").strip()
    low = (desc + " " + " ".join(topics)).lower()
    cat = next((c for c, keys in GUESS if any(k in low for k in keys)), "other")
    age = int(re.search(r"repo_age_days: (\d+)", user).group(1))
    return {
        "decision": "publish",
        "title": repo.split("/")[1].replace("-", " ").replace("_", " ").title()[:40],
        "summary": desc[:220],
        "why_trending": f"A new project, {age} days old, that is climbing fast on GitHub." if age <= 30
                        else "Picking up stars quickly on GitHub this week.",
        "highlights": [],
        "category": cat,
        "tags": (topics or [cat])[:5],
        "install_command": "",
        "alternatives": [],
    }


if __name__ == "__main__":
    llm.set_fake(fake)
    publish.editor.fetch_readme = lambda rid, limit: ""
    rep = publish.run()
    print(f"preview entries: {len(rep['published'])} published, {len(rep['rejected'])} rejected")
