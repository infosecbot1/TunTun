# Owner Overview Task 2 implementation report

2026-09-21. Authoring complete; independent Spec/Quality review required. Only the two assigned new source/test files and this report were edited. No shared source, public DTO, route, schema, dependency, installed system or Git changes.

## Implementation

- `SqlOwnerOverviewReader` requires exact production owner authentication, exact factory/ConsentService and installed household; factory identity is checked at construction and throughout the read.
- Original context is strictly reconstructed before awaits. Subsequent auth results and the still-supplied request must equal that independent reconstruction, including after cleanup; mutating the original principal cannot update the retained baseline.
- Initial and terminal actual owner auth, primitive overview selection, reconstruction outside `run_sync`, and all canonical consent assessments share one rollback-only UoW. No shared facade or worker allowlist changes.
- Active owner presence is required; inactive subjects contribute only to total. All applicable purposes are evaluated, including after attention is found. Exact assessment invariants and requested household/subject/purpose are checked. Missing/revoked/future consent remains neutral; expired/authority-changed requires review.
- Earliest consent transition and counted-open preparation expiry are retained. Exact UTC/nondecreasing clock, session/context and boundary checks run after terminal authorization and again synchronously after rollback AND actual UoW exit. The exact Overview model is reconstructed with no further await before return.
- Cancellation propagates. Expected source/cleanup faults fail unavailable. This is not an atomicity promise through subsequent ordinary route authentication or HTTP delivery.

## Tests and fixtures

The actual head-migrated private SQLCipher metadata fixture supplies production passkey authorization and the exact UoW factory. Canonical signed receipt fixtures and actual ConsentService are used, not always-success authority replacements.

Coverage includes all six consent states; complete owner/adult seven-purpose and both child eight-purpose matrices, both missing and signed-granted; inactive count; corruption after an attention result; exact dependencies/context; malformed assessment/scope; actual owner/profile/session/credential revocation; actual second-auth SQL changes; unchanged original context; source owner inconsistency; no commit/label/traits/prepared-display decryption and no writes in ordinary read SQL.

Boundary tests distinguish terminal auth, completed rollback, loop-side full exit and actual synchronous worker `UnitOfWork.__exit__`. Actual worker tests hold/release the worker with a bounded event and prove no publication during cleanup; expiry/backward/non-UTC/session expiry, error and cancellation are covered. The lock test signals from the actual transaction lock acquisition with a holder already owning it. Every created task is released/cancelled/joined in `finally`. Earliest real prepared-operation versus consent expiry is exercised through repository-written synthetic preparation data.

## Execution evidence

1. Initial behavioral RED was authorized against an isolated minimal unimplemented reader seam; it did not import Task 1. Command: `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py -q`. Session 23931, terminal chunk `17f572`, exit 1: one expected `NotImplementedError` failure at the optional-consent health assertion, plus the existing LangGraph warning.
2. First integrated run after root's initial Task 1 production freeze: session 93142, terminal `8145bc`, exit 1: 38 passed, 12 fixture failures. Causes were eager duplicate ConsentService construction, construction schema probes included in before-read SQL assertions, and constructing the identity container after the lock-holder already owned the DB. Corrected only local test setup, not production/shared fixtures or guards.
3. Own 56-case run: session 28855, terminal `8936be`, exit 0, 56 passed/one existing warning in 24.63s. A source-only mypy loop-variable naming correction occurred while this earlier run was active; its pass is NOT the final-byte evidence. All subsequent runs covered the corrected final source.
4. Root requested HOLD for Task 1's legitimate expired-proposal/terminal-claim correction. All live handles were terminal before that source was released. No dependent imports/tests ran during HOLD. Root resumed against selector SHA `e54fd5f0a2048e48af00a775677c3cfe175dd5e22628dbb058f1375740250226`.
5. Final-byte command: `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py tests/integration/storage/test_owner_consent_views.py -q --tb=short`. Session 85338, terminal chunk `d28c41`, exit 0: **117 passed**, one existing LangGraph `allowed_objects` pending-deprecation warning, 61.09s. No source/test edits during this run.
6. `.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py tests/integration/storage/test_owner_overview_views.py`: `caaa33`, exit 0, all checks passed.
7. `.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py tests/integration/storage/test_owner_overview_views.py`: `3636ff`, exit 0, two files already formatted.
8. `.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`: `1c0b77`, exit 0, no issues in two source files; existing unused platform-specific module-section note retained.

## Frozen bytes and remaining gate

- Reader SHA256: `4891501277097912a1bc08bded37945be332a756ccd3c6c572b4555198e5009e`.
- Test SHA256: `95e97aa61f15f451160ed6b1b26ea062e296439d21190ba20ceee70050a98c54`.
- Hash evidence: `3636ff`. No live test/command handles remain.
- Formal combined trio with `test_owner_overview_snapshots.py` is intentionally deferred until root announces Task 1 TEST-file freeze. Its author was still editing that test file; running against it would violate the concurrency gate. The reader+unchanged consent gate above is complete.
- Self-review checked exact identity, retained original context, canonical consent reduction, primitive transfer, complete purpose scanning, same rollback-only UoW and final no-await cleanup checks. No known implementation concern remains; independent review and final shared trio remain required.
- Builder/HTTP composition is Task 3, not implemented here. Installed owner-app assembly and external commissioning remain separate unfinished work.

## Review v1 M1 correction — test cleanup only

Root authorized the independent review's minor cleanup correction. The production reader is unchanged. The actual worker-exit gate now invokes original synchronous `UnitOfWork.__exit__` even if signaling/waiting raises or times out; the primary gate exception is re-raised, with any secondary cleanup failure retained as a note. The synthetic post-cleanup error still occurs only after successful real exit. The rollback, lock-holder and worker-exit tests now initialize nullable handles and create owned tasks inside their protecting `try/finally`; cleanup cancels/joins only tasks actually created.

No dependent tests/imports ran while Task 1 source was held. Root released the hold after verifying selector SHA256 `639b0469097b49fd340d56de279fc8c0b7da9cf46685dae023a3dc31c64d1a4f`.

- Focused command: `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py -q -k 'rollback_cleanup_fault or clock_is_sampled_after_actual_lock_wait or actual_worker_exit_finishes' --tb=short`.
- Session `23314`, terminal chunk `83ebfd`, exit 0: **9 passed, 66 deselected**, one existing LangGraph warning, 5.24s. No broad rerun was performed; root owns the shared combined gate.
- `.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py tests/integration/storage/test_owner_overview_views.py`: `02e5ce`, exit 0, all checks passed.
- `.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py tests/integration/storage/test_owner_overview_views.py`: `0f3fc9`, exit 0, two files already formatted.
- Final hash check `427ce0`: reader remains `4891501277097912a1bc08bded37945be332a756ccd3c6c572b4555198e5009e`; corrected test is `f28403cba44e3bbe740a218b7a3b8f7dec3896800f11f9937408bf8f1deda5da` (supersedes the earlier test hash).
- Both assigned files are frozen for focused rereview. All command/test handles are terminal; no live handles remain. M1 closure awaits independent rereview; shared integration remains root-owned.
