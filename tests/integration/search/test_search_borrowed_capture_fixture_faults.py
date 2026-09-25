"""Exact-child containment for sticky borrowed-session fixture failures."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]


def _run_child(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_borrowed_capture_fault_probe",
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
                f"borrowed capture probe timed out: {scenario}\n"
                f"stdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"borrowed capture probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"borrowed capture {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")


@pytest.mark.parametrize(
    "scenario",
    (
        "source_read_release_error",
        "prepare_caller_cancel",
        "operation_original_pending",
        "native_cancel_failure",
        "native_cancel_pending",
        "duplicate_setup_original",
    ),
)
def test_borrowed_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    _run_child(tmp_path, scenario)


@pytest.mark.parametrize("scenario", ("returned_task", "inline_after_two_failures"))
def test_borrowed_native_manager_constructor_fallback(tmp_path, scenario):
    _run_child(tmp_path, scenario)


def test_borrowed_close_requires_explicit_context_session_end(tmp_path):
    _run_child(tmp_path, "context_session_not_ended")
