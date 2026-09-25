# Owner profile result gate implementation evidence

## Scope and interfaces

Implemented `api/profile_results.py::OwnerProfileExportResults` with constructor
keywords `uow_factory`, `authority`, `proposals`, `authentication`, `store`, `clock`.
Public methods are the requested `view_for_receipt(context, receipt)` and
`consume_once(token, context, max_age_seconds)`.

Added `ActionResultMetadata` in `services/data_lifecycle/export.py`: exact UUID
identity/target fields, bounded action/scope strings, and validated UTC
`created_at`, `last_seen_at`, `expires_at` values. It carries no document, payload,
receipt body, or token.

Added store methods `metadata_for_token_in_uow`, `metadata_for_receipt_in_uow`,
`recover_token_for_receipt_in_uow`, `consume_authenticated_once_in_uow` to
`SqlOneTimeActionResultStore`. Metadata SELECTs explicitly list routing columns
and do not retrieve document/receipt JSON or token material. The worker returns
an ordinary row mapping; exact metadata validation occurs outside the worker
without expanding its capability allowlist. Recovery/consume reuse
`_token_sha256`, `_recover_for_receipt_in_tx`, and `_consume_in_tx`. No new token
format, transaction, or alternate terminalization implementation was added.
Deleted-target outcomes return `None` so the caller commits payload/token/hash
clearing before raising an unavailable result error.

The gate opens one `AtomicMutationScope` and authenticates the current owner
before any result lookup. It resolves an executed prepared row by the current
admin session plus durable idempotency key, uses the coordinator's existing
principal-epoch checks, reloads the authenticated admin proposal/draft, checks
exact profile/export/actor/session/target/scope identities, retrieves the HMAC
authenticated receipt and validates it with `ActionReceiptValidator`, and loads
the persisted consumed passkey context with the exact proposal binding. It
checks consumed time against both the receipt and the current observation.

The gate enforces `created_at <= last_seen_at <= now < min(expires_at,
created_at + min(max_age_seconds, 60))`, rejects clock rollback observed within
the operation and against successful recovery's persisted last observation,
rechecks current owner authority, and checks the deadline again after any awaited
observation write before commit. It returns remaining seconds as an integer rounded up for a
still-positive interval, bounded 1..60. It never renews the durable creation time
or storage expiry. The independent 600-second stream bound remains in existing
download code. Download artifacts use the existing target-liveness revalidator;
the route owns continuing owner-session revalidation.

## RED and GREEN evidence

Initial fixture setup was corrected before recording valid RED: strict pytest
async-fixture declaration and the identity runtime's required monotonic clock
method were added. These were setup defects, not feature evidence.

Valid initial RED command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_profile_results.py --maxfail=1
```

The real production mapper/coordinator/provider completed an export using a
synthetic WebAuthn assertion and temporary SQLCipher database. The test then
failed with `AssertionError: session-bound result gate is missing` at the
`find_spec("tuntun_core.api.profile_results")` assertion. No production gate or
new store seam existed at that point.

The first integration iteration exposed the worker's deliberate rejection of
unregistered dataclasses; the metadata seam was adjusted to return ordinary row
data from the worker and validate the exact dataclass on the async side. This
preserves the worker's existing safety boundary.

A second targeted RED was recorded for a deadline advancing during the final
authority check:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_profile_results.py::test_final_fence_checks_elapsed_token_deadline
FAILED: DID NOT RAISE <class 'PermissionError'>
```

The gate now resamples and rechecks the clock after that authority check and
immediately before commit. The four focused final-fence tests then passed,
including denial, cancellation, and scalar-fatal propagation with rollback.

Final combined regression command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_profile_results.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/integration/data_lifecycle/test_export_delete.py -k 'owner_profile_results or downloads or export_download_cleanup or sql_action_result_store'
100 passed, 73 deselected, 3 warnings in 50.60s
```

The 29 new integration cases cover successful export/recovery/download with
fresh gate instances; one-time clearing; same-owner different-session rejection
without consumption; stale context before payload decode; all proposal/grant/
receipt/idempotency/resource/profile metadata swaps before decode; authenticated
receipt/grant/proposal tampering; mismatched caller receipt; exact 59/60-second
boundary and retry non-renewal; shorter caller TTL and cap at 60; clock rollback
before creation and after recovery; exactly one concurrent consume; target
deletion terminalization; stream target revocation; owner-session revocation;
consumed grant after receipt; completed result after preparation expiry; final
authority failure/cancellation/scalar-fatal rollback; final deadline fence.

Warnings are existing LangGraph serializer deprecation and two existing
fork-in-a-multithreaded-process warnings from startup-reconciliation regressions.
No network, hardware, Keychain, services, real secrets, or real databases were used.

## Static validation

Commands run against the three touched production files and new test file:

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/api/profile_results.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/export.py tests/integration/storage/test_owner_profile_results.py
All checks passed!

.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/api/profile_results.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/export.py tests/integration/storage/test_owner_profile_results.py
4 files already formatted

.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/api/profile_results.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/export.py
Success: no issues found in 3 source files
```

Mypy emitted only the existing unused `LocalAuthentication` config-section note.
`git diff --check` reported no issue in this agent's files; a concurrent change
in `tests/contract/test_owner_api_contract.py:484` had trailing whitespace and was
reported to the root agent for its owner to resolve.

