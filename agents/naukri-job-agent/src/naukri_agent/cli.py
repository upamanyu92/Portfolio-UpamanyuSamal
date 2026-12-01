"""naukri-agent {hunt|pending|approve|reject|apply|manage|status}"""
from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

from . import runner
from .config import Policy, Runtime
from .store import Store


def _load_dotenv() -> None:
    """Minimal .env loader (no extra dependency). Real env vars win."""
    f = Path(__file__).resolve().parents[2] / ".env"
    if not f.exists():
        return
    for line in f.read_text().splitlines():
        line = line.split(" #")[0].strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            v = v.strip().strip("\"'")
            if v:
                os.environ.setdefault(k.strip(), os.path.expanduser(v) if v.startswith("~") else v)


def main() -> None:
    _load_dotenv()
    ap = argparse.ArgumentParser(prog="naukri-agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("hunt", "apply", "manage", "pending", "status"):
        sub.add_parser(c)
    for c in ("approve", "reject"):
        p = sub.add_parser(c)
        p.add_argument("job_ids", nargs="+")
    args = ap.parse_args()

    rt = Runtime()
    store = Store(rt.db_path)

    if args.cmd == "pending":
        for r in store.by_status("pending"):
            print(f"#{r['job_id']}  [{r['fit_score']}]  {r['title']} @ {r['company']}  {r['url'] or ''}\n    {r['reasoning']}")
        return
    if args.cmd == "status":
        print(f"applied today: {store.applies_today()}")
        for s in ("pending", "approved", "applied", "failed", "rejected"):
            print(f"{s}: {len(store.by_status(s))}")
        return
    if args.cmd in ("approve", "reject"):
        store.set_status(args.job_ids, "approved" if args.cmd == "approve" else "rejected")
        print(f"{args.cmd}d {len(args.job_ids)} job(s)")
        return

    policy = Policy.load()
    fn = {"hunt": runner.hunt, "apply": runner.apply_approved, "manage": runner.manage}[args.cmd]
    asyncio.run(fn(policy, rt, store))


if __name__ == "__main__":
    main()
