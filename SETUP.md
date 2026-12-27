# Setting up Git Radar

You only do this once. Everything after that runs on its own.

## 1. Repository secrets

In the GitHub repo: **Settings > Secrets and variables > Actions > New repository secret**.

| Secret | Required | Where to get it |
|---|---|---|
| An AI provider key (see "AI providers" below) | Yes, at least one | `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, or a custom endpoint. |
| `CLOUDFLARE_API_TOKEN` | Yes, for the live site | dash.cloudflare.com > My Profile > API Tokens > Create Token > "Edit Cloudflare Workers" template, or a custom token with *Account > Cloudflare Pages > Edit*. |
| `CLOUDFLARE_ACCOUNT_ID` | Yes, for the live site | Cloudflare dashboard, right sidebar of Workers & Pages. |
| `BUTTONDOWN_API_KEY` | For the newsletter | buttondown.com > Settings > API. |
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | Optional | reddit.com/prefs/apps > create a "script" app. Without them Reddit is skipped. |

| `RADAR_FILTERS` | Recommended | Private spam-filter thresholds as JSON (see below). |

### AI providers

Git Radar is not tied to one model. `agents.editor` (writes entries) and `agents.checker` (verifies them) in `config/radar.json` each list a `chain` of `{provider, model}`. The first provider that has credentials is used; if it errors, hits a rate limit or returns invalid JSON twice, the next one is tried. Providers without credentials are skipped.

| Provider | Cost | Secret / variable | Notes |
|---|---|---|---|
| Google Gemini | Free tier | `GEMINI_API_KEY` | Key from aistudio.google.com. Used through its OpenAI-compatible endpoint. |
| Groq | Free tier | `GROQ_API_KEY` | Key from console.groq.com. |
| OpenRouter | Free models | `OPENROUTER_API_KEY` | Use model ids ending in `:free`. |
| GitHub Models | Free tier | `GITHUB_MODELS_TOKEN` | Add it to a chain to use it. |
| Anthropic | Paid | `ANTHROPIC_API_KEY` | Counts against `max_daily_usd`. Set a spend limit in the console too. |
| Ollama | Free | variable `OLLAMA_BASE_URL` | Needs a reachable Ollama server. See below. |
| Custom | Varies | `CUSTOM_LLM_BASE_URL`, `CUSTOM_LLM_API_KEY` | Any OpenAI-compatible server (LM Studio, vLLM, Together, Mistral...). Add `{"provider": "custom", "model": "..."}` to a chain. |

Free tiers are small and change often. Gemini's free Flash models were measured at about 20 requests a day in late 2026, while Flash-Lite models get about 500, which is why the chain reaches for Flash-Lite first. A provider that answers 429 with a per-day quota is skipped until the quota resets (08:00 UTC, midnight US Pacific) instead of being retried all day. Each repo costs 2 requests, one to write and one to check.

Free tiers have rate limits and change often. Check each provider's current limits and model names, and edit the `model` values in `config/radar.json` when they change. Run `python -m radar providers --ping` with your keys set to test every configured provider with one tiny call.

**Quality and honesty.** Smaller or free models follow instructions less reliably. Every output is validated against a schema (one retry with the errors), then passes the same deterministic checks and an independent fact-check. The checker avoids the model that wrote the entry whenever another one is configured, and each published entry names the exact models that wrote and checked it.

**A good default.** A free hosted model as editor (Gemini or Groq) and Claude Haiku as checker keeps quality control strong at near-zero cost. With only free keys set, the checker falls back to a free model.

**Ollama.** GitHub's hosted runners cannot reach a model on your laptop, so Ollama is skipped on Actions unless you point `OLLAMA_BASE_URL` at a server GitHub can reach, or run the workflow on a self-hosted runner that has Ollama installed (then set `OLLAMA_BASE_URL=http://localhost:11434` as a repository variable and `runs-on: self-hosted` in `daily.yml`). Locally it is simplest: `ollama pull qwen3:14b`, then `OLLAMA_BASE_URL=http://localhost:11434 python -m radar publish`. Ollama's hosted cloud does not support structured outputs, so use a local or self-hosted server.

`GITHUB_TOKEN` is provided automatically by GitHub Actions.

### Private spam-filter thresholds

`RADAR_FILTERS` overrides any of the defaults in `DEFAULT_FILTERS` in `radar/score.py`. Keys you leave out keep the default; unknown keys are ignored; invalid JSON falls back to the defaults and is noted in the run log. Example shape (choose your own numbers):

```json
{"min_fork_ratio": 0.005, "ratio_min_stars": 150, "extra_spam_terms": ["some phrase"]}
```

Never put your real values in the repo, an issue or a commit message.

## 2. The 6-month directory

`python -m radar backfill` fills `/directory/` with projects launched in the last months. The **Directory backfill** workflow runs it every 6 hours and stops by itself once `directory.target_entries` in `config/radar.json` is reached (200 by default, 10 per run).