## Self-review and coordination

- Existing dirty changes were preserved. Only the assigned new gate/test/report,
  metadata value type, and store seams were changed. No commit or staging.
- No global lifecycle TTL, exporter private-memory policy, token format, stream
  budget, or repository capability whitelist was broadened.
- Existing token/hash/payload clearing and bounded tombstones remain implemented
  by the original store transition. Cancellation is committed before denial.
- Only intended ordinary malformed-evidence exceptions are converted to
  `PermissionError`. `CancelledError` and scalar `BaseException` failures pass
  through unchanged, and the transaction rolls back.
- The grant loader initially did not validate consumed time against issuance and
  expiry. This missing architecture seam was raised early; root delegated the
  narrow `local.py` fix and authentication regressions to another agent. This
  agent did not edit that file. The gate independently validates consumed time
  against receipt/current time and requires persisted passkey assurance.
- Root owns production builder/app/routes and the existing owner-profile
  integration test. The DTO/client agent owns remaining-seconds contract changes.
- Root should run its final composed-route checks and resolve the reported
  unrelated trailing whitespace before final handoff.

## Independent review timing follow-up

Independent review identified two additional timing edges. Both findings were
assessed and reproduced with real temporary SQLCipher export fixtures before
the fixes:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_profile_results.py -k 'clearing_commits_when_release_deadline or persists_final_observation'
3 failed, 29 deselected, 1 warning in 5.94s
```

- Recover and consume each returned a terminal deleted-target outcome, but a
  delayed return passed the 60-second release deadline and the gate rolled the
  cleanup back: observed row state `available`, expected `cancelled` with token,
  hash, and document cleared.
- Successful recovery sampled time 00 in the store, then time 02 at the final
  authority fence. The persisted `last_seen_at` incorrectly remained 00.

The gate now applies final authority/clock/deadline release checks only when a
non-None result will be returned. A terminal deleted-target outcome commits
existing cleanup immediately, then raises unavailable outside the transaction;
it exposes no token or artifact and does not acquire any new authority.

The new `record_recovery_observation_in_uow(uow, metadata, observed_at=...)`
store seam records the completed authority check's observation in that same UoW.
Its UPDATE requires the exact proposal/receipt, available state, immutable
creation/expiry timestamps, and `last_seen_at <= observed_at`. It changes only
`last_seen_at`; it does not renew the token. This also rejects a backwards final
sample relative to the store's intermediate observation. A subsequent request
between the earlier store sample and the completed authority observation is denied.

Targeted GREEN, including the existing final-fence propagation cases:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_profile_results.py -k 'clearing_commits_when_release_deadline or persists_final_observation or final_fence'
7 passed, 25 deselected, 1 warning in 13.61s
```

Two further regression cases inject cancellation or a scalar-fatal failure after
the store terminalizes but before its return. Those failures must still propagate
unchanged and roll back the interrupted transaction. No BaseException handler or
special cancellation suppression was added.

Ruff check and format check pass on the four owned Python files; strict mypy
passes on all three production files, and scoped diff check passes after these
fixes. The same existing mypy configuration note remains.

Final follow-up combined regression result, rerunning the same selection as the
initial final regression command above:

```text
105 passed, 73 deselected, 3 warnings in 45.41s
```

This includes 34 owned result-gate cases, both timing fixes, both terminal-failure
propagation cases, and the selected existing SQL result-store/download/cleanup
regressions. The three warnings are unchanged from the original run.

## Bounded post-write release fence

Re-review found an awaited observation write after the last deadline check. An
update delayed past the 60-second boundary could therefore return a stale token.
Two focused RED cases reproduced delayed expiry and rollback during that write:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_profile_results.py -k rechecks_release_time_after_observation_write
2 failed, 34 deselected, 1 warning in 3.08s
Both failed with DID NOT RAISE <class 'PermissionError'>.
```

The gate now uses a bounded sequence: complete the final authority check; sample
and persist that authorization observation once; after the awaited write returns,
sample again solely to check release-time rollback/deadline and derive the
remaining-seconds view; then commit. This final release-only sample is not written
back, avoiding an unbounded observation/write loop. A positive-delay regression
asserts one observation write, the durable authorization timestamp, and a view
reflecting the later release sample. The delayed-expiry/rollback regressions also
assert that the attempted observation write rolls back on denial.

The durable timestamp represents completed authorization, not every subsequent
wall-clock read. The commit itself necessarily awaits; this implementation does
not claim exact post-commit wall-clock timing. Any subsequently presented token
must pass the independent authoritative consume gate and its 60-second checks.
A recovery view does not bypass the checks required by consumption.

Targeted GREEN command selected the new delayed-write tests and the earlier
timing, terminal denial, final-fence cancellation/fatal regressions:

```text
11 passed, 25 deselected, 1 warning in 18.23s
```

Ruff and strict mypy remain clean after the bounded fence change.

Final combined regression rerun after adding the bounded fence and positive
delay contract test:

```text
108 passed, 73 deselected, 3 warnings in 78.30s
```

This includes 37 owned gate integration cases. The three existing warnings are
unchanged. Ruff format check and scoped diff check also pass.
