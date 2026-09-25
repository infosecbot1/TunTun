# Async release lifecycle repair — Task 3 report

Date: 2026-09-20

Status: DONE

## Scope and constraints

- Changed only the assigned caller files and tests:
  - `scripts/approve_p1r0.py`
  - `scripts/assemble_release.py`
  - `scripts/release_gate.py`
  - `tests/acceptance/test_p1r0_approval.py`
  - `tests/acceptance/test_release_async_callers.py` (new)
  - `tests/release/test_candidate_assembly.py`
  - `tests/release/test_release_gate.py`
- Added this report only outside that list.
- Consumed, but did not edit, Task 1 `scripts/release_async.py` and Task 2
  `scripts/release_evidence_async.py` / composition interfaces.
- Did not edit browser-download files, parallel-agent composition/worker files, retry/UI code,
  or unrelated dirty work.
- Used the existing `.venv`; no dependency install, network access, real DB/secrets/providers,
  ceremony, tag, publication, deployment, staging, or commit.

## RED evidence

Baseline before Task 3 edits:

```text
.venv/bin/python -m pytest -q \
  tests/acceptance/test_p1r0_approval.py \
  tests/release/test_candidate_assembly.py \
  tests/release/test_release_gate.py

74 passed, 1 warning
```

P1R0 async raw-gate regressions were written first and failed because production still called the
synchronous gate:

```text
.venv/bin/python -m pytest -q tests/acceptance/test_p1r0_approval.py \
  -k 'approval_verifies_exact_evidence or failed_evidence_gate or \
      unreopenable_persisted_receipt or approval_rejects_substituted'

4 failed, 26 deselected
```

Each failure was the intentional assertion:
`AssertionError: synchronous evidence gate must not be used`.

Default assembly and publication resolver regressions were RED because both still resolved
`verify_evidence_set` instead of `verify_evidence_set_async`:

```text
.venv/bin/python -m pytest -q tests/release/test_candidate_assembly.py \
  -k default_assembly_evidence_verifier_is_async

1 failed, 30 deselected

.venv/bin/python -m pytest -q tests/release/test_release_gate.py \
  -k default_publication_evidence_verifier_is_async

1 failed, 75 deselected
```

The initial caller-context/publication wiring tests were also RED:

```text
.venv/bin/python -m pytest -q tests/acceptance/test_release_async_callers.py

2 failed
```

- Assembly attempted `release_verification_dependencies`, `p1r0_approval_service`, and sync
  `close` instead of the async owner group, read-only receipt verifier, and `aclose`.
- Publication passed the composition itself as evidence dependencies and invoked the receipt
  fallback without the pinned candidate, failing before correct verification ownership existed.

## Implementation

### P1R0 approval

- `approve_p1r0` now awaits `verify_evidence_set_async` over the exact raw paths, schemas,
  registry, candidate version/commit, time, and exact `AsyncEvidenceVerification` owner group.
- Evidence denial or cancellation occurs before request construction, owner approval/passkey use,
  receipt consumption, or signing; focused tests assert zero owner actions and zero signer calls.
- The CLI now creates, uses, and asynchronously closes its composition inside one coroutine.
  The sync command performs only `asyncio.run(...)` followed by output creation after the async
  scope has closed successfully.

### Candidate assembly

- The default verifier resolves `verify_evidence_set_async`; injected sync and async verifiers
  remain supported by the existing `_maybe_await` boundary.
- CLI verification context construction is async and selects the exact async evidence group plus
  the read-only `p1r0_receipt_verifier`.
- Setup failure and terminal close both use `drain`; cancellation cannot abandon cleanup.

### Publication authorization and verified-draft receipt

- The driver parses and schema-validates the candidate document, pins its version/commit, builds
  async dependencies and the read-only receipt verifier for that exact tuple, and compares the
  verified candidate identity before tag verification/signing. The TOCTOU regression proves an
  identity change prevents signing.
- Configured evidence schema paths and signer registry paths are checked against the composition;
  object fallbacks were removed.
- Cancellation checkpoints run after synchronous tag verification and around synchronous signing.
- Publication authorization is written only after `asyncio.run` returns from successful cleanup.
- `record-verified-draft` was included because it is another release-gate CLI scope that constructs
  a composition and signs an output. Without this change it leaked the composition and could write
  a receipt before terminal cleanup. It now uses the same async-scope cleanup and post-cleanup disk
  write. This does not add publication authority or change receipt validation/signing semantics.

### Error and cancellation semantics

- All three production caller scopes use Task 1 `drain` for setup/terminal cleanup.
- Repeated cancellation remains pending until cleanup completes.
- When both an operation and cleanup fail, the operation exception remains primary and the cleanup
  exception is retained as its explicit cause.
- Synthetic tests cover setup failure, success, verification failure, repeated cancellation, and
  cleanup failure across approval, assembly, publication, plus the verified-draft subcommand.

## GREEN verification

Fresh final caller + signed-family boundary run:

```text
.venv/bin/python -m pytest -q \
  tests/acceptance/test_p1r0_approval.py \
  tests/acceptance/test_release_async_callers.py \
  tests/release/test_candidate_assembly.py \
  tests/release/test_release_gate.py \
  tests/integration/storage/test_async_p1r0_signed_family.py

92 passed, 1 warning in 5.67s
```

The warning is the existing LangGraph pending-deprecation warning for `allowed_objects`.

Static checks:

```text
.venv/bin/ruff check <7 assigned changed Python files>
All checks passed!

.venv/bin/ruff format --check <7 assigned changed Python files>
7 files already formatted

.venv/bin/python -m py_compile <7 assigned changed Python files>
exit 0

git diff --check
exit 0
```

Focused mypy baseline comparison with imports skipped produced the exact same four pre-existing
`approve_p1r0.py` diagnostics before and after (line numbers shifted by one only):

```text
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:\
packages/privacy_atomic/src .venv/bin/mypy --follow-imports=skip \
  scripts/approve_p1r0.py scripts/assemble_release.py scripts/release_gate.py

Found 4 errors in 1 file (checked 3 source files)
```

Baseline snapshots under `/private/tmp/tuntun-async-repair-before.YUrXuj` reported the identical
four diagnostics: protocol base resolved as `Any`, plus three existing object-method diagnostics
in `PersistedP1R0ApprovalService`. No new focused mypy diagnostic was introduced.

The broader dependency-following mypy invocation still reports the repository's existing
untyped-jsonschema and unrelated release-family/composition diagnostics; no installs were allowed
to add missing stubs. The exact focused before/after comparison above is unchanged.

## Self-review

- Raw evidence ordering and candidate/receipt bindings are unchanged.
- No verified-object bypass or public supplied `VerifiedEvidenceSet` path was added.
- No injected sync/async verifier support was removed.
- Composition construction is synchronous as required; only owned use/cleanup is async.
- Candidate files remain frozen/snapshotted through awaited verification.
- Approval and authorization disk outputs occur only after successful composition cleanup.
- No actual ceremony or publication command was executed.
- No staging or commits were performed.

## Concerns

- No Task 3 functional concern remains from the focused verification.
- Full combined family/latency/soak/storage verification is intentionally owned by the root agent
  after all parallel tasks freeze; this report records the assigned caller suites and the real
  signed-family boundary requested for Task 3.
