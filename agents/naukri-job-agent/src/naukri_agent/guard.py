"""Code-level safety rails. These run as PreToolUse hooks, so they hold even if the
model misbehaves or is prompt-injected by text inside a job posting.

Rules:
  * Only an allowlist of read/manage tools is ever callable; everything else is denied.
  * `naukri_apply` is denied unless the job_id was approved by a human (or met the
    policy's auto-apply threshold), the daily cap isn't hit, and pacing is respected.
  * Destructive/irreversible tools (purge, delete, settings, profile writes) are never allowed.
"""
from __future__ import annotations

import time
from typing import Any

from .config import Policy
from .store import Store

PREFIX = "mcp__naukri__naukri_"

# Read-only discovery + analysis
READ_TOOLS = {
    "auth_status", "health_check", "daily_brief", "auto_hunt", "search_jobs",
    "get_recommendations", "get_job", "similar_jobs", "compare_jobs", "bulk_fetch_jobs",
    "assess_fit", "skill_gap", "research_company", "company_intel", "salary_benchmark",
    "blocked_companies", "list_applications", "get_application", "stale_applications",
    "follow_up_priority", "list_inbox", "read_message", "list_reminders",
    "list_interview_rounds", "application_insights", "conversion_funnel", "status_changes",
    "notification_summary", "list_saved_jobs",
}
# Low-risk state changes used by the manage cycle
MANAGE_TOOLS = {
    "sync_applications", "sync_saved_jobs", "set_reminder", "draft_follow_up",
    "interview_prep", "add_interview_round", "mark_interested",
}
APPLY_TOOLS = {"apply"}

ALLOWED_BY_CYCLE = {
    "hunt": READ_TOOLS,
    "apply": READ_TOOLS | APPLY_TOOLS,
    "manage": READ_TOOLS | MANAGE_TOOLS,
}


def allowed_tool_names(cycle: str) -> list[str]:
    return [PREFIX + t for t in sorted(ALLOWED_BY_CYCLE[cycle])]


def _deny(reason: str) -> dict[str, Any]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def make_pretool_hook(cycle: str, policy: Policy, store: Store):
    allowed = {PREFIX + t for t in ALLOWED_BY_CYCLE[cycle]}

    async def hook(input_data: dict, tool_use_id: str | None, context: Any) -> dict[str, Any]:
        name = input_data.get("tool_name", "")
        args = input_data.get("tool_input", {}) or {}

        if name not in allowed:
            return _deny(f"{name} is not permitted in the '{cycle}' cycle")

        if name == PREFIX + "apply":
            job_id = str(args.get("job_id", ""))
            if not job_id:
                return _deny("apply requires job_id")
            if not store.is_approved(job_id):
                return _deny(f"job {job_id} has not been approved")
            if store.applies_today() >= policy.max_applies_per_day:
                return _deny("daily apply cap reached")
            wait = policy.min_seconds_between_applies - (time.time() - store.last_apply_ts())
            if wait > 0:
                time.sleep(wait)  # pacing; keeps request cadence human-like
        return {}

    return hook
