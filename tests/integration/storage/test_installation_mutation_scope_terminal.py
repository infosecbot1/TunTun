from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_PROBE_MODULE = "tests.fixtures.installation_mutation_terminal_probe"


def test_unknown_commit_exhausted_close_retains_exact_scope_resources(tmp_path):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(item).resolve()) for item in sys.path)
    with subprocess.Popen(
        [sys.executable, "-B", "-m", _PROBE_MODULE, str(tmp_path.resolve())],
        cwd=Path(__file__).resolve().parents[3],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(f"installation terminal custody child timed out\n{stdout}\n{stderr}")
        assert child.poll() == child.returncode == 0, f"{stdout}\n{stderr}"
        lines = [line for line in stdout.splitlines() if line.startswith("{")]
        assert len(lines) == 1, f"{stdout}\n{stderr}"
        report = json.loads(lines[0])
        database = Path(report.pop("database"))
        database.relative_to(tmp_path.resolve())
        assert report == {
            "scenario": "installation_unknown_commit_close_held",
            "pid": child.pid,
            "pgid": os.getpgrp(),
            "commit_hits": 1,
            "close_attempts": 3,
            "issued_originals": 1,
            "lease_exit_calls": 0,
            "outcome": "unknown",
            "held_until_exit": True,
            "cleanup_complete": False,
        }
    # The process exited with these held resources; this is not successful
    # fixture cleanup and the test performs no quarantine or native-state repair.
    assert database.is_file()
