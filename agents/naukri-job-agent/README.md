# Naukri job agent (Playwright)

Search → score → approve → apply → digest for Naukri, driving a real browser with Playwright.
Claude (Agent SDK) is used **only to score job fit**: it gets no tools, so a hostile job posting can't make it
act. All browsing, filtering, limits and applying are plain code. Isolated from the Next.js portfolio.

> **Public repo warning.** `policy.yaml`, `.env` and `state/` (DB + browser profile with your login cookies)
> are gitignored. Never commit them.

## Flow

```
login   once: a browser window opens, you sign in by hand (Google/OTP). Cookies persist in state/chrome-profile
hunt    search keywords×locations → code filters (blocked cos/titles, already seen) → open details
        → Claude scores fit → proposals ≥ min_fit_score saved + notified
you     naukri-agent pending / approve <id...> / reject <id...>
apply   approved jobs only: daily cap + random pacing; stops on a block page or logout
manage  local digest: pending, manual-action, stale applications
```

The browser is **headed** by design (headless gets blocked more). Run on a machine you can leave on and
logged in; cron needs a GUI session (or Xvfb on Linux).

## Setup

```bash
cd agents/naukri-job-agent
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest
playwright install chromium        # only needed if you don't have Google Chrome installed
cp policy.example.yaml policy.yaml && cp .env.example .env     # edit both (set profile_summary!)
pytest
```
Claude auth: run `claude` once and `/login` (subscription), or set `ANTHROPIC_API_KEY` in `.env`.

## First run (important: selectors are unverified)

Naukri blocks cloud/datacenter IPs, so the DOM selectors in `src/naukri_agent/selectors.py` could not be
checked when this was written. On your machine:

```bash
naukri-agent login        # sign in in the window
naukri-agent probe        # prints which selectors match + saves state/probe/search.png and .html
```
If `selector_match_counts` shows zeros, open `state/probe/search.html`, find the real class names and edit
`selectors.py`. Then `naukri-agent hunt` → `pending` → `approve <id>` → `apply`.
The apply flow (button, screening-question chatbot, success text) is the least certain part: try one job first.

## Safeguards

- Applies only to jobs you approved (`auto_apply_min_fit: null` default).
- `max_applies_per_day` and randomised delays enforced in code before every apply click.
- Stops the cycle on an "Access Denied" page or if logged out; no retry loops.
- Never answers screening questions: if the questionnaire chatbot appears the job is marked `manual`
  and the tab is left for you.
- Jobs below threshold are stored as `skipped` so they aren't re-scored every run.

## Caveats

- Automating Naukri may violate its terms and can get the account flagged. Keep volume low. Not checked.
- Selectors and apply flow will need tuning; Naukri changes its markup often.
- `manage` only reports from local state; scraping the recruiter inbox/application statuses isn't built yet.
- Cron: see `deploy/crontab.example` (needs the logged-in GUI session).
