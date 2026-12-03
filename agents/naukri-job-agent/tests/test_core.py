import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pytest
from naukri_agent.config import Policy
from naukri_agent.filters import passes
from naukri_agent.limits import can_apply
from naukri_agent.store import Store


@pytest.fixture
def st(tmp_path):
    return Store(tmp_path / "t.db")


def test_filters():
    pol = Policy(blocked_companies=["Evil Corp"], blocked_title_terms=["intern"])
    ok = {"job_id": "1", "url": "u", "title": "Architect", "company": "Good Co"}
    assert passes(ok, pol)
    assert not passes({**ok, "company": "evil corp pvt"}, pol)
    assert not passes({**ok, "title": "Software Intern"}, pol)
    assert not passes({**ok, "job_id": ""}, pol)


def test_daily_cap(st):
    pol = Policy(max_applies_per_day=2)
    assert can_apply(st, pol)
    st.log_apply("1", True); st.log_apply("2", True)
    assert not can_apply(st, pol)
    st.log_apply("3", False)  # failures don't count
    assert not can_apply(st, pol)


def test_dedupe_and_skipped_not_resurrected(st):
    st.add_proposals([{"job_id": "1", "fit_score": 10}], status="skipped")
    assert st.add_proposals([{"job_id": "1", "fit_score": 99}]) == 0
    assert st.seen("1") and not st.by_status("pending")


def test_only_approved_returned(st):
    st.add_proposals([{"job_id": "1", "fit_score": 90}, {"job_id": "2", "fit_score": 80}])
    st.set_status(["2"], "approved")
    assert [r["job_id"] for r in st.by_status("approved")] == ["2"]
