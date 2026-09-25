"""Existing-adult setup failures end only at exact normal child-process exit."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("scenario", ["wrong_label", "projection_error"])
def test_existing_capture_setup_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_existing_capture_fault_probe",
            scenario,
            str(tmp_path),
        ],
        cwd=_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        # Inherit ROOT's group and finite outer bound; retain no detached child.
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(
                f"existing capture probe timed out: {scenario}\n"
                f"stdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"existing capture probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        diagnostic = json.loads(stdout)
        assert diagnostic == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    # This file survives the refused genuine finalizer. The parent does not
    # remove it or turn the child's sticky hold into successful fixture cleanup.
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"existing capture {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
