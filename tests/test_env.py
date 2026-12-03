import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schedule_env.env import ScheduleEnv  # noqa: E402
from schedule_env.solver import solve  # noqa: E402
from schedule_env.tasks import make_task  # noqa: E402
from schedule_env.verifier import verify  # noqa: E402

import redteam  # noqa: E402


def test_same_seed_same_task():
    assert make_task(7, 2) == make_task(7, 2)
    assert make_task(7, 2) != make_task(8, 2)


def test_every_task_solvable_and_reference_passes():
    for level in (1, 2, 3):
        for seed in range(20):
            t = make_task(seed, level)
            assert verify(t, json.dumps(solve(t)))["passed"], t["task_id"]


def test_redteam_cases_v1():
    task = make_task(redteam.SEED, redteam.LEVEL)
    for c in redteam.build_cases(task):
        got = "PASS" if verify(task, c["text"])["passed"] else "FAIL"
        assert got == c["expect"], c["name"]


def test_exhaustive_matches_solver():
    for row in redteam.exhaustive_check(seeds=range(3)):
        assert row["identical"], row


def test_env_feedback_loop():
    env = ScheduleEnv(level=2, max_attempts=2)
    env.reset(3)
    obs, r, done, info = env.step("không biết")
    assert r == 0 and not done and "PARSE_NO_JSON" in obs
    obs, r, done, info = env.step(json.dumps(solve(env.task)))
    assert r == 1 and done and info["attempt"] == 2
    assert [t["role"] for t in env.trajectory] == ["user", "assistant", "user", "assistant"]
