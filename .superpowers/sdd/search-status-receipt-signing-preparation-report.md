# Receipt signing continuation — HELD source handback

2026-09-23. All 15 parameter cases remain **HELD and unexecuted**. Root must read
the final source and this report, reconcile B1 helper provenance, and explicitly
transfer runtime before collection. The module docstring grants no authority.
No Python, SQL, import, collection, static check, tests or runtime was performed.
No production/existing-test edits, children, Git writes, installation, external
access, credentials, native capture or cleanup operations were performed.

## Owned artifacts and contract

Only the previously absent `tests/integration/search/test_search_status_receipt_signing.py`
and the named report, full-source `.new-file.patch`, and `-manifest.sha256` were
authored. The patch is against `/dev/null`. All authored artifacts use apply_patch.
Final SHA-256 identities are recorded in the sibling manifest; its source hash
identifies the exact draft to review. This report does not claim RED/GREEN or C
acceptance and does not authorize collecting its transitive test-module imports.

The complete root adjudication, signing amendment, preparation report and
independent contract review were read. The adopted replacement envelope is
exactly version/draft/captured_now/provider_call_id/expected_receipt. Tests check
those top-level keys and codec round-trip. They never construct an expected
receipt or settlement: expected output comes solely from A's real preparation.
The original obsolete duplicated cost/time/key baseline is not used.

## Case matrix (source count only)

| Test family | Parameters | Held cases | Principal assertions |
| --- | --- | ---: | --- |
| Initial A preparation, B record | Both decisions × A/A2 recovery | 4 | Genuine B HMAC computation under valid different root/same key ID; no SQL mutation; original rollback/full exit/actual receipt acknowledgment lookup; same-token A/A2 succeeds once at r+1. |
| A INSERT, real SQL bind failure, B continuation | Both decisions × A/A2 recovery | 4 | A's canonical source is visible before actual current UPDATE; real SQLite ABORT trigger causes original rollback; all-table snapshot/cursor unchanged; B rebuild rejected before INSERT; same-token A/A2 succeeds once. |
| Lost committed delivery | Both decisions × A/A2 recovery | 4 | Forward genuine native exit then throw delivery loss; actual committed ack survives without returned result; SQL source equals sealed expected; B recomputation rejects; A/A2 returns canonical persisted receipt with zero writes/claim/bind/ack and exact lookup before/after completed read. |
| Valid changed draft | Answer text for both decisions; excerpt order for answered | 3 | Contract constructor plus genuine controlled-shape check accepts changed draft with original route/UUID; original sealed draft rejects before UoW/INSERT; unchanged original still commits positively. |

Every continuation family advances trusted clock eleven minutes, past both route
expiry and the synthetic excerpts' five-minute validity. Preparation originally
occurs one second after the actual successful guard settlement. Canonical expected
receipt comparison and retained envelope equality preserve captured_now and the
distinct settlement-derived occurred_at. Forwarding counters require no new
preparation or receipt trusted-now capture and actual HMAC computation with the
configured root. Finance may still consult its authentic clock internally; the
draft does not replace that verifier or forbid its existing clock check.

Successful writes assert exact current/index operation, admission sequence,
revision r+1, phase answered/rejected, validation=true, cleanup=false, original
reservation/route/call/ledger plus receipt IDs, no audit, persisted canonical bytes
and terminal SQL null session. The permit retains the original admission session.
A2 is a distinct store object with A's root and key. Object identity is not used
as authority. All three stores share one actual factory, worker facet, repository,
clock, route service and unchanged real budget-evidence signer.

The private draft, decoded prepared envelope value and actual permit repr must
hide the synthetic marker. Plain encoded bytes and the test's decoded JSON dict
necessarily contain private data; neither is treated as a secret-hiding repr.
If C creates a separate private envelope model in addition to `_PreparedReceipt`,
its own non-repr guarantee remains a required implementation-review/codec gate;
the draft does not invent a name or API to inspect an unimplemented model.

## Genuine setup and observation

`_lifetime` enters `_owner` synchronously in the actual test task. `_route` performs
real coverage installation/start/decision, owned signed reservation and owned route
persistence, publish_plan/answer (ANSWERING/no-plan), and genuine consume/call claim.
The draft issues first_pass_entered, uses `_attempt` for original commit/exit/ack,
then `_advance_accounting` for guard.mark_sent, provider network-start, authentic
usage attestation, call.finish and real guard.settle. `_validation_sources` reopens
the genuine finance chain, then `_attempt` commits/acknowledges validation_entered.
No owner phase/cursor/candidate is assigned by this new file. No positive status,
receipt, provider call or ledger row is seeded, and no outcome DTO is fabricated.

