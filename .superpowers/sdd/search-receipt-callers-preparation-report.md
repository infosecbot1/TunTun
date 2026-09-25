# Original receipt caller migration — HELD source preparation

2026-09-23. Prepared by `/root/receipt_financial_drift_preparation` under
`search-receipt-callers-preparation-brief.md` SHA-256
`4bfa60656811b54708f9dd6ef613e202bbbc0540cb4b8921b263bce1064ec95c`.

## Artifact and unchanged target

The complete **unapplied** apply_patch delta is
`.superpowers/sdd/search-receipt-callers-prepared.patch`, SHA-256
`afe95f9c7492457026f3565971cd5c537557e2f6042e430977fbaed0f9078adb`.
Its sole target is `tests/integration/search/test_search_receipts.py`.
Both that actual target and its complete before-image at
`.superpowers/sdd/search-status-answer-path-before.oPuPtU/tests/integration/search/test_search_receipts.py`
remain SHA-256
`3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0`.

Only this report and the new patch artifact were authored for this task. The
patch was not applied, imported, collected, formatted, statically checked, or
executed. No Python, SQL, tests, runtime, network, installed-state, Git write,
process action, or child-agent action was performed. SQL appearing inside the
unapplied test delta is proposed test source, not an executed command. TDD and
testing-anti-pattern guidance informed the real-evidence assertions; there is no
RED/GREEN claim and no full B2+C or independent final acceptance claim.

## Real helper and ownership construction

`_owned_receipt_case` enters the existing answer-shell `_case` using a local
import, preserving that helper's one genuine admission/route/consumer/provider/
signed-usage/settlement/validation/ANSWERING graph. It installs the original
receipt root/key configuration on that same fixture's repository, worker facet,
factory, and orchestrator. It does not mint a replacement owner. `_store` now
requires keyword-only `status` and `status_repository`; no optional fallback is
provided. Native original tracking and existing signing helpers supply actual
preparation, record, resume, rollback/commit/exit/ack observations. Only existing
fault-injection/observational helpers are used, not positive verifier doubles.

The shared `_settled_route` definition and body (original lines 93–220) are not
included in any edit hunk: they remain byte-for-byte unchanged. `_draft` and
`_excerpt` definitions/bodies are likewise untouched. Deleted old test calls to
those helpers do appear in the test-tail replacement. `_accounting_snapshot`
also remains unchanged. The target itself was rehashed unchanged after artifact
authoring. Full patch readback, with a separate read of the initially truncated
middle retry section, and readback of both final corrections were performed.

## Exact original test mapping

All nine original function names remain. The ordinary-close parameterization
still contains both `answered_with_citations` and `no_accepted_public_sources`,
giving ten intended cases. Patch source inventory shows nine removed and nine
added test definitions, and one matching removed/added parameterization.

| Original test (unchanged name) | Retained assertions and adopted API mapping |
| --- | --- |
| `test_receipt_reopens_real_settlement_and_persists_only_commitments` | Genuine same-graph preparation/write/committed exit/ack/binding; route, reservation, ledger, actual cost, request commitment, source/citation counts and load equality retained. All original raw query, answer, first-pass, source-text, title, and URL nonpersistence assertions retained. |
| `test_receipt_retry_is_idempotent_but_changed_result_conflicts` | Genuine post-INSERT SQL failure produces rollback/exit/ack with sealed expected bytes retained. After clock expiry, explicit same-owner resume commits through real native-exit lost delivery without preparation/time/provider/reasoner reentry. Repeated explicit committed reads return the exact original source with zero writes/claim/bind/ack. Changed answer and changed first-pass commitment each fail `search_receipt_draft_binding` before a new original transaction; source and cursor remain unchanged. This replaces obsolete implicit equality adoption, not its idempotency/conflicting-result intent. |
| `test_completed_receipt_survives_ordinary_turn_close` | Both decisions retain actual successful ordinary close, persisted receipt equality, full accounting equality and canonical issued-route equality. Uses real lifecycle/outbox/effects/worker on the existing owner; actual body/status suspension and producer-quiescence signal only after awaited producers/native originals, no active status attempt, successful finished provider call, and empty outbox. No periodic worker is launched. Resource assertions run in `finally` without swallowing close failure; successful continuation additionally requires stale-owner resume rejection, CLOSED/no lease and actual cleanup-complete cursor. |
| `test_receipt_rejects_forged_unknown_and_unsettled_routes` | Real first-pass-owned graph is genuinely finished but not settled; zero ledger is asserted and actual preparation rejects it. The same graph is then genuinely settled and transitioned through retained first-pass fence into validation. Forged review, forged experimental-parent binding and unknown route are rejected without state changes. |
| `test_receipt_rejects_expired_transient_excerpts` | Actual trusted clock advances eleven minutes before original-draft preparation; genuine expiry rejection leaves source/cursor unchanged. |
| `test_receipt_enforces_decision_source_and_usage_evidence_bindings` | Original decision/source mismatch and duplicate-source rejection retained. A genuine permit is prepared before all three original provider-usage fields are nulled; final owned write reopens and rejects missing evidence, with actual rollback/exit/ack and no receipt write. |
| `test_receipt_rejects_matching_forged_terminal_usage_evidence` | Genuine permit precedes the original matching fake usage JSON/key/HMAC changes in both call and ledger. Both row counts are asserted; final write rejects through actual financial verifier, rolls back/exits/acks, performs no receipt write and preserves postfault state. |
| `test_receipt_records_zero_source_limitation_without_private_bodies` | Same original zero-source limitation draft, decision and zero counts; genuine owned/sealed record and binding, plus explicit private-text nonpersistence. |
| `test_receipt_writer_has_no_caller_supplied_settlement_or_cost_seam` | Exact `self,draft,handoff,record,ownership` signature, required keyword-only ownership fields and required draft enforced; original forbidden settlement/cost/signature draft fields retained. No loose subset or optional-ownership acceptance. |

