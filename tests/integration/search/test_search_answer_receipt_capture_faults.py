"""Answer/receipt exceptional custody requires exact normal child exit."""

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
    [
        "observer_identity",
        "partial_install",
        "body_primary_close_error",
        "no_primary_close_error",
    ],
)
def test_answer_receipt_exception_retains_exact_database_hold(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_answer_receipt_capture_fault_probe",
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
            stdout, stderr = child.communicate(timeout=45)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(
                f"answer receipt probe timed out: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"answer receipt probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {
            "scenario": scenario,
            "pid": child.pid,
            "pgid": os.getpgrp(),
        }
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"answer receipt {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
