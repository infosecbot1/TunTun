# Independent signed-ID selection witness correction review

**Spec verdict: PASS. Quality verdict: PASS.**

The Important signed-ID selection evidence gap identified in
`owner-approval-identity-scope-repair-review.md` is closed by this correction.
No Critical, Important, or Minor finding remains in this one-test increment.
This verdict accepts the bounded witness correction, not all Task3, Phase1,
installed HTTP enrollment, biometric capture, or approval GET work.

## Review basis

Read the complete correction brief, author report, and exact beforecopy-relative
review diff. Compared the current test and its two local helper callers with the
real support selector, selection construction, verifier, and passkey helper.
A second read-only review independently confirmed that the alternate grant-based
selection route can no longer mask a missing signed-ID query.

Verified current test SHA-256:

```text
d611b0906e31b303cd3c67c27875635fae7c0d0585a1b82e41f7699054ba0df2  tests/integration/actions/test_owner_approval_identity_history.py
```

The preserved beforecopy remains
`c164639d06e2ba19d32e3195940ac397990a982561adf2d233756de9a140da98`.
The four frozen scope-repair files still match their accepted review hashes:
`48384cb2`, `6f25300b`, `6744695c`, and `5ec3292c`, respectively, for
`mutation_scope.py`, `identity/runtime.py`, `test_mutation_scope.py`, and
`test_subject_revocation_handlers.py`. HEAD remains
`f779ee813929fdcf142d4adc681d2704c83f3a09`; no HEAD diff was used as this increment.

No tests, collection, imports, SQL, installs, network operations, Git writes, or
source/test edits were performed during this review. This report is the sole
reviewer edit. The author report records final frozen-byte gate session 56435 as
terminal `fc3a70`, exit 0: **3 passed, 1 inherited warning, 8.95s**, plus scoped
Ruff/format success. Root separately reports fresh session 36179 terminal
`946b8c`, exit 0: **3 passed, 5.38s**, scoped Ruff `2ca927` and format `d3f947`
passing, and hash check `2720e3` matching the same `d611b090` bytes. Root confirms
no live test handles remain. These are explicitly attributed execution results;
the reviewer performed source and checksum verification only.

## Why the earlier gap is closed

- `tests/integration/actions/test_owner_approval_identity_history.py:376` creates
  the third grant through the existing real preparation and assertion-verification
  path. The fixture uses a P256 key at
  `tests/integration/storage/test_owner_memory_mutations.py:106`, and `_verify`
  submits an actual signed assertion to the authentication service at `:357`.
  Test lines 377-386 require three distinct grants, no event for the third action,
  and an unconsumed third grant. No grant or authority result is fabricated.
- The helper at `test_owner_approval_identity_history.py:345` returns the actual
  authenticated selection used by `load_approval_support_data`. Its two local
  callers were both updated. Before mutation, lines 390-393 require the first
  signed enrollment ID in `selection[7]`, exclude the third grant from
  `selection[8]`, and positively verify the complete history fixture.
- Lines 397-405 rebind only the first enrollment to that third grant, reload both
  evidence and support data, and reassert those selection constraints. The real
  loader unpacks enrollment IDs and creation grants at
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py:324`
  and has only two enrollment queries, at lines 344 and 345. Its grant query
  therefore cannot retrieve the modified first row.
- Assertions at `test_owner_approval_identity_history.py:411` require both the
  original signed-ID row and the second accepted enrollment, then require the
  original row's exact third-grant value and subject. Removing the signed-ID query
  would now make the original row absent and fail this assertion. The second
  accepted enrollment remains a valid same-subject alternative and cannot satisfy
  the original-ID assertion.
- The unchanged verifier is required to reject the corrupted snapshot at `:414`.
  Its enrollment linkage check at
  `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py:887`
  sees the original signed-ID row but no row linked to its accepted grant.
  Positive verification before corruption rules out a pre-existing invalid fixture
  as the explanation for this rejection.
- The signed event bytes remain unchanged at test line 417, rollback is protected
  by `finally` at line 420, and the complete subject enrollment rows plus original
  event bytes must equal their pre-corruption values at lines 423-424. The helper
  retains its read-only SQL checks and listener cleanup. The module header now
  states the actual private integration-test boundary.

## Findings and acceptance

Critical: none. Important: none remaining in this correction. Minor: none.

The change follows the brief, isolates the intended signed-ID selection behavior,
and preserves real authentication, loader fallback, verifier checks, and rollback
evidence. No production change or new production RED is necessary or claimed.
The prior Important Task3 witness finding is resolved on source review. With root's
reported independent covering gate terminal GREEN on the reviewed hash, this
bounded correction is ready for component acceptance.
