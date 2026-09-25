# Profile search integrity callers — HELD source preparation

2026-09-23. Prepared by `/root/receipt_financial_drift_preparation`. This is an
unapplied, single-target test migration, not runtime proof or final acceptance.

## Artifacts and authority

- Brief: `search-integrity-callers-preparation-brief.md`, SHA-256
  `253d4be49bd4afb2a18f6446d59b4db8eaffbe39ac3bafebfccdc90565ab6246`.
- Fully read downstream map: `search-receipt-downstream-callers-source-map.md`,
  SHA-256 `088ae9572886cdfd82ff8cfa13b564c9896aeb4947601100b43b5f15db0df14f`.
- New unapplied artifact: `.superpowers/sdd/search-integrity-callers-prepared.patch`,
  SHA-256 `3ac9b7539403e6d713d8d5c369eb0777aabb7eb882731ffa0ae36dba065aee8b`.
- Sole patch target: `tests/integration/data_lifecycle/test_profile_search_integrity.py`,
  still unchanged at SHA-256
  `6ed1d806c61d7e95d2af8b533a953bc7805f9a9952924e9e0384a3f18bebc305`.

Only the new patch artifact and this report were authored with apply_patch. The
actual importable target, all shared helpers, production, earlier transferred
receipt/financial artifacts and all other files were not edited. The full target,
brief, downstream map, answer-path implementation brief, adopted receipt retry
adjudication and signing amendment were read. Actual helpers and relevant current
production contracts were inspected as source before use. TDD/testing-anti-pattern
guidance is applied to genuine evidence; RED/GREEN remains unperformed.

No patch application, Python/import/collection, SQL execution, tests, statics,
network/install, installed-state access, process action, Git write or child-agent
action occurred. SQL in the artifact is unexecuted test source. Full patch was
read back in contiguous ranges 1–230, 231–510, 511–790 and 791–EOF. Source inventory
and hashes are observations only; no syntax/application/test result is claimed.

## Genuine source construction and lifetime

The obsolete `_settled_receipt` return-and-drop helper becomes a local async
context manager `_source_chain` with explicit `unconsumed`, `settled` and
`receipt` stages. All stages require genuine ownership; the stage selector is not
an optional-authority or installed-schema compatibility fallback.

Each caller enters existing `_lifetime` in its own test task, on a lightweight
view containing the exact existing `async_uow_factory`. `_lifetime` invokes
existing `_owner` and retains that actual record/body until the entire test's
corruptions and read-only assertions have finished. No owner is returned after
closing; no new async fixture task owns the body. Receipt originals are tracked
by returning the actual factory originals, not proxies or wrapped transactions.

The genuine chain reuses these existing source contracts:

1. `_route(..., consume=False)` calls owned `_reserved_route`, whose `_ready`
   performs real reviewed-provider setting installation and real repository
   `install_legacy_index_in_uow`, start and decision commit/full-exit/ack. It then
   genuinely signs/reserves, seals/persists route+current/index and publishes the
   actual plan. `handoff.answer` reaches ANSWERING/no-plan in the same task.
2. Unconsumed stops there. Actual accounting confirms reserved/not-claimed and
   absent call/ledger; receipt is absent. No consume or synthetic terminal source
   is introduced.
3. Other stages acknowledge genuine first-pass entry **before** actual consumption.
   The canonical route is consumed in a real committed/full-exited original;
   existing `_advance_accounting` performs actual mark-sent, invocation-starting,
   signed usage finish and settlement. Actual `_validation_sources` requires
   settled/finished/succeeded accounting and receipt absence. `_accounting` supplies
   the ledger ID and charge: the returned presentation-only namespace contains
   those verified fields, never guessed finance or a fabricated verifier result.
4. The settled/no-receipt branch stops without validation/receipt binding and
   proves its live status remains first-pass with both flags false. The receipt
   branch retains the acknowledged first-pass key/revision, issues actual
   validation with exactly the verified source tuple and checks the fence before
   genuine commit/full-exit/ack.
5. After separating preparation time by one second, original receipt `_draft`
   and writer-owned `_store` are used with required actual facet/repository. The
   existing signing `_prepare`, `_record`, `_outcome` and `_assert_bound` assert
   genuine read exit, sealed input/fence, committed record exit/ack, exact expected
   bytes, source/current/index binding, answered/validation-true/cleanup-false,
   and retained original admission. Added ledger/cost equalities use actual proof.
6. Before yielding, no cleanup or status attempt is active and every tracked
   original has fully exited. There is no positive status write after yielding
   into corruption/read-only checks. The existing lifetime finalizer only drains
   resources and ends the body; it is not D cleanup success, retirement, deletion
   of a current pointer or permission to admit a replacement.

