<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://git-radar.com/logo-on-dark.png">
  <img alt="Git Radar" src="https://git-radar.com/logo-on-light.png" width="340">
</picture>

**The open-source projects the world is starting to use, scanned every day.**

[git-radar.com](https://git-radar.com)

Git Radar is a self-running website and newsletter. Every few hours it scans GitHub and developer communities for open-source projects that are taking off, has an AI model (Claude, Gemini, Llama and others, configurable) write a short, checked entry for each one, and publishes them to the site and to a daily email. Nobody picks entries by hand.

## How it works

| Step | When | Done by | What happens |
|---|---|---|---|
| Collect | Every 6 hours | Plain Python | GitHub Trending (several languages), GitHub Search for young repos gaining stars fast, Hacker News, Reddit and reader suggestions. Star counts are saved daily, so growth can be measured. |
| Score | After collect | Plain Python | Ranks by star growth relative to size, buzz across sources, activity and age. Filters fake-star and download-lure repos (lots of stars, zero forks, filler topics, brand-new owner accounts). |
| Write | Daily 05:07 UTC | AI model (editor) | Reads each README and writes the summary, why it is trending, highlights, category and tags. Rejects spam, scams, malware and placeholders. |
| Check | Right after | Code + AI model (fact-checker) | Numbers must come from the GitHub API, install commands must appear in the README, alternatives must exist, and a second model compares the entry with the README. Anything that fails is dropped. |
| Publish | Right after | GitHub Actions | Saves entries to `data/`, rebuilds the static site and deploys it to Cloudflare Pages. |
| Directory | Every 6 hours, until full | AI model + code | Fills the back catalogue: repositories *created* in the last 6 months, ranked by the stars they have gained since launch, written and checked the same way. A batch at a time, so a free quota is never spent in one go. |
| Newsletter | Daily 06:30 UTC | Python | "The Daily 5" (Mondays: the week's Top 10), built from the same entries and sent through Buttondown. Issues are archived on the site. |

**What "top of the last 6 months" means.** GitHub can sort by total stars, never by stars gained in a period, and Git Radar's own star snapshots only go back to the day it was switched on. So the directory is built from repositories created inside the window, which is a claim the API can verify. An older project that surged recently belongs to the daily radar, not the directory. The site says so on the page rather than implying a growth ranking it cannot compute.

READMEs are treated as untrusted input: they are wrapped as data, the agents never run repository code, and the AI step only has its API key.

## Layout

```
radar/            the pipeline (standard library Python, no dependencies)
  sources/        GitHub Trending, GitHub Search, Hacker News, Reddit, reader suggestions, 6-month backfill
  agents/         editor, fact-checker, multi-provider LLM client (Anthropic, Gemini, Groq, OpenRouter, Ollama, custom) with a daily cost cap
config/radar.json site name, sources, scoring, models, budget, categories, sponsors
data/             snapshots, candidates, published entries, newsletter issues, health
site/             Next.js static site (feed, repo pages, directory, search, RSS, sitemap)
site/lib/explore.ts  Outbound links: GitIngest, GitDiagram, star history, OpenSSF Scorecard, package page
.github/workflows collect, daily, newsletter, deploy, tests
```

## Run it locally

```bash
python -m radar collect      # gather signals and today's star snapshot
python -m radar score        # rank candidates, refresh numbers on published entries
GEMINI_API_KEY=... python -m radar publish      # write, check and publish (any provider key works)
python -m radar providers --ping                # test which providers are configured and reachable
python -m radar backfill                        # write the next directory batch (--rebuild to search again)
python -m radar newsletter daily                # build (and send, if BUTTONDOWN_API_KEY is set)
python -m pytest -q                             # offline tests

cd site && npm ci && npx next build && npx serve out
```

`scripts/seed_preview.py` fills the site from GitHub descriptions without calling an AI model, for local previews only. Do not commit its output.

## Costs

GitHub Actions and Cloudflare Pages are free at this scale. Free providers cost nothing. Paid usage (Anthropic) is capped by `agents.max_daily_usd` in `config/radar.json` (default $3 a day). The per-token prices in that file are estimates used only for the cap: check them against Anthropic's current pricing.

Setup steps are in [SETUP.md](SETUP.md).

## Spam filter settings

The fake-star and lure filters in `radar/score.py` ship with public default thresholds. The live site reads its real values from the private `RADAR_FILTERS` repository secret, so the exact limits are not published. Leave the secret unset to use the defaults.

Git Radar is not affiliated with GitHub, Inc.

## License

- **Code:** [MIT](LICENSE).
- **Written content** (entry summaries and newsletter issues): [CC BY 4.0](CONTENT_LICENSE.md). Reuse it freely, with credit and a link back to Git Radar.
