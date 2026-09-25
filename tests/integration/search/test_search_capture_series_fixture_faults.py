"""Series faults retain database custody through exact normal child exit."""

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
    (
        "operation_original_pending",
        "setup_original_pending",
        "open_setup_error",
        "prepare_setup_error",
        "task_construction",
        "wait_timeout",
        "wait_cancel",
    ),
)
def test_series_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_capture_series_fault_probe",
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
            pytest.fail(
                f"series fault probe timed out: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"series fault probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"series fault {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")


def test_receipt_verification_original_is_retained_before_entry_and_finalizer_refuses_release(
    tmp_path,
):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_capture_series_receipt_fault_probe",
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
            pytest.fail(
                f"receipt verification probe timed out\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"receipt verification probe failed\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {
            "scenario": "receipt_verification_original",
            "pid": child.pid,
            "pgid": os.getpgrp(),
        }
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print("receipt verification: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