These are deliberately **bounded repository/source-integrity fixtures**, not
policy, identified-speaker, consent, probe or live-provider permission evidence.
The reused repository route helper has synthetic subject/consent identifiers;
its existing runtime-provider identity fixture is not relabeled as real account
authority. No new fake identity/probe/privacy stack is constructed. The original
provider fixture names, factory and August 27 clock remain; the legacy
`provider_reviews` arguments stay present but confer no positive authority in the
new helper. Owned reserve uses actual SQL-reviewed evidence. This module does not
assert the old helper's numerical 11/7 token usage; it uses the existing repository
helper's genuine signed 1/1/1 usage and its genuine quote/settlement, with all
original integrity/source-byte assertions retained and actual cost binding added.

The mixed-source test nests two `_source_chain` lifetimes using the same factory,
clock and budget evidence but distinct genuine owners/households/turns. No sealed
factory facade is re-registered. The second installation validates the still-good
first chain; only after both receipts are fully acknowledged is the original
mixed-source corruption performed. No source or current pointer is deleted to
mint either owner. Neither chain is positively mutated after corruption.

## All original functions and parameters

Twelve original functions remain, yielding 20 intended cases. Ten source-family
functions appear as matching removed/added definitions; the classifier is
unchanged and the empty family has only its additive status-aware expectation.
All six two-value source parameterizations retain their original values and
order, as do all three classifier inputs. Existing fixtures are retained.

| Original function | Cases | Preserved assertion and migration |
| --- | --- | --- |
| `test_statement_classifier_rejects_unclassified_write_prefixes` | 3 | DELETE, comment-prefixed UPDATE and WITH-prefixed DELETE remain unknown; classifier and test unchanged. |
| `test_empty_search_graph_passes_without_changes` | 1 | All five original source categories remain explicitly empty; all three operation tables are additionally empty. Exact real migration coverage singleton is asserted field-for-field; full nine-category before/after equality and SQL trace remain. |
| `test_genuine_target_settled_graph_is_retained_evidence` | 1 | Genuine acknowledged receipt; exact `profile_search_evidence_retained` for its subject and no mutation. |
| `test_target_route_without_receipt_is_found_independently` | 2 | Both marker kept/removed cases use genuinely settled owned route, no receipt. Existing non-null ledger and retained-versus-integrity reasons remain. Added explicit receipt absence precedes intentional marker deletion. |
| `test_valid_receipt_without_route_or_marker_is_orphan_unassignable` | 1 | Real receipt before exact one-row route/marker deletion; unrelated-subject assertion and exact `profile_search_receipt_orphan_unassignable` remain. |
| `test_malformed_or_wrong_key_receipt_is_integrity_failure` | 2 | Both original malformed body and wrong receipt key one-row mutations remain; exact unrelated-scope `profile_search_receipt_integrity` and byte-preserving failure check. |
| `test_valid_shaped_receipt_with_mixed_genuine_routes_is_integrity_failure` | 1 | Both real acknowledged chains, distinct subject/household/turn assertions, exact two route/reservation/ledger tuples, experimental two-pass model validation and canonical mutation remain; exact integrity reason/no mutation. |
| `test_receipt_referenced_route_requires_exact_marker` | 2 | Original missing marker and expiry-plus-one-second corruption remain, including precise operation/scope/attempt selection; exact unrelated integrity reason. |
| `test_orphan_consume_marker_is_unassignable_regardless_of_expiry` | 2 | Real receipt before original route/receipt removal; both live and now-minus-one-second marker cases remain; exact consumption-orphan-unassignable reason. |
| `test_complete_unrelated_graph_passes_and_preserves_exact_source_bytes` | 1 | Subject inequality, original all-categories-nonempty assertion and full byte equality remain. Nonempty now covers all nine categories, not a permitted-empty substitute. |
| `test_bound_search_call_without_marker_or_receipt_still_requires_integrity` | 2 | Original marker/receipt deletions, optional changed request ID with revalidated canonical route, and exact integrity reason retained for matching and mismatched calls. |
| `test_genuine_unconsumed_route_is_retained_only_for_its_target` | 2 | Owned route stops before consume; original exactly one route/reservation, reserved state, empty marker/call/ledger and subject inequality remain. Target rejects retained evidence, unrelated passes; added explicit absent receipt and full nine-category equality. Original successful reservation assertion is retained in reused `_reserved_route`. |

`_mutate_one` remains byte-unchanged, including rowcount exactly one, cursor close,
None return and real commit. `_delete_route`, `_delete_marker`, `_delete_receipt`,
`_route_key`, `_statement_class`, `_require_integrity_with_read_only_trace` and
`_assert_pending_without_mutation` remain unchanged. Thus every existing source
integrity reason still flows through the same exact exception-args check and
observed-SQL no-unknown-statement assertion, not constructor/owner failure.

