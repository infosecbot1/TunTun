# Reachy CLI fixture contract repair

Goal: Restore deployment CLI tests to reaching their intended assertions by
including the wake-playback entrypoint already required by the real builder.
This is a test-only maintenance correction, not a production behavior change.

Owned file: tests/unit/poc/test_reachy_a05_cli.py, clean at task start.
Keep the production builder and every assertion unchanged. Reuse the byte-module
pattern already in tests/ci/test_reachy_a05_bundle.py; no helper framework.
No real-system access, installs, network, hardware, staging or commits.

- [x] Diagnose RED: root broad suite has14 failures at fixture creation; independent
  focused test has1 failure at builder line334. Both relevant files match HEAD.
  Commit22c1c5e added wake_playback to the builder without updating this fixture.
- [x] Add EDGE_WAKE_PLAYBACK_MODULE with main/wake_playback and __main__ guard,
  then include it in the synthetic edge wheel.
- [x] Run the whole CLI test file and builder CI tests, then the final broad
  PTT matrix. Run Ruff/format and diff checks. Include the tiny fixture diff in
  independent final review; preserve all138 previously dirty files.