The factory returns actual AsyncUnitOfWork instances and records them for drainage.
Native lost-delivery instrumentation forwards `AsyncUnitOfWork.__aexit__` first,
observes actual committed/complete outcome, then raises an opaque failure. It does
not fabricate commit or exit. The SQL observer reads real inserted receipt bytes
before installing a real SQLite trigger in that original transaction. The trigger
aborts the ensuing actual current UPDATE; successful continuation also establishes
that its rollback removed the trigger. SQL/sign/prepare/claim/bind/ack/lookup
counters forward real functions and do not replace their checks.

`_lifetime` drains retained originals and preserves a primary exception using
direct BaseException.add_note with a fixed opaque note inside suppress(BaseException).
This draft applies the same pattern to secondary SQL-observer removal failure.
Lifetime release remains expressly not durable D cleanup. `_NoResources` is never
replaced with a successful fake; no expected D failure substitutes for any positive
receipt assertion. No task is spawned by this module.

## Exact prerequisites before any runtime transfer

1. B1 must finish and root must accept the observed genuine validation helpers and
   repository transitions. Resolve any signature/source drift through root; do not
   independently edit B1-owned files or execute them during this source-only handoff.
2. `ControlledSearchReceiptStore` must gain mandatory `status` and
   `status_repository` composition. Its current constructor accepts neither.
3. Adopted `_prepare_input(draft, *, validation_sources) -> bytes`, private
   `_receipt_input`/`_receipt_from_input` and private prepared full draft/captured_now/
   verified provider_call_id/expected_receipt are absent. They must implement the
   adopted strict bounds, coherence, genuine read/build and non-repr requirements.
4. Store `record(draft, *, handoff, record, ownership)` is absent; current record is
   unowned and uses INSERT OR IGNORE/equality. C must provide strict insertion,
   authentic worker claim, full real rebuild equality before INSERT, repository
   binding/candidate, and original commit/full-exit/ack preservation.
5. `_OperationHandoff.status_receipt(record, *, sources, receipt_input)` and
   `_status_receipt_attempt(record)` are absent. Bridge `_receipt_input` and its
   receipt issuer/lookup predicates must enforce the actual ANSWERING/no-plan owner,
   validating rollback vs committed terminal cursor, same-token retry and admission
   identity with null terminal SQL session. Generic bind_receipt must reject.
6. Store `_resume_receipt(*, handoff, record)` and
   `_read_committed_receipt(*, handoff, record, ownership)` are absent. They must use
   exact authentic lookup, rollback retry or pure committed read, three-way full
   byte equality and identical lookup after complete read exit.
7. Repository `bind_receipt_in_uow(db, *, key, expected_revision, ownership,
   route_authorization_id, receipt_id, decision_code, occurred_at) -> int` and
   `verify_bound_receipt_in_uow(db, *, key, resulting_revision,
   route_authorization_id, receipt_id, decision_code, occurred_at) -> None` are absent.
   Exact source/current/index proof and final terminal session behavior must exist.

Missing prerequisites are source observations, not behavioral RED or import-failure
acceptance. No optional getattr/skip/xfail fallback weakens the future assertions.
The draft assumes the adopted decoded prepared envelope exposes `.draft`,
`.captured_now`, `.provider_call_id`, `.expected_receipt`; all are contract fields,
not an additional production helper API. Existing `_trusted_now`, commit_private
and controlled-shape helper are observed directly and may require a reviewed test
adaptation if C reorganizes their internal locations.

## Provenance and final-transfer dependencies

The B1 module was read completely, never imported/executed, and remained at the
following observed hash on the later check. It is writer-owned, not frozen here:

`tests/integration/search/test_search_status_validation_transitions.py`
`7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503`

