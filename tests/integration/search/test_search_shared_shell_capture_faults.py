"""Real shell faults retain database custody until the exact child exits."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
_SCENARIOS = (
    "budget_unknown_complete",
    "budget_unknown_incomplete",
    "budget_close_before_claim",
    "budget_close_after_claim",
    "route_unknown_complete",
    "route_unknown_incomplete",
    "route_close_before_claim",
    "route_close_after_claim",
    "route_postcondition",
    "validation_close_first_pass_entered",
    "validation_close_validation_entered",
)


@pytest.mark.parametrize("scenario", _SCENARIOS)
def test_shared_shell_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_shared_shell_fault_probe",
            scenario,
            str(tmp_path),
        ],
        cwd=_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(f"shared shell probe timed out\nstdout:\n{stdout}\nstderr:\n{stderr}")
        assert child.poll() == child.returncode == 0, (
            f"shared shell probe failed\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"{scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
