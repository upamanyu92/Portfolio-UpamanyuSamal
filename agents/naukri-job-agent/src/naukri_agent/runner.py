"""Cycles: hunt -> (human approves) -> apply -> manage."""
from __future__ import annotations

from .browser import Blocked, LoginRequired, Naukri
from .config import Policy, Runtime
from .filters import passes
from .limits import can_apply, pace
from .notify import notify
from .scoring import score_jobs
from .store import Store

APPLY_STATUS = {
    "applied": "applied", "already_applied": "applied", "external": "external",
    "needs_manual": "manual", "error": "failed",
}


def _stop(msg: str) -> "SystemExit":
    notify(f"Naukri agent stopped: {msg}")
    return SystemExit(2)


async def hunt(policy: Policy, rt: Runtime, store: Store) -> int:
    cands: dict[str, dict] = {}
    try:
        async with Naukri(rt.profile_dir) as n:
            await n.ensure_login()
            for kw in policy.keywords:
                for loc in policy.locations or [""]:
                    for j in await n.search(kw, loc, policy.search_pages):
                        if passes(j, policy) and not store.seen(j["job_id"]):
                            cands.setdefault(j["job_id"], j)
            new = list(cands.values())[: policy.max_candidates_per_run]
            for j in new:
                j["description"] = await n.job_detail(j["url"])
    except (Blocked, LoginRequired) as e:
        raise _stop(f"{e}. Wait a while and/or re-run `naukri-agent login`.")

    if not new:
        store.log_run("hunt", True, {"candidates": 0})
        return 0
    scores = await score_jobs(new, policy)

    scored = []
    for j in new:
        s = scores.get(j["job_id"], {})
        scored.append({**j, "fit_score": int(s.get("fit_score", 0)), "reasoning": s.get("reasoning", "")})
    good = sorted((j for j in scored if j["fit_score"] >= policy.min_fit_score),
                  key=lambda j: -j["fit_score"])[: policy.max_proposals_per_run]
    good_ids = {j["job_id"] for j in good}
    store.add_proposals([j for j in scored if j["job_id"] not in good_ids], status="skipped")  # never rescore
    added = store.add_proposals(good)
    if policy.auto_apply_min_fit is not None:
        store.set_status([j["job_id"] for j in good if j["fit_score"] >= policy.auto_apply_min_fit], "approved")
    store.log_run("hunt", True, {"candidates": len(new), "proposed": added})
    if added:
        lines = [f"- [{j['fit_score']}] {j['title']} @ {j['company']} (#{j['job_id']})" for j in good]
        notify(f"{added} new job proposals. Approve with `naukri-agent approve <id...>`:\n" + "\n".join(lines))
    return added


async def apply_approved(policy: Policy, rt: Runtime, store: Store) -> int:
    rows = store.by_status("approved")
    if not rows:
        return 0
    done = 0
    try:
        async with Naukri(rt.profile_dir) as n:
            await n.ensure_login()
            for r in rows:
                if not can_apply(store, policy):
                    notify("Daily apply cap reached; remaining approved jobs wait for tomorrow.")
                    break
                await pace(store, policy)
                try:
                    res = await n.apply(r["url"])
                except Blocked:
                    raise
                except Exception as e:  # one bad page must not abort the batch
                    res = "error"
                    store.log_apply(r["job_id"], False, f"exception: {e}")
                ok = res in ("applied", "already_applied")
                if res != "error":
                    store.log_apply(r["job_id"], ok, res)
                store.set_status([r["job_id"]], APPLY_STATUS[res])
                done += ok
    except (Blocked, LoginRequired) as e:
        notify(f"Apply stopped early: {e}")
    store.log_run("apply", True, {"applied": done})
    manual = len(store.by_status("manual"))
    notify(f"Apply cycle: {done} applied. {manual} job(s) need you in the browser (screening questions/unverified).")
    return done


async def manage(policy: Policy, rt: Runtime, store: Store) -> str:
    """Digest from local state. (Inbox/status scraping is not implemented yet.)"""
    lines = [f"Applied today: {store.applies_today()}/{policy.max_applies_per_day}"]
    for label, st in (("Awaiting your approval", "pending"), ("Approved, not yet applied", "approved"),
                      ("Need manual action", "manual"), ("External apply (company site)", "external")):
        rows = store.by_status(st)
        if rows:
            lines.append(f"\n{label} ({len(rows)}):")
            lines += [f"  #{r['job_id']} {r['title']} @ {r['company']} {r['url'] or ''}" for r in rows[:10]]
    stale = store.stale_applied(policy.follow_up_after_days)
    if stale:
        lines.append(f"\nNo update tracked after {policy.follow_up_after_days}+ days ({len(stale)}): "
                     "check Naukri for recruiter activity")
        lines += [f"  #{r['job_id']} {r['title']} @ {r['company']}" for r in stale[:10]]
    out = "\n".join(lines)
    store.log_run("manage", True, out[-1500:])
    notify("Daily job-search digest:\n" + out)
    return out
