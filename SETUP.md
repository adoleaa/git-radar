# Setting up Git Radar

You only do this once. Everything after that runs on its own.

## 1. Repository secrets

In the GitHub repo: **Settings > Secrets and variables > Actions > New repository secret**.

| Secret | Required | Where to get it |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes, for entries | console.anthropic.com > API Keys. Set a monthly spend limit there too. |
| `CLOUDFLARE_API_TOKEN` | Yes, for the live site | dash.cloudflare.com > My Profile > API Tokens > Create Token > "Edit Cloudflare Workers" template, or a custom token with *Account > Cloudflare Pages > Edit*. |
| `CLOUDFLARE_ACCOUNT_ID` | Yes, for the live site | Cloudflare dashboard, right sidebar of Workers & Pages. |
| `BUTTONDOWN_API_KEY` | For the newsletter | buttondown.com > Settings > API. |
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | Optional | reddit.com/prefs/apps > create a "script" app. Without them Reddit is skipped. |

| `RADAR_FILTERS` | Recommended | Private spam-filter thresholds as JSON (see below). |

`GITHUB_TOKEN` is provided automatically by GitHub Actions.

### Private spam-filter thresholds

`RADAR_FILTERS` overrides any of the defaults in `DEFAULT_FILTERS` in `radar/score.py`. Keys you leave out keep the default; unknown keys are ignored; invalid JSON falls back to the defaults and is noted in the run log. Example shape (choose your own numbers):

```json
{"min_fork_ratio": 0.005, "ratio_min_stars": 150, "extra_spam_terms": ["some phrase"]}
```

Never put your real values in the repo, an issue or a commit message.

## 2. Cloudflare Pages project

Cloudflare dashboard > Workers & Pages > Create > Pages > **Direct Upload**, name it `git-radar`. The first deploy from GitHub Actions fills it. Your site is then at `https://git-radar.pages.dev`. To use your own domain, add it under the project's Custom domains and update `site.url` in `config/radar.json`.

## 3. Newsletter

Create a Buttondown newsletter called `git-radar` (or change `newsletter_signup_url` in `config/radar.json` to your newsletter's subscribe URL).

To review each issue in Buttondown before it goes out, add a repository **variable** (not a secret) `NEWSLETTER_STATUS` = `draft`. Remove it to send automatically.

## 4. Switch it on

Actions tab > enable workflows if asked > run **Daily edition** once with "Run workflow". After about ten minutes the first entries are on the site. From then on:

- Collect runs every 6 hours.
- The daily edition runs at 05:07 UTC.
- The newsletter goes out at 06:30 UTC (weekly Top 10 on Mondays).

## 5. Check on it

- `/status/` on the site shows the last run, rejections, errors and AI spend.
- GitHub emails you when a workflow fails.
- Everything is tunable in `config/radar.json`: sources, topics, how many entries a day, models, the daily budget, categories and sponsors.

## Sponsors

Edit `site.sponsors` in `config/radar.json`. Entries with `"house": true` are your own "Your logo here" slot. Paid sponsors get `"house": false` and their URL.
