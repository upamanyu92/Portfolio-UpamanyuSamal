# Naukri job agent

Automated search → approve → apply → manage loop on top of
[naukri-mcp](https://github.com/Sundeepg98/naukri-mcp), driven by the Claude Agent SDK.
Isolated from the Next.js portfolio: nothing here is imported or built by the site.

> **Public repo warning.** `policy.yaml`, `.env`, `state/` and any Naukri `chrome-profile/` are
> gitignored. Never commit them.

## Flow

```
cron ─► hunt   read-only search + fit scoring ─► proposals (SQLite) ─► Telegram/stdout
you  ─► naukri-agent approve <job_id...>
cron ─► apply  applies ONLY approved ids, capped + paced
cron ─► manage sync, inbox triage, stale follow-up drafts, interview prep, digest
```

Every cycle starts with a **preflight** (`auth_status` + `health_check`); on failure it notifies and exits
so an expired session doesn't get hammered (Naukri/Akamai treats that as bot traffic).

## Safety rails (`src/naukri_agent/guard.py`)

Enforced in code via PreToolUse hooks, not just prompts, so a poisoned job description can't escalate:
- per-cycle tool allowlist (hunt is read-only; no purge/delete/settings/profile-write tools anywhere)
- `naukri_apply` denied unless the job is approved, under `max_applies_per_day`, and paced
- `auto_apply_min_fit: null` by default → every application needs your approval

## Setup

1. Clone and review `naukri-mcp` (+ its `jobcore` dependency); pin a commit. Follow its README, then
   run it once and `naukri_login` (Google) so the Chromium profile is logged in. It needs a headed
   browser, so run this on an always-on machine/VM (Xvfb works), not serverless.
2. ```bash
   cd agents/naukri-job-agent
   python -m venv .venv && . .venv/bin/activate && pip install -e . pytest
   cp policy.example.yaml policy.yaml && cp .env.example .env   # edit both
   pytest
   ```
3. Dry run: `naukri-agent hunt`, then `naukri-agent pending`, `naukri-agent approve 123 456`,
   `naukri-agent apply`, `naukri-agent manage`, `naukri-agent status`.
4. Schedule with `deploy/crontab.example`.

## Rollout

Week 1 hunt only → week 2-3 approve-and-apply a few a day → later consider `auto_apply_min_fit: 90`.

## Caveats

- Automating Naukri may breach its terms and can get the account flagged; keep volume low. Not checked.
- naukri-mcp drives the site's UI/API and will break when Naukri changes; sessions expire (~30 days).
- Tool names/params are from the naukri-mcp README, not verified against its code; the first dry run is
  the real test. The SDK hook/option names were import-checked only, not run end to end.
