# Native session admission Task 2 — root report

Implementation frozen for independent review; whole increment not accepted.
No Git/dependency/live actions.

## Implemented and GREEN

Task review v1 Approved/no Critical or Important; Minor missing explicit manager
context-map absence assertions is now addressed. Source binding and production
tests unchanged; SQL test additionally reopens synthetic native word before setup,
asserts open state and actual post-start callback occurrence, and checks all four
manager context maps/sets for absence. This prevents process-global native state
from making the post-start race test vacuous. Root40286 terminal v2 covering83pass
1inheritedwarning21.79s, JUnit parsed; three-file Ruff/check-format pass. No source
change since reviewed Task2v1. Root final integrated gate remains pending.

Actual production TurnCoordinator receives the same privacy_authority used by the
existing production native privacy runtime. SessionManager derives it from that
coordinator (Task1 interface); no new store or feature activation is introduced.
Production tests assert actual closed rejection plus object identity, and repeat
close/reopen/new-request/normal-finish across two distinct generations. Native
reopening is fixture-only, not a new production owner.

Real SQL tests cover before-start and synchronous-after-start invalidation, each
with fresh or preopened durable Guest context. Fresh denial leaves no row; existing
context denial is actually persisted cancelled with closed timestamp. No admission
survives. In fresh cases a distinct new request after native reopening creates,
finishes, and explicitly closes the real durable context. Post-start cleanup awaits
the actual manager-retained operations under a bounded test deadline; final cleanup
also handles a coordinator-owned unpublished turn. No behavioral stand-in performs
the admission, SQL lifecycle or native permit checks.

Transitional RED-only private assignment removed; all SQL tests use constructor.
Added existing-helper optional Reachy injection and a turn-aware synthetic safety
subclass so negative-test cleanup produces the exact required receipt scope.

Root85067 terminal initial4focusedPASS1warning1.26s; root49862 terminal all4SQL
timing/context combinationsPASS1warning1.49s. Root63914 earlier transitional4fail
occurred after coordinator API but before manager implementation (raw PermissionError);
it is historical partial-integration output, not final evidence.

Covering command (root13234 terminal exit0):
`.venv/bin/pytest tests/integration/identity/test_production_container_wiring.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_guest_context_lifecycle.py -q --tb=short --junitxml=.superpowers/sdd/privacy-session-fence-task-2.xml`

83 passed,1 inherited LangGraph pending-deprecation warning,24.67s. All Task2 files
unchanged during this run; Task1 is still building adjacent race/fault tests, so the
root combined gate will reverify the eventual exact shared implementation.

Statics root41185 terminal exit0: Ruff check and format --check all3 owned files,
strict mypy container.py pass. Inherited config note: unused LocalAuthentication
module override. Full-worktree git diff --check passed. No new warning introduced.

Self-review: constructor binds exact existing object, successful reopen remains a
fresh request, native store not enabled in previously unconfigured builds, and all
private SQL/physical fixtures are disclosed. Actual HTTP SessionRejected non-busy
503 mapping lives unchanged in api/routes/session.py:45, verified by root read.
Task1 supplies the capture/publication/cleanup behavior; independent root gate and
final review must inspect that cross-task obligation. No home/globalprivacy proof.

Changed paths: apps/core/src/tuntun_core/bootstrap/container.py;
tests/integration/identity/test_production_container_wiring.py;
tests/integration/test_live_voice_sql_sessions.py. No other Task2 edits.

## Behavioral RED

Command (root93749, terminal exit1):
`.venv/bin/pytest tests/integration/identity/test_production_container_wiring.py::test_production_native_privacy_denies_actual_session_admission tests/integration/test_live_voice_sql_sessions.py::test_guest_native_privacy_denial_leaves_no_durable_active_session -q --tb=short`

3 failed,1 inherited LangGraph pending-deprecation warning,1.09s. Every failure is
`Failed: DID NOT RAISE SessionRejected` while actual native authority is closed.
Production case uses real production composition/manager/coordinator and private
SQLCipher with injected synthetic effect/physical adapters, not network. Two SQL
cases use actual SqlGuestVoiceSessions and native store, fresh or already durable
Guest context. Transitional RED-only private coordinator authority assignment is
removed in GREEN in favor of the required constructor. All unexpectedly admitted
turns are cancelled and actual UoW factory closed in finally.

Initial root39240 terminal3fail1warning1.15s had the same denial failures plus a
cleanup failure: inherited _ReachyStartupSafety returns turn_id=None for all calls.
New test-only _ReachyTurnSafety returns actual requested turn identity and is passed
only to the new production test through optional fixture helper injection. Corrected
root93749 above proves clean behavioral RED; no production change preceded it.

## Original scope

Owned: container.py, existing production-container wiring test, existing live-voice
SQL sessions test. Native admission source is Task1-owned. Independent task review
and integrated acceptance remain pending; GREEN/covering/statics above are terminal.
