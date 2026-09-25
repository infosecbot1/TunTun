# Receipt coherent financial drift — source-only preparation

2026-09-23. HELD. Exactly one new test module and this new report were authored.
No existing file was edited. No Python, import, collection, SQL, test, static
check or other runtime was performed. No children, Git writes, installation,
network, credentials, process discovery, robot/native capture or cleanup action.
/root/answer_path_implementation remains sole runtime owner. Root must fully
read this handback and explicitly transfer runtime before this module is imported
or collected. Source preparation is neither RED/GREEN nor C acceptance.

The financial-drift brief, entire original receipt preparation report, signing
amendment and root adjudication were read. The entire current signing module and
the referenced genuine owner, validation, accounting, evidence and guard paths
were read. TDD and testing-anti-patterns skill/reference were applied to keep the
oracles on real production behavior; their runtime RED/GREEN steps are deferred
by the explicit source-only instruction, with no claim that they occurred.

## Authored matrix and handoff command

New HELD source:
`tests/integration/search/test_search_status_receipt_financial_drift.py`.

One parametrized test authors exactly eight cases:

| Decision | Baseline field | Stage |
| --- | --- | --- |
| answered_with_citations | settled_at | before_first_record |
| answered_with_citations | charged_micros_sgd | before_first_record |
| no_accepted_public_sources | settled_at | before_first_record |
| no_accepted_public_sources | charged_micros_sgd | before_first_record |
| answered_with_citations | settled_at | committed_delivery_lost |
| answered_with_citations | charged_micros_sgd | committed_delivery_lost |
| no_accepted_public_sources | settled_at | committed_delivery_lost |
| no_accepted_public_sources | charged_micros_sgd | committed_delivery_lost |

Intended exact command, ONLY after root transfer to the sole runtime writer:

```text
.venv/bin/pytest -q tests/integration/search/test_search_status_receipt_financial_drift.py --tb=short
```

No skip, xfail, fake-pass placeholder, fabricated accounting proof, verifier mock
or new authority was added. All eight appear feasible from the inspected source;
this is a source assessment, not an executed result.

## Coherent substitutions and actual producers

The module reuses actual `_lifetime`, `_validated`, `_stores`, `_draft`, `_prepare`,
`_record`, `_resume`, `_outcome`, `_lose_after_native_exit` and `_assert_bound`.
Setup therefore retains real route consumption, mark_sent, provider-call network
phase/finish, signed pricing/usage, actual BudgetGuard settlement, authentic
validation, published-plan/resumed ANSWERING owner and actual original UoWs.

Time substitution updates exactly:

- `budget_reservations.settled_at`;
- `budget_reservations.reconciled_at`;
- `cost_ledger.settled_at`.

The new time is the original settlement plus 500 milliseconds. The actual signing
fixture `_validated` advances the clock one second after settlement
(`test_search_status_receipt_signing.py:88`), so assertions establish
finished_at <= original settlement < substituted settlement < captured_now.
Original signed usage, pricing, call finish time, charge, all IDs and every other
row field stay identical. This matches the genuine guard's coupled time check
(`services/budget/guard.py:377`, `:391`), while passing the actual search verifier's
chronology (`services/search/receipts.py:507`).

Charge substitution updates exactly these columns:

- `budget_reservations.charged_micros_sgd`;
- `provider_calls.provider_usage_json`, `provider_usage_receipt_key_id`,
  `provider_usage_receipt_hmac_b64`;
- `cost_ledger.charged_micros_sgd`, `usage_json`, `provider_usage_receipt_json`,
  `provider_usage_receipt_key_id`, `provider_usage_receipt_hmac_b64`.

The signing fixture reserves/settles WebSearchUsageUnits(1 input, 1 output,
1 search call). During that genuine initial setup, a temporary forwarding
observer invokes the SAME `owner.evidence.attest_provider_usage` twice: once
unchanged for the original, and once with (1 input, 0 output, 1 search call).
Only the original return is passed to the unchanged genuine finish/settle path.
The alternative remains local test fixture evidence until adversarial injection
AFTER actual preparation (and after actual committed delivery loss in that stage).
Both invocations use the same existing fixture signer and unchanged setup clock.
There is no direct root access, new evidence service, HMAC hand-encoding, clock
rewind, later attestation timestamp or fabricated provider-call result.

`BudgetEvidenceService.attest_provider_usage` (`services/budget/evidence.py:256`)
genuinely produces both response-ID and complete usage-receipt commitments,
including its own usage receipt UUID. `require_attested_receipt` (`:320`) verifies
both originals. The alternative necessarily has a new nested usage-receipt UUID
and new commitments; required route/reservation/provider-call/ledger IDs, as well
as request/attempt/authorization IDs, remain identical. This is explicit
adversarial source replacement, never permission to alter genuine authorization.

The original pricing snapshot stays byte-identical and is authenticated by
`require_pricing_snapshot` (`evidence.py:151`). The replacement amount comes from
`Pricing.amount_from_snapshot` (`services/budget/pricing.py:268`), the same actual
arithmetic called by guard settlement (`guard.py:1202`) and its recorded verifier
(`guard.py:422`). Source arithmetic with the current catalog gives original
15,036 and alternative 15,006 micro-SGD; the tests do not hardcode these figures.
They assert 0 < alternative < original <= original reservation and unchanged zero
overrun/conservative/hard-cap flags. Accounting basis remains
provider_reported_exact. Settlement/reconciliation/finish times are untouched.
The full signed alternative receipt is copied consistently into both call and
ledger; its canonical usage is copied into the ledger. These are exactly the
couplings checked at `guard.py:411` through its final comparison at `:443`.

