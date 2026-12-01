import asyncio, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pytest
from naukri_agent.config import Policy
from naukri_agent.guard import PREFIX, make_pretool_hook
from naukri_agent.store import Store


@pytest.fixture
def env(tmp_path):
    pol = Policy(max_applies_per_day=2, min_seconds_between_applies=0)
    st = Store(tmp_path / "t.db")
    st.add_proposals([{"job_id": "1", "fit_score": 90}, {"job_id": "2", "fit_score": 90},
                      {"job_id": "3", "fit_score": 90}])
    return pol, st


def call(hook, tool, **args):
    r = asyncio.run(hook({"tool_name": PREFIX + tool, "tool_input": args}, None, None))
    return r.get("hookSpecificOutput", {}).get("permissionDecision") != "deny"


def test_apply_needs_approval(env):
    pol, st = env
    hook = make_pretool_hook("apply", pol, st)
    assert not call(hook, "apply", job_id="1")
    st.set_status(["1"], "approved")
    assert call(hook, "apply", job_id="1")


def test_daily_cap(env):
    pol, st = env
    st.set_status(["1", "2", "3"], "approved")
    hook = make_pretool_hook("apply", pol, st)
    st.log_apply("1", True); st.log_apply("2", True)
    assert not call(hook, "apply", job_id="3")


def test_destructive_and_wrong_cycle_denied(env):
    pol, st = env
    assert not call(make_pretool_hook("hunt", pol, st), "apply", job_id="1")
    assert not call(make_pretool_hook("manage", pol, st), "purge_applications")
    assert not call(make_pretool_hook("manage", pol, st), "update_profile")
    assert call(make_pretool_hook("hunt", pol, st), "auto_hunt")


def test_store_dedupes(env):
    _, st = env
    assert st.add_proposals([{"job_id": "1", "fit_score": 99}]) == 0
