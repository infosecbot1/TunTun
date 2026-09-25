# Shared capture compatibility implementation report

## Status

SOURCE CHECKPOINT COMPLETE for the bounded 14-path Tasks 2, 3, and 5 scope. No runtime, project import, test, formatter, linter, dependency, network, provider, robot, VPN, installed-state, or Git-write action was performed.

TDD RED was supplied by ROOT and was not rerun here: representative `f8ddf9` produced 1 failed / 1 warning in 0.98s at the real start with `PermissionError: search_subject_binding_required`; fixture preparation stopped before the intended malformed-permit oracle.

## Implemented source changes

- `tests/fixtures/search_status_owned.py`: replaced the synchronous inline owner with the prescribed `asynccontextmanager`; retained the existing real process binding; entered `search_subject_capture`; resolved only the real active admission; began the handoff with the captured provider context; removed manual tracker admission; exposed the captured `SearchSubjectSnapshot` as `owner.subject`; retained `_NoResources`, budget authority, status helpers, and separate budget/route `originals` observation.
- All 66 shared `_owner` entries across the 13 prescribed caller files now use `async with`. No local owner, receipt helper, answer fixture, `test_search_status_mutations.py`, or `test_search_status_bridge_transactions.py` was changed.
- `tests/integration/search/test_search_status_route_writes.py`, `tests/integration/search/test_search_status_route_policy.py`, and `tests/integration/search/test_search_accounting_verification.py` now construct route/policy subjects from the real captured subject ID and authority generation.
- `tests/unit/budget/test_boundaries.py` retains Task 4's `search_database` fixture aliases and now makes both explicit admissions multi-turn coherent with `one_turn_context=False`.
- `tests/integration/search/test_search_owned_route_entry_faults.py` now creates two independently genuine subjects/households for the mixed-selection negative, asserts that separation, and selects both routes with `subject_id=None, purpose="web_search"` while preserving the owner-required, zero-write, database-equality, cursor-equality, and no-signal oracles.
- `tests/integration/search/test_search_status_validation_transitions.py` now describes and enters the inline async fixture accurately.

## Diff summary

| Path | Added | Removed |
|---|---:|---:|
| `tests/fixtures/search_status_owned.py` | 33 | 37 |
| `tests/integration/search/test_search_status_budget_writes.py` | 25 | 25 |
| `tests/integration/search/test_search_status_budget_shell.py` | 10 | 10 |
| `tests/integration/search/test_search_status_route_writes.py` | 19 | 19 |
| `tests/integration/search/test_search_status_route_shell.py` | 1 | 1 |
| `tests/integration/search/test_search_status_route_policy.py` | 3 | 1 |
| `tests/integration/search/test_search_status_validation_transitions.py` | 2 | 2 |
| `tests/integration/search/test_search_status_start_replay.py` | 2 | 2 |
| `tests/integration/search/test_search_route_persistence.py` | 2 | 2 |
| `tests/integration/search/test_search_owned_route_empty_released.py` | 2 | 2 |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | 5 | 7 |
| `tests/integration/search/test_search_accounting_verification.py` | 3 | 1 |
| `tests/integration/search/test_search_budget.py` | 1 | 1 |
| `tests/unit/budget/test_boundaries.py` | 8 | 4 |

## SHA-256 before / after

