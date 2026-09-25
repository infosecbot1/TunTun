# Settled-search ordinary-cleanup implementation report

Date: 2026-09-23

## Status

Task 1 of the production blueprint is implemented and frozen. Ordinary turn
close, consent revocation, and privacy-turn revocation now retain settled search
routes. Genuinely proven-unsent cleanup still releases the reservation and
removes the exact route; for consumed-unsent claims it also verifies and removes
the exact consume marker in the same transaction.

The public helper signature is unchanged. This is only the ordinary-cleanup
slice, not acceptance of the full repair. Profile-deletion source destruction,
backup reconciliation, status-index work, and the separately identified
profile-finalizer accounting defect remain outside this release.

## Preserved dirty baseline

Before source edits, the four owned files were copied with `apply_patch` under
`.superpowers/sdd/search-settled-cleanup-ordinary-before/` with repository-relative
paths. Each copy was byte-compared successfully to its live source before edits.

```text
6ae3a65c514e43729bcff82c063f9a15b789e0c6c7e63660c4b05822aa9f5254  apps/core/src/tuntun_core/services/search/route_authorization.py
d7b943c56252fb6c7d587de7f3069dae67202d5ddb5eb9a1edadbdabc95aa2b6  tests/integration/search/test_search_revocation.py
7b698015eceeb537737c235eb9dd1da57f6088208983e6ec7c10b4800a174a60  tests/integration/search/test_search_route_persistence.py
06f2b1754521d72417cfb5fdf3a6cc1681b4df87879e66b71eed5626e358e1fe  tests/unit/privacy/test_route_receipts.py
```

The governing production blueprint was read at SHA-256
`41fcf822450c214d27690c51520134f33669ee07503381b6d7a965e80970b47f`.

## Implemented behavior

- Removed `settled` reservations from the successful ordinary-cleanup
  disposition. The existing exact `search_route_budget_not_proven_unsent`
  sentinel leaves those routes intact.
- Classified removable routes privately as `unconsumed` or `consumed` without
  changing the public helper.
- Enumerated every consume marker in the route scope and every provider call
  colliding on authorization, reservation, or attempt. The consumed branch
  requires one canonical marker and one exact route-bound, usage-free call.
- Required the provider call's request, attempt, authorization, reservation,
  purpose/category, provider, model, request commitment, ordering version,
  state, phase, and terminal timestamp shape to match.
- Required the already-released replay branch to prove the retained cancelled
  call and consume marker rather than accepting a finished reservation alone.
- Deleted the exact consume marker, then the exact route, with row-count fences
  inside the caller's transaction. Marker/call disagreement propagates as
  `search_route_consumption_integrity`.
- Distinguished post-proof mutation ownership loss as
  `search_route_cleanup_integrity`. The outer iterator does not swallow this as
  a non-mutating not-proven-unsent skip, so call-close or budget-release CAS
  loss rolls back the entire unit of work.
- Validated the canonical runtime-setting key against the parsed route identity
  before any mutation.

The tests preserve the real migrated SQLCipher, route persistence/consumption,
provider-call, budget reservation, revocation, privacy-receipt, receipt replay,
and unit-of-work transaction paths. Counterexamples cover missing/stray markers,
stray attempts, crossed calls, already-released replay anomalies, unrelated
marker preservation, old-request replay, failed re-persistence, deletion
failure rollback, and both post-proof CAS-loss points.

## TDD evidence

The initial focused behavioral RED used:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py -q -k "consent_revocation_retains_settled or consumed_unsent_cleanup or proven_unsent_cleanup or already_released_consumed or releases_consumed_unsent or privacy_turn_revocation_retains_settled" -m "not live_cloud and not reachy_hardware"
```

Session `56829`, chunk `295ba1`, exit `1`: `10 failed, 1 passed, 19
deselected, 1 warning in 4.81s`. These were behavioral failures at the intended
production boundaries: settled routes were deleted, consume markers survived
route deletion, integrity anomalies were normalized, replay retained the marker,
and the fake lifecycle retained the marker. There were no setup failures.

After the first production change, the focused set passed: session `17228`,
`11 passed, 19 deselected, 1 warning in 7.94s`.

The later post-proof CAS counterexample was independently observed RED:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_revocation.py -q -k post_proof_cas_loss -m "not live_cloud and not reachy_hardware"
```

