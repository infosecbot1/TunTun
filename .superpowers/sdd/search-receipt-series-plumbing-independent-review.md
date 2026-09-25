# Receipt-series prerequisite plumbing — independent review

Spec verdict: **PASS for the deliberate pre-RED five-file stage**.

Quality verdict: **PASS; no actionable source defect identified**.

Compared the complete five-file delta with
`receipt-series-integration-before/` and the exact allocation recipe in
`search-capture-series-custody-correction.md`. Inspected the changed helper
contexts and unchanged pre-entry retention in `_attempt`/`_stores`. Independently
computed the final five hashes; they match ROOT's formatted freeze. This reviewer
did not author these edits or run Python, imports, tests, lint, formatting, Git or
network operations. ROOT reported format/lint PASS; no runtime proof is claimed.

## Findings and evidence

No blocking or nonblocking source findings in the requested stage.

- `tests/fixtures/search_status_owned.py:80`: `_setting` selects the explicit
  factory with `is None` semantics; SQL and commit remain unchanged.
  `_commit_status` (`235`) selects its original the same way, with no added
  owner-list append. Existing bind/commit/acknowledgment/cursor/native-exit
  assertions remain intact. `start_deciding` (`254`) uses setup custody for the
  legacy index and forwards operation custody to **both** start and decision
  `_commit_status` calls. `_Owner`, captured subject and `_owner` are unchanged.
- `tests/integration/search/test_search_status_budget_writes.py:186`: only
  `_ready` changes. Provider-review `_setting` receives `setup_factory`, and
  `start_deciding` receives both factories. `_reserve`, guard allocation,
  database finalizer, snapshots and all test assertions remain unchanged.
- `tests/integration/search/test_search_status_route_writes.py:189` and `268`:
  `_reserved_route` forwards both factories. `_adapter` calls the explicit
  factory before appending to its separate local observation list, then supplies
  that wrapper to the real adapter. Renaming the inner function to `factory`
  avoids shadowing the optional parameter. No shared append or allocation is
  duplicated; default local-list behavior and all route fields are preserved.
- `tests/integration/search/test_search_status_validation_transitions.py:106`:
  `_route` forwards both factories to reservation preparation, forwards operation
  custody to `_adapter`, and uses it for consume. The original finally transfer
  remains on the default path only; an explicit retaining factory already owns
  that shared insertion. Thus no post-entry transfer substitutes for explicit
  custody and no double append is introduced. `_advance_accounting` (`270`)
  selects one factory and passes it to **both** provider-call and redaction
  repositories without changing any stage branch, guard operation, evidence or
  settlement. `_validation_sources` (`316`) retains its read through the selected
  factory while preserving native rollback and every source assertion.
- `tests/integration/search/test_search_status_receipt_signing.py:91`:
  `_validated` forwards the two factories through route preparation and the
  operation factory through accounting and source reads. Both `_attempt` calls
  remain unchanged. `_assert_bound` (`204`) accepts the new keyword but its final
  read intentionally still uses `database.factory()`. This is the expressly
  authorized behavior-specific RED seam, **not** a missed implementation finding.
  Its signing, canonical JSON, selected-row, full current/index, context and
  native rollback assertions are untouched.
- Full diffs confirm `_attempt` (`validation:162`) and `_stores` (`signing:113`)
  are unchanged: each still allocates the actual database original and appends
  once to shared owner custody before entry. `_stores` separately appends once
  to its local list. Neither path was given an additional retaining factory.

All added factory arguments are keyword-only with `None` defaults. Factory
selection uses `is None`, not truthiness. Existing callers omitting them retain
the same allocations and local/shared list behavior by source inspection; this
does not replace runtime count/default-path compatibility checks. No factory
proxy/replacement, production edit, SQL alteration, scope/fault reset or helper
cleanup change appears in the five-file delta.

## Qualification boundary

This approval covers prerequisite plumbing only. The changing bridge/probe/parent
paths were intentionally not reviewed. It does not approve all-eight integration,
the actual weak caller, full allocation-entry audit, receipt acceptance or GREEN.

After their separate freeze, the child must reach the genuine committed receipt
and fail **at `_assert_bound`'s unretained original before native entry**. An earlier
signature, captured-owner or lifecycle failure is not custody RED. Only after
that evidence should the final-read factory selection change for GREEN. The
targeted fault/real database refusal, complete passive entry audit, all six caller
bodies/eight cases, and unchanged upstream count/default behavior remain ROOT's
qualification responsibilities.

## Frozen SHA-256

| Path | Reviewed pre-RED SHA-256 |
| --- | --- |
| `tests/fixtures/search_status_owned.py` | `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0` |
| `tests/integration/search/test_search_status_budget_writes.py` | `2d2aaf4acc28efd112ac40a46aeb7d485ce22c60038fe78a3a0535df61d989ba` |
| `tests/integration/search/test_search_status_route_writes.py` | `cd6e44037534521a2a4e4fb801122e08a0fa4e3e1561a86031b8338592b9eb43` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `a4f1a062fc07d8e140cacbb64b9b789103cd38fefafdcc2a33b2af513b388515` |
| `tests/integration/search/test_search_status_receipt_signing.py` | `b2b63625cfd6a15210804bbcae8d8ee33e9e9d98bbf5f786f5e778f186ca33f1` |

Beforeimage hashes, in the same order:

- `d00c915034c012a607822e625637e698a4047f784a1414ceb6b682c782da3fcd`
- `6872017a4d23d1e764a14190c30defda57a5f351f2297d2806376fdc46db8dc2`
- `507680b4c7d4a0d6c458377e1e5062cb5a6a2f48b20d7887265bb32c8acf225a`
- `ecdcfc37226065b3f5443ccf2235a23528870008322a4640090dc3c2536a9e3d`
- `dec5f3507f032b8b0ba9aa7f50e7dea23c9a3fd7563bdf7a4b48e9877619b0f8`
