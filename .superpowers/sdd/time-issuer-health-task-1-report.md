# Task 1 implementation report — Core time issuer health revalidation

Status: DONE_WITH_CONCERNS

## Scope and ownership

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

Only the required production path and new regression path were changed. No
commit, Git write, installation, dependency resolution, network/listener,
native clock, device, VPN, credential, installed DB, or live runtime action was
performed. Complete WSS module was not run.

## TDD evidence

1. Source preimage was recorded before edits:
   `shasum -a 256 apps/core/src/tuntun_core/adapters/reachy/time_issuer.py`
   -> `3fb1538f29ecbda1e2c93961da8a3bfb89561287d9a4e68f52704c0f7ef8d4f9`;
   production diff was empty.
2. Added the complete 19-case typed synthetic async regression with real
   `CoreTimeProofIssuer` and Ed25519 verification using `apply_patch`.
3. RED command (terminal/output id `64dc74`, exit 1):
   `.venv/bin/python -m pytest -q tests/unit/reachy/test_core_time_issuer_health.py`
   Result: `18 failed, 1 passed, 1 warning`; failures were expected behavioral
   `DID NOT RAISE`/missing second observations, not collection errors.
4. Applied the minimal eight-line insertion immediately after reservation's
   endpoint check: second authority await, endpoint recheck, exact positive
   integer validation, and generation mismatch denial.
5. Focused GREEN command (exit 0):
   `.venv/bin/python -m pytest -q tests/unit/reachy/test_core_time_issuer_health.py`
   Result: `19 passed, 1 warning`.

## Covering verification

Combined authorized gate command included the new 19 cases, six explicit WSS
nodes, the full `tests/security/test_reachy_secure_time.py` (47 cases), and
three Core time contract nodes (75 unique cases). Terminal/output id `d49f1b`,
exit 0: `75 passed, 2 warnings`.

Final fresh combined gate after formatting (terminal/output id `facc2e`, exit
0) repeated the exact 75-case command: `75 passed, 2 warnings`.

The complete WSS lifecycle module and live listener tests were intentionally not
run. Warnings were preserved: LangChain pending deprecation and `audioop`
deprecation. No suppression or configuration relaxation was used.

## Scoped static checks

Commands:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/adapters/reachy/time_issuer.py tests/unit/reachy/test_core_time_issuer_health.py
```

Final exit 0: Ruff `All checks passed!`; format `2 files already formatted`;
mypy `Success: no issues found in 2 source files`. Mypy retained its inherited
unused macOS config note.

## Final identity and diff checks

```text
f9687984e2b60b990af2aa05809ab9a3c72384fd95cb5d0b35647b48d44a0230  apps/core/src/tuntun_core/adapters/reachy/time_issuer.py
dd1abf18850bd544063461a9c1ce3380093d1dc0268980a0761af598ed5cbb5e  tests/unit/reachy/test_core_time_issuer_health.py
```

`git diff --check` exited 0. Production diff is only the required second
observation/recheck/validation/mismatch block. Status is one modified source
and one untracked new test; no other scoped path was changed.

## Self-review and concerns

The implementation captures the original validated integer before reservation,
always reserves with that original integer, re-observes authority after
reservation, rechecks the endpoint immediately, rejects malformed generations
including bool and int subclasses through the existing exact-positive helper,
compares against the captured integer rather than a mutable first object,
propagates denial/cancellation identity, samples UTC only after checks, and
does not retry/reuse a consumed sequence. Existing endpoint, datetime, secure
time, and contract regressions remain covered by the 75-case gate.

Concern retained by design: synthetic checks do not commission a native
synchronized-clock authority, installed clock, Reachy transport, or Phase1;
the task brief explicitly limits this repair to the asynchronous seam.

## Handback

All source and Python/test/static runtime ownership is returned to root. No live
handles, listeners, jobs, or background processes remain. Root must perform the
independent read-only review and fresh final verification required by Step 6.

## Report-only execution transcript amendment

The exact combined 75-node command used for the final gate was:

```text
.venv/bin/python -m pytest -q tests/unit/reachy/test_core_time_issuer_health.py tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_signs_current_endpoint_cert_bound_nonce_once_per_sequence tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_rejects_endpoint_mutation_across_authority_await tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_rejects_endpoint_mutation_across_sequence_await tests/integration/reachy/test_wss_lifecycle.py::test_time_issuer_requires_exact_aware_datetime tests/integration/reachy/test_wss_lifecycle.py::test_server_time_bootstrap_one_proof_then_close_without_dispatch tests/integration/reachy/test_wss_lifecycle.py::test_server_time_bootstrap_success_close_is_bounded tests/security/test_reachy_secure_time.py tests/contract/test_v1_types_and_ports.py::test_core_time_contracts_require_canonical_nonce_and_signature_bytes tests/contract/test_v1_types_and_ports.py::test_core_time_proof_signing_payload_is_the_canonical_unsigned_mapping tests/contract/test_v1_types_and_ports.py::test_core_time_proof_requires_utc_offset_zero_and_publishes_runtime_metadata
```

Available execution output IDs: RED `64dc74` (exit 1), first 75-case gate
`d49f1b` (exit 0), and final fresh 75-case gate `facc2e` (exit 0). The focused
GREEN and scoped static commands completed synchronously without an exposed
output ID; their recorded exit code was 0. Verbatim relevant RED output:

```text
FAILED tests/unit/reachy/test_core_time_issuer_health.py::test_unhealthy_after_reservation_propagates_original_denial
E       Failed: DID NOT RAISE <class 'PermissionError'>
...
FAILED tests/unit/reachy/test_core_time_issuer_health.py::test_healthy_repeated_proofs_have_valid_signatures_and_unique_sequences
E       AssertionError: assert 2 == 4
...
18 failed, 1 passed, 1 warning in 0.94s
```

This amendment was report-only; no tests, source files, or runtime were rerun
or changed, and the prior ownership handback remains in force.