| Path | Before | After |
|---|---|---|
| `tests/fixtures/search_status_owned.py` | `0fbbad20289aad7b031d7b40e04674c6f9afed33a4b2eb3d4730b767b0a7fa5f` | `2ffc9b351dd82cfc7e6422e07b289b1f002f6f09c8aae6268477f493646f0f49` |
| `tests/integration/search/test_search_status_budget_writes.py` | `6342b12bdbbc696a720c08305040761fec99d4098e9ef9b439fc0ac42e27448a` | `844056c410c358a475b7e1b54825fdc99d8a3a97db6160fda85216aa4761dc49` |
| `tests/integration/search/test_search_status_budget_shell.py` | `d54ced28b64aaab8cfc645fb1d40668189aae35f06fcae10de2a5ce14e31838c` | `3d35ab1b03e1f159d7aee64dc024ca050ab1a0b1cdd24bfe153c499c9bdb6690` |
| `tests/integration/search/test_search_status_route_writes.py` | `1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f` | `5ed9c3a8bb3ae75847076caae80b353c551aee58d68ec81abf8a6123c6166fdc` |
| `tests/integration/search/test_search_status_route_shell.py` | `aabeaf312347aadf354196bf7475cc358728b4c0e6286e2218a6ba8864f6bf3b` | `63fb10c77824337a579a07a8fda23fd1861ef0dc4bf9d72167a5c6f79ebf6183` |
| `tests/integration/search/test_search_status_route_policy.py` | `76ceff8b4b124a90afa682617cfbd38823cb0fc02a85a925e0f37cea9b867969` | `c555981c7c4a4e379d5f1e33916dee996a6db8e352d517bbc124fbfa7bfa6c81` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503` | `327d9777f8cb7be23c4fb4449dfc05f413ee2335dc4bd8902c66ffa9266035fb` |
| `tests/integration/search/test_search_status_start_replay.py` | `ce05cf6a144dc08ebac8a426bee00e48380e7f90b206b08f0084f07cde032680` | `e9a416ff86514545d7e424ef312cb487fb86b15dc6cce9de27cdde2384ec9882` |
| `tests/integration/search/test_search_route_persistence.py` | `d6a6a182d8836717219bc0cae3802c016f567f99655a577b413a2bcda37a9598` | `c48bb771160f41038b5a4862a43523deccfddc71323e07e5145aa9d114d79178` |
| `tests/integration/search/test_search_owned_route_empty_released.py` | `6c02bcec8aab08d343fa63242aac2e4e91264eb461228d3844ace6ce66447b7c` | `7c84f0ee954f73686357af829f1a0c84031536709027d311230f38feac7da7ed` |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | `dd70eaa7751ff0d8a3dd7c242d44d7055c2189740cd20cd1e1a2ed28d47fe9dc` | `d13913bf2e0cc9681e052ea44556db09b7647c37454f209b04491ca57ee7be28` |
| `tests/integration/search/test_search_accounting_verification.py` | `0dba713e33dd6a17d2ebb23128c2d7d64ca0873a177e23d31d75b0e602a6a53f` | `8753f79cd1400bd81d4eda9b6302d3f418265fc9d7baa258ad93fa6123a76d65` |
| `tests/integration/search/test_search_budget.py` | `d1b22e023a0aa6d8997d20b6725cc38b6ee1e6a760cbf2feaa6816f6c6be0a88` | `cf9e85ac6f23e55f3eec05c11f9198cdfd6cd16a54b900f4cb9082f36e5e265c` |
| `tests/unit/budget/test_boundaries.py` | `db27979ea847e14cb43e5e1ea772313d50932c5d7e2306a0bb52416b598c703c` | `93295c64a8c9071e47dbe772fc0fca17903b3041c552ee588bb09e4b60333b2e` |

The 14 beforeimages under `.superpowers/sdd/shared-capture-before/` were read only and not modified.

## Source-only self-review

- Confirmed zero remaining synchronous `with _owner(` entries in the 13 prescribed caller files and 66 async entries.
- Confirmed the capture helper is passed the same process-bound database, bridge, tracker, admission, and observation list; the helper retains its own setup originals separately.
- Confirmed no manual `tracker.admit_turn`, synthetic subject snapshot, positive sidecar/current/status row, manual retirement, local-owner broadening, or production-policy relaxation was introduced.
- Confirmed `_NoResources` remains the cleanup tripwire and all caller bodies/finalizers, financial assertions, cancellation assertions, source assertions, and immutable-input assertions are unchanged except for the prescribed owner entry, real subject values, and mixed-selection changes.
- Confirmed Task 1 database lifetime/process binding and Task 4 factory aliases remain in place.

## Concerns

No source mismatch was found in the owned scope. Runtime behavior and formatting remain deliberately unverified here. Any real original-drain or sticky teardown mismatch must be reported by ROOT's finite gates; this source checkpoint does not bypass or relax it.

## Unrun finite gates (ROOT-owned)

Production baseline, not run:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_process_binding_baseline.py
```

Representative shared-fixture gate under ROOT's 180-second process-group bound, not run:

```sh
.venv/bin/pytest -q \
 tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose \
 tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation \
 tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one \
 tests/integration/search/test_search_status_budget_writes.py::test_malformed_actual_ownership_rejects_before_any_source_insert \
 tests/integration/search/test_search_status_route_writes.py::test_wrong_authentic_owner_or_forged_capability_rejects_without_source_write \
 tests/integration/search/test_search_status_start_replay.py::test_exact_record_and_start_identity_rejects_without_read \
 tests/integration/search/test_search_accounting_verification.py::test_real_success_reopens_in_caller_uow_without_writes \
 tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
```

Scoped Ruff checks for every changed source file, not run:

```sh
.venv/bin/ruff check <each changed source path>
.venv/bin/ruff format --check <each changed source path>
```

The main durable plan's strict mypy, cancellation, source-integrity, local-helper, and whole-slice gates also remain ROOT-owned and unrun.
