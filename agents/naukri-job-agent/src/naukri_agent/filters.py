"""Pure, code-level job filters (no LLM): cheap and not promptable."""
from __future__ import annotations

from .config import Policy


def passes(job: dict, policy: Policy) -> bool:
    company = (job.get("company") or "").lower()
    title = (job.get("title") or "").lower()
    if any(b.lower() in company for b in policy.blocked_companies if b):
        return False
    if any(t.lower() in title for t in policy.blocked_title_terms if t):
        return False
    return bool(job.get("job_id") and job.get("url"))
