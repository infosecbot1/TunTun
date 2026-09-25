# Timer isolation baseline static evidence

2026-09-23. Root-owned existing .venv, before production/test edits.

Command: .venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py

Launch 596a06 / session45879. Terminal 16f0c2, exit 0.

pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 2 source files

Five dirty before-images are preserved byte-for-byte in installed-ptt-timer-before;
root ad8378 verified those copies against installed-ptt-timer-before.sha256.
Root bd73b4 verified the live source still matches all five before hashes.
The new tests/integration/test_installed_guest_ptt_timer_isolation.py is absent.
No live root runtime remains. No Git, network, installed or hardware action.
