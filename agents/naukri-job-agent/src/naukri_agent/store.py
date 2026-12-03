"""SQLite state: proposals awaiting approval, and an audit log of every apply."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    job_id TEXT PRIMARY KEY,
    title TEXT, company TEXT, location TEXT,
    fit_score INTEGER, reasoning TEXT, url TEXT,
    status TEXT NOT NULL DEFAULT 'pending',   -- pending|approved|rejected|applied|manual|external|failed|skipped
    created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS applies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL, ok INTEGER NOT NULL, detail TEXT, ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cycle TEXT NOT NULL, ok INTEGER NOT NULL, summary TEXT, ts REAL NOT NULL
);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # proposals ------------------------------------------------------------
    def add_proposals(self, items: list[dict], status: str = "pending") -> int:
        """Insert new proposals; never resurrects a job we've already seen."""
        now, added = time.time(), 0
        for p in items:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO proposals(job_id,title,company,location,fit_score,"
                "reasoning,url,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (str(p["job_id"]), p.get("title"), p.get("company"), p.get("location"),
                 p.get("fit_score"), p.get("reasoning"), p.get("url"), status, now, now),
            )
            added += cur.rowcount
        self.db.commit()
        return added

    def seen(self, job_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM proposals WHERE job_id=?", (job_id,)).fetchone() is not None

    def set_status(self, job_ids: list[str], status: str) -> None:
        self.db.executemany(
            "UPDATE proposals SET status=?, updated_at=? WHERE job_id=?",
            [(status, time.time(), j) for j in job_ids],
        )
        self.db.commit()

    def by_status(self, status: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM proposals WHERE status=? ORDER BY fit_score DESC", (status,)
        ).fetchall()

    def is_approved(self, job_id: str) -> bool:
        r = self.db.execute("SELECT status FROM proposals WHERE job_id=?", (str(job_id),)).fetchone()
        return bool(r and r["status"] == "approved")

    # applies --------------------------------------------------------------
    def log_apply(self, job_id: str, ok: bool, detail: str = "") -> None:
        self.db.execute(
            "INSERT INTO applies(job_id,ok,detail,ts) VALUES(?,?,?,?)",
            (str(job_id), int(ok), detail[:2000], time.time()),
        )
        self.db.commit()

    def applies_today(self) -> int:
        midnight = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        return self.db.execute(
            "SELECT COUNT(*) FROM applies WHERE ok=1 AND ts>=?", (midnight,)
        ).fetchone()[0]

    def last_apply_ts(self) -> float:
        r = self.db.execute("SELECT MAX(ts) FROM applies").fetchone()
        return r[0] or 0.0

    # runs -----------------------------------------------------------------
    def log_run(self, cycle: str, ok: bool, summary: object) -> None:
        self.db.execute(
            "INSERT INTO runs(cycle,ok,summary,ts) VALUES(?,?,?,?)",
            (cycle, int(ok), summary if isinstance(summary, str) else json.dumps(summary), time.time()),
        )
        self.db.commit()

    def stale_applied(self, older_than_days: int) -> list[sqlite3.Row]:
        cutoff = time.time() - older_than_days * 86400
        return self.db.execute(
            "SELECT p.*, MAX(a.ts) AS applied_ts FROM proposals p JOIN applies a ON a.job_id=p.job_id "
            "WHERE a.ok=1 AND p.status='applied' GROUP BY p.job_id HAVING applied_ts<? "
            "ORDER BY applied_ts", (cutoff,),
        ).fetchall()