The unsettled case deliberately expects `accounting_unavailable`, not the old
terminal-settlement wrapper: current `_prepare_input` first invokes persisted
receipt verification (`receipts.py:971`), whose absence path still verifies
accounting and requires settled/succeeded (`receipts.py:173–195`). The genuine
finished-unsettled graph is rejected there before receipt shape/terminal binding.
The later final-write missing/forged-usage cases still require the actual
`search_receipt_terminal_settlement` rejection. No malformed finance is used as a
substitute for the separately held coherent same-ID financial-baseline tests.

## Known unfulfilled prerequisites — no waiver

The successful ordinary-close cases are expected to expose the known missing D
completion, if unchanged when the writer runs them. Actual
`operation_handoff.py:582–636` drains resource cleanup, calls `finish`, and raises
`search_status_pending_recovery` when mandatory durable completion is unavailable.
This is source evidence, not an observed test result. The delta neither catches
that failure as success nor skips/xfails it, fabricates slot retirement, switches
graphs, or removes original resource-preservation expectations. Parent explicitly
approved the same-graph lifecycle and genuine producer-suspend/status-suspend/
quiescence sequence; successful durable cleanup remains required.

Changing the shared `_store` signature has real downstream prerequisites outside
this one-module patch. At observed source, direct obsolete `_store(...).record`
usage remains in:

- `tests/integration/search/test_search_accounting_verification.py`: helper
  import at line 31; receipt calls at 56, 368, 521, 546, 577 and 592.
- `tests/integration/data_lifecycle/test_profile_search_integrity.py`: import
  at 14, store/record at 61–62; shared `_settled_route` usages also at 53 and 259.
- `tests/integration/data_lifecycle/test_profile_search_transaction.py`: import
  at 38, store at 125 and record at 160.

Each requires genuine owner/facet/repository/sealed preparation and continuation
migration, not fallback parameters. Root is separately mapping these downstream
callers. Shared `_settled_route` remains used by predecessor/deletion/revocation
paths, including `test_search_revocation_successful_replay.py`; its existing
obsolete authorization/reservation seams are not repaired or purported verified
here. `test_delete_backup_no_resurrection.py` also imports `_draft`. Preserving
helper bytes/semantics avoids silently broadening this preparation, but does not
make these downstream modules compatible or validated.

## Observed source hashes (not final writer freeze)

The following are source observations during this isolated preparation. Writer
may change disjoint files concurrently; revalidate before application/runtime.

| Source | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_status_answer_shells.py` | `5cef9f7aa82e39458f05b7131190d403f14dd2aef2461e69d135acfff4318364` |
| `tests/fixtures/search_answer_path.py` | `d1f338d45d8016e802021da5de98fcbb4a2e913cfe166c06487ee8663fe94e2a` |
| `tests/integration/search/test_search_status_receipt_signing.py` | `ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584` |
| `tests/integration/search/test_search_status_receipt_integrity.py` | `0a355bc86e35c9102632730b17df08a8a7f42e553fe97c9f6a0bc6711ad5d3d0` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503` |
| `apps/core/src/tuntun_core/services/search/receipts.py` | `18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c` |
| `apps/core/src/tuntun_core/services/search/operation_handoff.py` | `15f096c1f185c8f5c3ae3548953f48860ce90f4eb0f424ddda8fe3967f9e35b0` |

## Sole-writer next step

Root reads and authorizes transfer. The writer verifies the original target hash,
captures its before-image, and applies this artifact using apply_patch. Only that
writer may format, run static checks, import/collect or execute it. Intended
focused runtime command, **not executed here**:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_receipts.py --tb=short
```

Classify constructor/import/fixture/syntax mistakes as preparation defects, not
behavioral RED. Classify any genuine D failure separately without waiving either
ordinary-close case. This handback releases no other held source, production
scope, external action, or broad final-acceptance gate. The two preparation
artifacts are frozen on handback; subsequent ownership belongs to root/writer.
