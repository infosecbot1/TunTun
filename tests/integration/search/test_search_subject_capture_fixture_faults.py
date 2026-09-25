"""Sticky fixture failures are contained by exact normal child-process exit."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "scenario",
    ["setup_error", "pending_original", "wait_cancel", "wait_timeout", "task_construction"],
)
def test_capture_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_capture_fault_probe",
            scenario,
            str(tmp_path),
        ],
        cwd=_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        # Deliberately inherit ROOT's process group and its outer finite bound.
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(
                f"capture probe timed out: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"capture probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        diagnostic = json.loads(stdout)
        assert diagnostic == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    # Retained scratch data is evidence of the refused finalizer, never removed
    # here. Successful retry of capture close must not erase the database hold.
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"capture fault {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