The candidate list is cached in `data/candidates/directory.json` and searched again every `rebuild_after_days`. To search again now, run the workflow by hand with **Search GitHub again for candidates** ticked.

Settings live under `directory` in `config/radar.json`: `months` (window length), `target_entries`, `per_run` (repos per batch, so twice that many model calls), `min_stars` and `lang_min_stars` (the bar to be considered), and `languages` (extra per-language searches so smaller ecosystems get a look in).

Only repositories *created* inside the window are listed, because GitHub cannot report stars gained in a period. Raising `months` widens the window but never turns it into a growth ranking.

## 3. Cloudflare Pages project

Cloudflare dashboard > Workers & Pages > Create > Pages > **Direct Upload**, name it `git-radar`. The first deploy from GitHub Actions fills it. Your site is then at `https://git-radar.pages.dev`. To use your own domain, add it under the project's Custom domains and update `site.url` in `config/radar.json`.

## 4. Newsletter

Create a Buttondown newsletter called `git-radar` (or change `newsletter_signup_url` in `config/radar.json` to your newsletter's subscribe URL).

To review each issue in Buttondown before it goes out, add a repository **variable** (not a secret) `NEWSLETTER_STATUS` = `draft`. Only `draft` and `about_to_send` are recognized statuses; any other value safely falls back to `draft`.

To send to subscribers automatically instead, add the variable `NEWSLETTER_LIVE` = `true`. Buttondown requires a confirmation header the first time an API key sends real email, and that confirmation is yours to give, so nothing is emailed until this variable is set. Without either variable the issue is still built and archived on the site, and the run reports that it was not sent.

## 5. Switch it on

Actions tab > enable workflows if asked > run **Daily edition** once with "Run workflow". After about ten minutes the first entries are on the site. From then on:

- Collect runs every 6 hours.
- The daily edition runs at 05:07 UTC.
- The newsletter goes out at 06:30 UTC (weekly Top 10 on Mondays).
- The directory backfill runs every 6 hours until it is full, then stops.

## 6. Check on it

- `/status/` on the site shows the last run, rejections, errors, AI spend and how far the directory has filled.
- GitHub emails you when a workflow fails.
- Everything is tunable in `config/radar.json`: sources, topics, how many entries a day, models, the daily budget, categories and sponsors.

## 7. Measure growth

Three free accounts, about ten minutes each, give the baseline every later growth decision is judged against.

1. **Cloudflare Web Analytics.** Workers & Pages > `git-radar` > Metrics > Web Analytics > Enable. Cloudflare injects the cookie-free beacon at deploy time, so no code changes. The privacy page already describes it.
2. **Google Search Console.** Add the domain property `git-radar.com`, verify with the DNS TXT record Cloudflare offers to add for you, then submit `https://git-radar.com/sitemap.xml` under Sitemaps.
3. **Bing Webmaster Tools.** Sign in and import the site from Search Console (one click), or verify by DNS. Bing's index also feeds ChatGPT search and Copilot answers.

Subscriber counts are read from Buttondown by the newsletter workflow (`python -m radar metrics`, using the same `BUTTONDOWN_API_KEY`) and stored one row per day in `data/metrics/daily.json`. `/status/` shows the latest count and the change over seven days. A day the count could not be read is recorded as a gap, never filled with yesterday's number.

Links from the newsletter to git-radar.com carry `utm_source`, `utm_medium` and `utm_campaign`, so Cloudflare's referrer and path reports can tell newsletter visits from search and social. Links to GitHub and sponsors are never tagged.

### Search and AI engines

- Each deploy pings IndexNow (Bing, Yandex, Seznam, Naver) with the home page, the latest edition and its repo pages. The key in `site.indexnow_key` must match the file `site/public/<key>.txt`; it is public by design. Look for `indexnow: submitted` in the Deploy site log.
- `/llms.txt` is rebuilt on every deploy: a plain map of the site and the latest edition for AI agents.
- In Cloudflare, check Security > Bots: "Block AI bots" (or AI Crawl Control) must not block the AI search crawlers, or ChatGPT, Perplexity and Claude cannot read and cite the site.

## 8. Social thread (Bluesky, Threads, Mastodon)

Each day's edition goes out as a short thread: an opening post, one post per entry (the fact-checked summary word for word, no figures), and a closing note on how summaries are made. It runs from **Social thread** in the Actions tab, about two hours after each daily-edition run. X is not included: its API has no free tier.

Every platform is optional. One without credentials is skipped and the others still post.

**Bluesky.** Create the account, then Settings > Privacy and security > App passwords > Add. Add the repository **variable** `BLUESKY_HANDLE` (for example `gitradar.bsky.social`) and the **secret** `BLUESKY_APP_PASSWORD`.

**Threads.** At developers.facebook.com create an app with the Threads use case and the `threads_basic` and `threads_content_publish` permissions. Under App roles add your Threads profile as a Threads Tester and accept the invite in Threads (Settings > Account > Website permissions). Generate a long-lived token (60 days) with the Graph API Explorer or the token tool, then add the **secret** `THREADS_ACCESS_TOKEN` and the **variable** `THREADS_TOKEN_ISSUED` with today's date (YYYY-MM-DD). `/status/` and the run log warn 10 days before it expires; refresh it then and update both.

**Mastodon.** Pick an instance that allows automated accounts (fosstodon.org and hachyderm.io both publish their rules; read them first) and tick "This is an automated account" in your profile. Preferences > Development > New application with the `write:statuses` and `read:accounts` scopes. Add the **variable** `MASTODON_INSTANCE` (for example `fosstodon.org`) and the **secret** `MASTODON_ACCESS_TOKEN`.

**Review first.** `social.mode` in `config/radar.json` starts as `review`: each day's thread opens a GitHub issue showing every post, and nothing is posted until you add the `approve-social` label, which posts it within minutes. Close the issue without the label to skip a day; the label posts the thread even on a closed issue. Approve on the same UTC day; the next day starts a new thread. When you trust it, set `social.mode` to `auto`.

**Automatic approval.** With `social.auto_approve_minutes` set (10 by default), an issue nobody acts on within that time is approved by the bot: it adds `approve-social`, comments that it did so, and posts the thread. Your review issues stay as they are, so you can see afterwards which threads you approved and which the bot did. To stop a thread, close the issue or add the `hold` label within the wait. Set the value to `0` to turn this off. The wait runs as the separate "Social thread auto-approve wait" workflow; if GitHub drops it, the next scheduled social run makes the same check.

Every post id is kept in `data/social/<date>.json`, so a repeat run posts nothing twice and a thread that broke half way resumes from the next post. Links back to the site carry `utm_source=bluesky`, `threads` or `mastodon`. Bluesky and Mastodon follower counts join the daily audience numbers on `/status/`.

## Selling a sponsorship

Everything is in `config/radar.json`, editable in the browser at
<https://github.com/adoleaa/git-radar/edit/main/config/radar.json>. Commit and the site rebuilds in about two minutes.

### The strip at the foot of every page

Add an entry to `site.sponsors`:

```json
{ "name": "Acme Dev Tools", "blurb": "Ship faster with automated code review.", "url": "https://acme.dev" }
```

Optional: `"logo"` (a square image URL) or `"mark"` (one or two letters). Without either, the
initials of the name are used, ignoring Inc, Ltd, GmbH and the like.

Keep the `"cta": true` entry at the end; that is your own "Your logo here" filler. Real sponsors
must not have it: `cta` is only the invitation slot, and any entry with an external URL gets
`rel="sponsored"` automatically. The strip scrolls once there are three or more entries, pauses
when the reader hovers it, and can be dismissed, which is remembered in that browser.

### The sponsored card, and the block in the newsletter

**A paid slot is a GitHub repository.** You cannot sell a card to a company, a product page or a
newsletter; those belong in the strip above. Add an entry to `promoted`:

```json
"promoted": [
  {
    "sponsor": "Acme Dev Tools",
    "repo": "acme/devtools",
    "pitch": "The code review bot that reads your style guide.",
    "url": "https://acme.dev",
    "starts": "2026-12-20",
    "ends": "2026-12-27",
    "placements": ["site", "newsletter"]
  }
]
```

| Field | Notes |
|---|---|
| `repo` | Required, as `owner/name`. Everything factual on the card (stars, language, licence, description) is read from the GitHub API, so a sponsor cannot supply a number. |
| `pitch` | Required. One sentence in the sponsor's words, up to 200 characters. It is not fact-checked, which is why it is labelled. |
| `starts`, `ends` | `YYYY-MM-DD`, both days included. Required. The placement disappears by itself the day after `ends`. |
| `url` | Optional landing page, added as an extra button. Without it the card points at the repository. |
| `placements` | Leave it out to sell both. Use `["site"]` or `["newsletter"]` to sell one. |

The card renders only after the pipeline has fetched the repository, which happens every six hours
and immediately after a daily run. Sell a slot a day or two ahead and it will be ready; `/status/`
tells you when a placement is configured but still has no data.

**Money does not buy past the filters.** A repository that trips the spam or download-lure patterns,
or that is archived, deleted or made private, is refused the slot and the reason is printed on
`/status/`. The fake-star heuristics used for editorial entries are deliberately not applied, because
those judge whether something is genuinely trending and a paid slot makes no such claim.

The AI editor never writes a word of a sponsored card. Putting machine-written praise, checked by
your own fact-checker, on a paid slot would launder an advert through the part of the site readers
are meant to trust.

Both placements say **Sponsored** in plain words and link out with `rel="sponsored"`. Leave that
alone: undisclosed paid links are what search engines penalise, and the labelling is what keeps an
automated directory worth advertising on.

A placement with a missing or malformed date, a bad repository name or an over-long pitch never
runs, rather than running forever. `/status/` lists how many are live and spells out what is wrong
with any that will never show, so check there after you edit.