## Additive status evidence

`_source_snapshot` retains every original query/column/order and adds full rows
from `search_status_coverage`, `search_status_household`, `search_status_current`
and `search_status_route_index`, each deterministically ordered by its actual key.
Every existing before/after snapshot comparison therefore covers all nine
categories, including intentional source corruption with unchanged projections.

Root explicitly confirmed the empty-family expectation. Migration
`0023_search_status_lifecycle.py:55–61` creates an incomplete singleton even with
no search source graph. The test now requires exactly one row whose named fields
are `(singleton=1, projection_version=1, writer_protocol_version=1,
state='incomplete', admission_baseline=0, installed_route_count=None,
installed_receipt_count=None)`. It neither installs coverage for the empty test
nor skips coverage evidence. All eight actual source/operation collections remain
empty and the entire nine-category snapshot stays equal after the read-only call.

## Dependencies and limitations

The recipe depends on the current writer-applied mandatory `_store` signature and
existing owned route/budget/validation/signing helpers at the hashes below. It
does not depend on the other preparer's pending accounting migration. `_draft`,
`_excerpt` and `_settled_route` definitions in the shared receipt module are not
edited; this patch removes only the integrity module's obsolete `_settled_route`
import/use. Earlier frozen artifacts are not rewritten.

Source inspection found an authentic recipe for every requested integrity family;
none was omitted as impossible, skipped, xfailed, catch-passed or replaced with an
owner/signature error assertion. This is not proof that the unapplied artifact
imports, applies, collects or passes. Sole writer must classify preparation errors
separately and must not relax the genuine source assertions to obtain green.

The source-integrity service currently performs a bounded source-graph read and
retained-subject check (`data_lifecycle.py:2789–2802`,
`route_authorization.py:1170–1179`), not installed status cleanup/retirement.
Status snapshot preservation extends no-write proof; it does not repair dangling
projections intentionally produced by corruption. D completion, profile deletion,
source-removal projection integration, pending-reconciliation fixtures,
same-household replacement, predecessor history, full identity/privacy/probe
composition and broader B2+C/Phase1 acceptance remain separate requirements.
Nothing in this artifact grants runtime/external authority or waives those holds.

## Observed hashes — not a final production freeze

Other files may change under the sole writer. Recheck current contracts before
application; these observations are not a claim to freeze another owner's work.

| Source | SHA-256 |
| --- | --- |
| `tests/fixtures/search_status_owned.py` | `e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8` |
| `tests/integration/search/test_search_status_budget_writes.py` | `fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85` |
| `tests/integration/search/test_search_status_route_writes.py` | `1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503` |
| `tests/integration/search/test_search_status_receipt_signing.py` | `ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584` |
| `tests/integration/search/test_search_receipts.py` | `efa31f780dcec0c67c3545f3724a2c9b65fc0e03849ba84d983f0b703ed4bc04` |
| `tests/fixtures/provider_routes.py` | `4339993134a0a6875ac8b2bb364ef743f30ee1eed51c740f68e7162cc1558756` |
| `tests/fixtures/provider_egress.py` | `890f3b2c41cc8b81d8fa044c303aaac6c571fd86dc938b3005c9123174e5458a` |
| `tests/fixtures/budget.py` | `2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2` |
| `apps/core/src/tuntun_core/services/search/receipts.py` | `18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c` |
| `apps/core/src/tuntun_core/services/search/route_authorization.py` | `5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba` |
| `apps/core/src/tuntun_core/services/search/operation_handoff.py` | `15f096c1f185c8f5c3ae3548953f48860ce90f4eb0f424ddda8fe3967f9e35b0` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py` | `f634038efbb122626abba4b0d5c33a34122ce05e57bb4f3847538ed1ee4ff437` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` | `9ce7bfc615f3a40cb46d31ca636a91d4b26dc24509b4a696abfa18d68848fb54` |
| `apps/core/migrations/versions/0023_search_status_lifecycle.py` | `63a1e7bd9719699382c15034adea47f1ce557be1eb6c3a9e51a737d65327be92` |

## Handback

Root must read and explicitly transfer this HELD patch. Only the sole writer may
verify target identity, capture its before-image, apply using apply_patch, format,
run static checks, import/collect or execute. Intended whole-module command,
**not executed here**:

```sh
.venv/bin/pytest -q tests/integration/data_lifecycle/test_profile_search_integrity.py --tb=short
```

The full patch/report are read back and hashes returned separately on freeze.
No RED/GREEN, final-byte runtime result, D success, complete B2+C or independent
acceptance is claimed. Preparation ownership ends at handback; no further edits.