Producing the alternative during setup is necessary: actual search verification
authenticates usage at the call's finished_at (`receipts.py:650`), and actual
evidence rejects observed_at later than that bound (`evidence.py:336` onward).
A new attestation after `_validated`'s one-second advance would fail general
finance if original timestamps were retained. The module avoids that invalid
chronology instead of weakening the evidence contract.

## Behavioral oracles

`_substitute_coherent_finance` starts by genuinely verifying original finance
against sealed `expected_receipt`. It then applies the explicit coupled mutation
inside a scratch original UoW and compares ALL columns of the three financial
rows against exact expected row dictionaries. The unchanged
`receipts.verify_search_accounting_in_uow` (`receipts.py:139`) must accept the
substitution at sealed `captured_now`, report the new field, and report every
other `VerifiedSearchAccounting` field unchanged. This actual verifier invokes
the unchanged `require_recorded_budget_settlement` (`guard.py:320`). No proof
object is manufactured. After mutation commit/complete exit, a separate actual
read repeats the verifier and rolls back/exits fully before receipt testing.
The route is reopened through `_require_issued_route_source_in_uow` each time.

Only AFTER those positive financial assertions does first record or committed
resume run. The required error is specifically
`search_receipt_settlement_binding`, the sealed-baseline comparison in
`ControlledSearchReceiptStore._rebuild_in_uow` (`receipts.py:979`). A malformed
finance rejection or receipt/current mismatch cannot satisfy that oracle.

First-record cases require a new actual original, real bind/claim, affirmative
rollback/complete exit, actual rolled_back ack and exact retained permit lookup.
Committed cases first commit the actual receipt, lose delivery only AFTER native
exit, verify the durable original result and terminal cursor, then substitute
finance. Committed `_resume` must perform genuine committed lookups before its
read, create one distinct actual read original, roll it back/fully exit on the
baseline failure, and leave the original committed outcome intact. No fake
ownership wrapper or outcome property is used.

All eight compare the FULL post-substitution database snapshot after rejection,
including receipt source, route source, all financial tables, status current and
indexes. SQL observation requires zero INSERT/UPDATE/DELETE and zero receipt
INSERT. Initial substitution snapshots separately prove only the listed tables
changed, exactly one row each. They preserve authentic cursor, exact permit
identity, sealed envelope bytes, captured_now and expected receipt canonical
bytes. The live clock advances eleven minutes before rejection; existing
forwarding boundary observers assert no preparation or trusted-time recapture,
and `_observe_no_reentry` asserts no provider/reasoner/retry/repository receipt
bind. For first record its normal original transaction bind/claim/ack is required;
for committed reads those effects are forbidden.

No source is repaired or restored after the rejection. `_lifetime` only drains
actual originals and releases the existing body; it does not fabricate resource
cleanup or establish a cleanup-complete state. No root-mismatch matrix, corrupted
HMAC/no-repair matrix, owner/codec/ordered-draft matrix or native-shell/close/fence
matrix was added.

## Read versions and limitations

Helper versions below are observed source SHA-256 values, not a lock on the
concurrent writer. Runtime must recheck prerequisites and reviewed source state.
The integrity module is imported only for its genuine forwarding
`_observe_no_reentry` helper; its twelve tests are not selected by the exact
command. Its existing root release, and the signing helper's existing release,
must still govern dependency imports.

```text
ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584  tests/integration/search/test_search_status_receipt_signing.py
0a355bc86e35c9102632730b17df08a8a7f42e553fe97c9f6a0bc6711ad5d3d0  tests/integration/search/test_search_status_receipt_integrity.py
7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503  tests/integration/search/test_search_status_validation_transitions.py
fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85  tests/integration/search/test_search_status_budget_writes.py
1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f  tests/integration/search/test_search_status_route_writes.py
e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8  tests/fixtures/search_status_owned.py
2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2  tests/fixtures/budget.py
8e1103cf1ff52070409a1343df82eb05f4409a086eaf338394c1196948afe104  apps/core/src/tuntun_core/services/search/receipts.py
8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273  apps/core/src/tuntun_core/services/budget/evidence.py
382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1  apps/core/src/tuntun_core/services/budget/guard.py
74cb38199d44ff9c377b7d0ee8a0be8a071df615e013c914845283fb8b1f1b1b  apps/core/src/tuntun_core/services/budget/pricing.py
a1275b26547cf52b7bf7509b63facc6e0efe28b9eeafc22e665bdfac32053a2d  apps/core/src/tuntun_core/services/providers/call_repository.py
```

New test source SHA-256:
`646ec3ea619bd00f925a6ebec00615147bd8ab2ca563c3a418138f760be68be4`.
This report's own hash is provided externally in final handback to avoid a
self-referential hash. Both complete new files were read back before handback.

This handback is frozen source preparation only. Assertions have not been
imported, collected or run and may still require writer correction after root
review. It establishes no full C completion, resource cleanup, production
identity/probe, installed/home state or Phase1 result. Existing release holds
remain in force. This agent stops editing upon final handback.
