"""Sticky route/start failures end only with exact normal child-process exit."""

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
        "route_committed_read_exit_closing",
        "route_rolled_back_superseded",
        "route_rolled_back_closing",
        "route_committed_closing",
        "start_close_between_lookups",
    ),
)
def test_route_and_start_closing_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_route_closing_capture_probe",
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
                f"route closing probe timed out: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"route closing probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"route closing {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