Chunk `4784a8`, exit `1`: both `call_close` and `budget_release` cases failed
because the ownership loss was swallowed and no integrity error escaped (`2
failed, 18 deselected, 1 warning in 1.41s`). After assigning the distinct
post-proof integrity error, chunk `f38314`, exit `0`: `2 passed, 18 deselected,
1 warning in 0.73s`. Each case verifies rollback leaves the call started, the
reservation reserved, the marker present, and the route loadable.

The separately owned two-outcome ordinary-close regression had already reached
genuine RED in `.superpowers/sdd/search-settled-cleanup-regression-report.md`.
Its earlier sessions remain terminal and were not restarted: `63633` was the
ledger-offset construction failure, `27586` was the missing registered commit
signal, and `53094` was the first genuine two-case behavioral RED. The final
pre-implementation reproduction was chunk `3ecf0e`, exit `1`, with both cases
failing only at `unknown_search_route_authorization` after receipt reload and
complete accounting equality.

## Final verification

Full required union:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_receipts.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py -q -m "not live_cloud and not reachy_hardware"
```

Session `10853`, chunks `861b2e` and terminal poll `fac94d`, exit `0`:

```text
44 passed, 2 warnings in 24.10s
```

The warnings are the existing LangChain pending-deprecation warning and pytest
assertion-rewrite warning for `tests.fixtures.provider_routes`. There were no
skips or setup failures.

Independent frozen receipt acceptance:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_receipts.py -q -k completed_receipt_survives_ordinary_turn_close -m "not live_cloud and not reachy_hardware"
```

Chunk `ed3470`, exit `0`: `2 passed, 8 deselected, 2 warnings in 2.63s`.
The frozen test file was not edited during this implementation slice.

Static gates:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/route_authorization.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/route_authorization.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/unit/privacy/test_route_receipts.py
.venv/bin/mypy apps/core/src/tuntun_core/services/search/route_authorization.py
```

- Ruff chunk `191d64`, exit `0`: `All checks passed!`
- Format chunk `2296f6`, exit `0`: `4 files already formatted`
- Mypy chunk `b54b13`, exit `0`: `Success: no issues found in 1 source file`
  (plus its existing unused-platform-override note)

An exploratory strict-mypy invocation over the integration test modules was not
a configured source gate and reported 56 existing-style test-harness errors
(untyped fixtures/test doubles and protocol substitutions), chunk `fcccdc`, exit
`1`. No production error was reported; the configured production source check
above is clean.

## Separate diagnostic held outside this repair

At root's request, the frozen
`tests/integration/search/test_search_revocation_accounting.py` diagnostic was
run once at a safe boundary. Chunk `9ba3ba`, exit `1`: `2 failed, 1 warning in
5.59s`. Both cases reached terminal reservation/call state but lacked the cost
ledger row. No production or test file for that separate profile-finalizer risk
was edited, and it was not rerun.

## Final hashes and review artifact

```text
0605dc6e6b161d410e6788fb4e8492c08d0184dceedd5c3e3ecf84988458bcc6  apps/core/src/tuntun_core/services/search/route_authorization.py
034ef7a66fd1133562c228714da5bb636eab6ee7ff251c3a1d7c68c0dcdd6850  tests/integration/search/test_search_revocation.py
325de716233c71ef5288434e97b38a39f328e9ba501036d58237a9c21b49aba1  tests/integration/search/test_search_route_persistence.py
2e9496f0b8a1faf61efc02a1aa2fe97972dda9d95940a9f1db4bfae35e9b6d34  tests/unit/privacy/test_route_receipts.py
5cab023b4071c879dd5b899cd78ed5a076beba8aa3422e17e0f57f3bd894e4fe  .superpowers/sdd/search-settled-cleanup-ordinary-review.diff
```

The review artifact is a 49,299-byte complete unified diff against the four
immutable dirty-baseline copies. Its SHA-256 exactly matches a freshly streamed
concatenation of the four labeled `diff -u` results.

## Boundaries and runtime return

No profile-deletion, receipt-store, identity-repository, migration, backup,
accounting-production, status-index, or other test/source path was edited. Full
profile deletion and backup/source repair remains required and cannot be
substituted by this green ordinary-cleanup slice.

The four owned source/test paths are frozen. The sole Python/SQL runtime lane was
returned to root after the terminal 44-test gate; no further Python/SQL commands
were run after root acknowledged the return.
