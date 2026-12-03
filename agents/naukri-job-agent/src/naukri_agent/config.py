"""Policy + runtime configuration.

The real policy (`policy.yaml`) is gitignored: this repo is public and the policy
contains salary floors, target companies, etc. Copy `policy.example.yaml` to start.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Policy:
    keywords: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    min_salary_lpa: float | None = None
    blocked_companies: list[str] = field(default_factory=list)
    blocked_title_terms: list[str] = field(default_factory=list)
    min_fit_score: int = 75          # propose only jobs scoring >= this
    auto_apply_min_fit: int | None = None  # None = always require human approval
    max_proposals_per_run: int = 10
    max_candidates_per_run: int = 20  # jobs opened + scored per hunt
    search_pages: int = 1
    profile_summary: str = ""        # short resume/skills summary used for fit scoring
    max_applies_per_day: int = 10    # hard cap, enforced in code (limits.py)
    min_seconds_between_applies: int = 45
    follow_up_after_days: int = 7
    model: str = "claude-sonnet-5-5"

    @classmethod
    def load(cls, path: Path | None = None) -> "Policy":
        path = path or Path(os.environ.get("NAUKRI_AGENT_POLICY", ROOT / "policy.yaml"))
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. Copy policy.example.yaml to policy.yaml and edit it."
            )
        data = yaml.safe_load(path.read_text()) or {}
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)


@dataclass
class Runtime:
    """Where state (DB + browser profile) is kept."""

    state_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("NAUKRI_AGENT_STATE", ROOT / "state")).expanduser()
    )

    @property
    def db_path(self) -> Path:
        return self.state_dir / "agent.db"

    @property
    def profile_dir(self) -> Path:
        return self.state_dir / "chrome-profile"
