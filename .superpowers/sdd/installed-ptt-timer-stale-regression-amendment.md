# Timer repair: two stale regression fixtures

2026-09-23. Root source-adjudicated minor test maintenance, added to the existing
single writer's scope. This does not change production behavior or waive a test.
Root preserved these two additional dirty before-images under the existing
installed-ptt-timer-before directory; extra manifest
installed-ptt-timer-extra-before.sha256, verified copies5067c1.

## Exact changes

1. tests/integration/timers/test_timer_migration.py:
Replace only the expected version tuple:
```diff
-            ("0009_lifecycle_action_results",)
+            ("0023_search_status_lifecycle",)
```
Actual upgrade_encrypted upgrades to head; checked-in migration0023 is current.
All timer column and unique/due-index assertions remain unchanged. Do not pin
upgrade to old0009 merely to satisfy the obsolete expectation.
Writer observed combined169pass1fail, then isolated1fail0.40s (session4617)
before this correction.

2. tests/integration/reachy/test_production_composition.py:
In test_production_shutdown_withdraws_readiness_runs_safety_closes_wss_then_releases_lease
replace only the coordinator start call:
```diff
-        await production.turn_coordinator.start(turn_id)
+        await production.turn_coordinator.start(turn_id, household_id=HOUSEHOLD_ID)
```
Use this module's existing exact household UUID. Actual coordinator with production
operation tracker requires household identity to admit the turn. Preserve every
readiness-withdrawal, stop_all, WSS-close and lease-release assertion.
Writer observed shared163pass1fail then isolated1fail0.74s (session54680) before
this correction.

## Required verification and handback

Run these two isolated failing nodes after edits, then both full already-planned
covering and shared-builder commands. Add both paths to final Ruff/format checks
and eight-file before-relative diff/hash/report. Strict mypy remains the same two
production files. Do not rerun successful isolation-repeat unnecessarily for
these unrelated two test-only changes. These fixes are ordinary stale fixture
maintenance under delegated minor changes, not major design decisions.
One writer/runtime owner unchanged; all external/Git/installed holds remain.

Root has read both tests and actual migration/coordinator contract and reviewed
the exact two replacements above. No other edit in these added paths is released.