Direct reused signatures: `_lifetime(database, clock, catalog, evidence)`,
`_route(database, owner, *, consume=True)`, `_attempt(database, owner, permit, *,
phase, validation, overrides=None, before=None, before_claim=None)`,
`_advance_accounting(database, owner, route, claim, stage='succeeded')`, and
`_validation_sources(database, owner, route)`. All are read-only dependencies.
Their exact helper bodies and native/full-exit semantics require final root review
against B1's eventual freeze. The import additionally brings WAIT_SECONDS from the
bridge-transaction module (observed value 10); that is a fixture timeout constant,
not fake authority. Root subsequently reported B1's final49 helper hash identical
to the observed hash above and its signatures unchanged; B1's broader regression
remained in progress with its sole runtime owner. This is provenance coordination,
not an independent runtime or acceptance claim by this preparation agent.

Other observed source identities:

```text
tests/fixtures/search_status_owned.py e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8
test_search_status_route_writes.py 1fd24ae9b1644873820be530d7daeb1bcf0b3bf01859b15ad2c4b5ae7cad5f6f
test_search_status_budget_writes.py fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85
tests/fixtures/budget.py 2c394e5fa979d07cb40a02cb077436acddacc48e406f2a4706f20953fb5b73b2
test_search_status_bridge_transactions.py bfcc9bd426d221e94a2aecdde8f1c97a97420c802054044a962c3ba26de2b31f
receipts.py 68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
operation_handoff.py de4bf6bc77db1669f2b4dbd340ead315289a1b1927abae447d51aee492c75009
status_writes.py b11abe9a092bb43cd9fb5bc41d7abd98308fd3775cfb7e8f061e11bae27e521a
search_status_repository.py f1a445ded5198f5447d5de7f4f716b89161b8007f5dc47daaca4c9c345a12a92
async_unit_of_work.py 8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700
unit_of_work.py 7d9befdf92b9ba3e89403d31294f5fe2919e0750686e741106e0e57970ab77c9
contracts/search.py 9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07
contracts/commitments.py 812bc39bffbad7a0a18cad04fb5b3de29ccc9c93f2025ac05af9fff2ee7f19e6
budget/evidence.py 8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273
budget/guard.py 382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1
route_authorization.py 5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba
providers/call_repository.py a1275b26547cf52b7bf7509b63facc6e0efe28b9eeafc22e665bdfac32053a2d
brief 559b9683c107cad931519d2fb75f31ac974eb38dadcf5bca93419245348add7f
root-adjudication 3d2a347556f625bc001d4a523a1a2c4bd30e4cc2c3e273bff27f4f50ad24d826
signing-amendment be5d7f3f97f9ae6e00e16c6f87cb905bf8d75bdbc407d0f6ee5e3118dfe8e379
preparation-report 7a406513392bc0e3679a5d8d2be3b557a7df9a28e52da23eaba212f25fe2feb8
contract-review 6f7fd217f65952798666305b639f904a594107f88c6a85ed3f9651c751caa0cc
```

Other reused complete helpers read: owned `_owner`, `_cursor`, `_commit_status`,
`start_deciding`, `_review`, `_setting`, `_RuntimeIdentities`, `_NoResources`;
route `_reserved_route`, `_commitment`, `_canonical_route`, `_seal`, `_adapter`,
`_persist`, `_sql`, `_writes`; budget `_database_at`, database, route_clock,
`_ready`, `_request`, `_prepare`, `_seal`, `_reserve`, `_snapshot_in_uow`, `_snapshot`;
and catalog/budget_evidence fixtures. Actual receipt store/builder/shape/accounting/
parser, bridge/handoff issuance/ack/retry/actual-task rules, native original async
and sync outcome/exit behavior, real route consume and provider finish/signing
paths were inspected as source. No positive mocked finance or HMAC is introduced.

## Uncovered gates remain mandatory

The complete codec corruption/bounds matrix, changed coherent same-ID settlement
terms, every changed draft field, separately modeled private envelope repr, general
owner/cancellation/unknown-outcome/incomplete-exit/close races, full B2 workflow
ordering, all actual two-pass branch forwarding, production composition/caller and
double migrations, genuine predecessor0022 migration, source deletion/no-repair,
and D cleanup are outside this bounded draft. All remain required for C/full-task
acceptance. This source-only result grants no installed/home/soak/trial/release,
GateB, public retry, policy, retention, credential, network or robot authority.

**Explicit source handback:** the named draft and preparation artifacts are returned
to root for review. On final manifest creation this agent freezes them and stops
editing. B1 retains sole runtime and ownership of its repository/validation files.
