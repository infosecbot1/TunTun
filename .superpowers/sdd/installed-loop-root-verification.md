# Installed loop root verification

## Accepted final gate

Final integrated rereview of final-v2: **Approved, no remaining findings**. Reviewer
independently verified all4 source hashes and retained CPython3.12 threading semantics.
Root's final preservation audit confirms all191 prior dirty paths unchanged,197 expected
current paths,HEAD unchanged/index empty. Final-v2 hashes remained stable after tests
and review. Plan/doc/checkpoint updates afterward do not change source/test bytes.
The evidence and scope qualifications below remain binding; this is not full delivery.

## Latest: final-v2 repair verification

Root reran the exact combined pytest command below against final-v2: **89 passed,
2 baseline warnings in 0.98s**, no skips/deselections. Counts:52 owner+34 supervisor+
3 existing safe regressions. Same four-file Ruff/format/strict-mypy and whitespace
commands below all exited0 (4 files formatted, no typing issues, existing unused
LocalAuthentication override note). Final integrated rereview is Approved.

The final wave adds completion and pre-send health gates, native-bootstrap ownership
for both application and listener threads, and nonblocking-lock emission proof.
`installed-loop-final-v2-diff.md`/`-hashes.json` supersede final-v1 as current code/test
review source. Detailed TDD/fix evidence is in installed-loop-final-fix-report.md.

Root independently verified the retained CPython3.12.14 threading implementation:
start registers in limbo before native launch; enumerate snapshots active+limbo under
the registry lock; bootstrap sets persistent ident before leaving limbo. Membership
is inspected before the final ident read so termination between observations cannot
erase proof of acquisition. No private registry attribute is used by production code.
Ambiguous registered startup waits for actual ownership termination rather than being
declared closed. This is a retained-runtime dependency, not alternate-interpreter proof.

Response emission is authorized by a fresh health check after serialization and before
sendall; socket I/O is outside application locks so stop can interrupt it. Failure known
before completion or this emission gate rejects stale success. An already-authorized
write cannot be retroactively retracted if failure happens after that gate. The tests
cover the two reproduced pre-gate failures and blocked-send shutdown explicitly.

## Earlier: final-v1 verification and held gate

Task 1 v3 and Task 2 v2 independently Approved. No remaining task-level Critical or
Important task-level findings. Final integrated review later reproduced two additional
Important races (late healthy response and interrupted pre-identity thread startup).
The final gate is HELD; see installed-loop-checkpoint.md. Evidence below is the stable
final-v1 pre-fix run and is not acceptance of the forthcoming repair.

## Fresh combined run on final-v1 sources

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_bootstrap_container_exports_installed_phase1_application_factory tests/integration/deploy/test_deploy_review_06c461a_regressions.py::test_installed_phase1_runtime_uses_repository_factory tests/integration/test_operational_runtime_composition.py::test_production_container_composes_operational_views_without_widening_health_ready
```

Exit 0: **82 passed, 2 warnings in 0.91s**. 49 owner cases + 30 real-supervisor/fake-socket
cases + 3 safe existing composition regressions. Warnings match the pre-change baseline:
LangChain pending deprecation and pytest provider_routes import-rewrite warning.
No thread-exception or unawaited-coroutine warning remains. No skips/deselections.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/deploy/service_application.py apps/core/src/tuntun_core/deploy/runtime_control.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py
git diff --check
```

All exit 0: Ruff all checks passed, 4 files already formatted, strict mypy no issues in4
files (existing unused LocalAuthentication override note), whitespace check no output.

## Cross-task checks resolved by root

- ProductionServiceRuntime directly stores/starts OwnedServiceApplication; both existing
  listeners call that exact instance. Startup precedes acquisition/status publication.
- Actual request factories obtain loop-only lifespan state before invoking existing ASGI
  bridge; request-state copies and unchanged health payloads pass integration tests.
- Runtime closure ordering exercises admission/transport closure, actual request-finalizer
  drainage, lifespan shutdown, loop finalization and listener joins using real owner logic.
- Loop thread acquisition before/after target initialization, listener thread acquisition,
  queued calls, concurrent stops and shutdown exceptions have deterministic event-driven
  regression evidence. The previously reproduced double-settlement is repaired.
- No new factory or owner routes, status DTO changes, dependency changes or WSS edits.
- Focused call-site search found no retained callers of changed private listener/signal
  signatures outside the updated runtime and new tests. Existing factory seam tests pass.

## Source and user-work preservation

`installed-loop-final-v1-diff.md` is the full incremental four-file code/test review;
`installed-loop-final-v1-hashes.json` captures its source hashes. No commits; base/HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`.

Artifact helper audit: all191 pre-existing dirty paths unchanged byte-for-byte; six new
dirty paths (two production modules, two tests, plan/spec), total197. HEAD unchanged and
index empty. No unrelated mutation, install, hardware/SSH/VPN, installed-state/Keychain,
provider, recording, live listener/service/browser or app-subprocess test performed.

## Remaining scope

The current legacy transport stays readiness/control-only with existing framing/streaming
limitations. This repair does not activate installed owner routes, replace/duplicate Edge
WSS, prove physical home readiness, or complete the full project. The VPN-off read-only
setup/device check still awaits user permission; no home-play/calendar ETA is verified.
