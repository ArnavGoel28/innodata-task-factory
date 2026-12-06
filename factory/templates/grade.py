"""Verifier for one generated task. Runs inside the task container from /app.

Reward rule (Innodata Track 1): any pass_to_pass test failing -> 0.0;
otherwise the share of fail_to_pass tests that pass (1.0 when all pass).
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

TESTS = Path("/tests")
LOGS = Path("/logs/verifier")


class Outcomes:
    def __init__(self):
        self.result = {}

    def pytest_runtest_logreport(self, report):
        # A test counts as passed only if setup, call and teardown all pass.
        if report.failed:
            self.result[report.nodeid] = "failed"
        elif report.when == "call":
            self.result.setdefault(report.nodeid, "passed")
        elif report.skipped:
            self.result.setdefault(report.nodeid, "skipped")


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    shutil.copy(TESTS / "test_feature.py", "tests/test_feature_task.py")
    f2p = json.loads((TESTS / "fail_to_pass.json").read_text())
    p2p = json.loads((TESTS / "pass_to_pass.json").read_text())

    outcomes = Outcomes()
    # A collection error in the new test file must not stop the regression suite.
    pytest.main(["-q", "-p", "no:cacheprovider", "--continue-on-collection-errors", "tests"],
                plugins=[outcomes])
    res = outcomes.result

    def ok(nodeid):
        return res.get(nodeid) == "passed"

    p2p_failed = [t for t in p2p if res.get(t) not in ("passed", "skipped")]
    f2p_passed = [t for t in f2p if ok(t)]
    if p2p_failed:
        reward = 0.0
    else:
        reward = len(f2p_passed) / len(f2p) if f2p else 0.0

    (LOGS / "grade.json").write_text(json.dumps({
        "reward": reward,
        "fail_to_pass": {t: res.get(t, "missing") for t in f2p},
        "pass_to_pass_failed": p2p_failed,
        "pass_to_pass_total": len(p2p),
        "feature_results": {t: o for t, o in res.items() if t.startswith("tests/test_feature_task.py")},
    }, indent=2))
    (LOGS / "reward.txt").write_text(str(reward))
    print(f"reward={reward} f2p={len(f2p_passed)}/{len(f2p)} p2p_failed={len(p2p_failed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
