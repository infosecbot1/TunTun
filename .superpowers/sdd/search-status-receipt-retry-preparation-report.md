# Receipt source continuation — source preparation

2026-09-23. SOURCE ONLY. No imports, execution, collection, SQL, static checking,
Git, install, external access, credentials, robots, cleanup or children. Only this
new report was written. Budget writer remains sole runtime owner. This report
proposes a next-group contract; it releases no receipt implementation or tests.

## 1. Evidence and scope

The adopted source-writer report §§1/3/4/5, its root adjudication, repository
blueprint §§4/6/10, route preparation/adjudication and budget root amendment were
read. Their complete owner/source/transaction/lifecycle requirements remain
mandatory. Private continuation alone is not full Task3 or Phase1 completion.

Paths below abbreviate `apps/core/src/tuntun_core/services/search/` as `search/`.
Bridge/handoff/repository were read while budget work owned them; these are
observations, not accepted final before-images or permission to edit them.

- `search/receipts.py:706–729`: SearchReceiptDraft is a frozen transient dataclass
  with route, ordered excerpts, answer, two-member decision code and first-pass
  response commitment. It has no cost/settlement/signature authority supplied by
  the caller. `packages/contracts/src/tuntun_contracts/search.py:279–315` defines
  the minimized SearchReceipt, not a reversible encoding of this draft.
- `receipts.py:782–815` captures trusted `now` before its first await, then uses
  separate route, settlement and insertion callbacks. It has no owned status
  bind. After failure escapes, no production holder retains the draft or now.
- `:817–877` derives UUID5(route UUID, `tuntun.search-receipt.v1`); commits the full
  ordered excerpt structures and first-pass commitment; commits the answer and
  decision with the source-set commitment. Cost and `occurred_at` come from the
  authentic settlement, not the clock. `now` is a validation/signing-input time,
  **not an HMAC timestamp**: it bounds excerpt validity and source chronology.
- `:880–949` validates controlled result shape and success-only terminal finance.
  `_TerminalSettlement` currently drops provider_call_id. `:972–994` uses INSERT
  OR IGNORE plus equality; it cannot establish original-owner commit or repair a
  missing status link. `load_for_turn` parses only and is insufficient replay.
- `:128–228,268–510,564–650` reopens exact budget binding, route, consume marker,
  provider call and ledger, verifies signed pricing/usage and calls the genuine
  `budget/guard.py:320–477 require_recorded_budget_settlement`. Receipt checking
  compares IDs/counts/cost/time but cannot recompute source/result HMACs without
  the transient draft. Store replay must supply that missing exact comparison.
- `search/two_pass.py:181–294` has answered and limitation receipt branches; both
  no-accepted-source and rejected-citation paths reach the latter. Neither yet
  captures genuine validation IDs or forwards handoff/record. Re-running `run`
  would repeat provider/normalizer/reasoner/registry effects, not resume a receipt.
- `search/operation_handoff.py:288–315` publishes/suspends DECIDING, then resumes
  the exact plan/admission in the actual answer task, clears `record.plan`, and
  sets phase ANSWERING. `workflow.py:920–938` closes when answer failure escapes.
  Receipt issuance/recovery therefore requires ANSWERING with no plan, not the
  reservation/route DECIDING condition. The original deciding task cannot resume
  a receipt; the resumed answer task is the relevant original owner.
- Current `status_writes.py:87–101,494–616` seals reservation bytes only. Receipt
  event shape at `:295–308` requires the exact validating reservation/route/call/
  ledger tuple plus receipt UUID. `_ack`/`_retry` preserve real original outcome
  and one slot, but IDs alone cannot reject a different valid draft after rollback.
  There is no receipt-attempt lookup or store continuation today.
- Current repository has neither `bind_receipt_in_uow` nor
  `verify_bound_receipt_in_uow`. Its `_prove`/`_state` already provide genuine
  selected-source/phase validation; reuse those checks, do not duplicate finance.

These are source-confirmed interface gaps, not executed failing tests.

## 2. Chosen bounded input representation

Three approaches: lexical-only inputs cannot survive the required propagated
writer failure; a second per-record/service holder duplicates the bounded slot;
sealing complete immutable input in the existing authentic permit fits the
adopted reservation/route pattern. Recommend the third, subject to root adoption.

Add only `_receipt_input: bytes | None` to the existing immutable permit, nonempty
for bind_receipt and None for every other event. Preserve reservation and adopted
route fields/rules. Generic mutation issuance must reject bind_receipt. Keep the
same three-method worker facet and original one-attempt/most-recent-ack lifetime.
Bridge checks exact bytes and 1..1,048,576 length outside its slot lock; no codec,
SQL, clock, signing, contract construction or callback runs under that lock.

SearchReceipt has an existing 32,768-byte canonical parser, but cannot encode the
draft or original `now`; do not reuse it as if it could. Use a closed private
versioned envelope in receipts.py, encoded with existing canonical_mapping_bytes
and decoded with existing bounded JSON/strict contract parsing. No public schema,
SQL column, wire model or SearchReceiptDraft authority field is added. A private
ContractModel with the existing strict/frozen/extra-forbid behavior is suitable;
require canonical round-trip bytes, exact version and fields, bounded nesting,
no duplicate JSON keys, unknown fields, loose bool/int coercion or alternate time
spelling. Retain all nested existing contract bounds, at most eight excerpts,
and the actual controlled result shape. Do not silently reorder any tuple.

Exact retained data:

1. Complete canonical SearchRouteAuthorization, including all defaults, request/
   attempt/turn/session/household, generations, consent/reviews/policy/pricing,
   caps, commitment, route/reservation/idempotency IDs and issue/expiry times.
2. Complete ordered NormalizedSearchExcerpt tuple: citation ID, source/domain
   commitments, normalized text, observed_at, valid_until and schema versions.
3. Complete SearchAnswer including text and ordered citation IDs; decision code;
   complete first_pass_response_commitment. No digest-only substitute: resumption
   must reconstruct the original draft without caller replacement arguments.
4. Original UTC `captured_now`; deterministic receipt UUID; signing key identifier
   (not the root/key bytes); a private envelope version, e.g. `receipt-input-v1`.
5. Original verified settlement terms needed to keep result construction fixed:
   provider_call_id, ledger_id, charged_micros_sgd and settled_at. Compare all four
   on every final verification. Keep occurred_at equal to sealed settled_at;
   neither a retry nor committed read may replace it with current clock time.
6. The existing permit `_sources` independently retains the exact validating
   reservation/route/provider-call/ledger tuple with ONLY receipt_id added;
   audit remains absent. Envelope route/receipt/settlement IDs must match this
   authentic tuple, never adopt IDs selected afresh from accounting.

The settlement baseline in item 5 is a deliberate, small clarification of the
adopted wording “same draft/settlement.” The verifier authenticates pricing/usage
and checks budget/ledger settled times against each other, but validation cursor
IDs alone do not pin an original settled_at or charge. Reading a new internally
consistent settlement under the same IDs must not change the resumed receipt.
This does not change the existing first-pass preflight's tuple-only return.

Use pure `_receipt_input(prepared) -> bytes` and
`_receipt_from_input(payload: bytes) -> _PreparedReceipt` helpers, with a private
frozen prepared value holding those immutable fields. No UUID/time generation,
signature creation, source reads or owner effects occur in the codec. UUID5 is
checked against the original route; decoding never chooses a new receipt ID.
No secret root, owner, task, lease, callback, UoW or registry reference is encoded.
The trusted composed source builder uses its existing signing root and rejects
a different key identifier; no key rotation/re-signing policy is introduced.

This transient envelope contains the existing raw draft text. Keep it private,
non-repr/non-logged/non-persisted, bounded to the existing active attempt/latest
ack. On superseding mutation/finish/retirement drop resolved retained references;
unresolved originals remain fenced only as existing transaction mechanics require.
External references to old immutable permits never authorize reuse. No replay
archive, second owner, service map or retention-policy change is proposed.

## 3. Exact preparation and callable owner/store contract

Use these private interfaces in addition to the adopted mandatory composition:

```python
async def ControlledSearchReceiptStore._prepare_input(
    self, draft: SearchReceiptDraft, *, validation_sources: _SourceIds,
) -> bytes: ...

def _OperationHandoff.status_receipt(
    self, record: _Record, *, sources: _SourceIds, receipt_input: bytes,
) -> SearchStatusMutationPermit: ...

def _OperationHandoff._status_receipt_attempt(
    self, record: _Record,
) -> tuple[SearchStatusMutationPermit, Literal['rolled_back', 'committed']]: ...

async def ControlledSearchReceiptStore.record(
    self, draft: SearchReceiptDraft, *, handoff: _OperationHandoff,
    record: _Record, ownership: SearchStatusMutationPermit,
) -> SearchReceipt: ...

async def ControlledSearchReceiptStore._resume_receipt(
    self, *, handoff: _OperationHandoff, record: _Record,
) -> SearchReceipt: ...

async def ControlledSearchReceiptStore._read_committed_receipt(
    self, *, handoff: _OperationHandoff, record: _Record,
    ownership: SearchStatusMutationPermit,
) -> SearchReceipt: ...
```

Preparation is needed only once: after validation commit/exit/ack and after the
real draft exists, capture trusted now once, then use the store's existing factory
for one read-only UoW. Reopen exact canonical route and authentic successful
terminal accounting, require its tuple equals retained validation_sources and
receipt absent, validate draft at captured_now, and return only frozen prepared
data/bytes after complete read exit. Capture verified settlement terms here; no
receipt or status source is inserted and preparation grants no authority. This
extra read is permitted by blueprint §10.4, but final verification still happens
again inside the single claimed first-write callback. Do not expose a caller-
supplied settlement/cost parameter on record or SearchReceiptDraft.

Before that await, the actual orchestrator retains the acknowledged validation
permit's key, resulting revision, and full sources. After read exit check actual
owner, issue status_receipt with those sources plus UUID5, and require the new
permit key/revision equal the retained validation key/revision before opening a
write UoW. Never refresh from SQL. Both answered and limitation branches build
their draft once, use this preparation/issuance sequence, and pass mandatory
handoff/record/permit to record. SearchReceiptWriterPort carries the exact store
operations used by these callers; it must not retain the present object return
or an optional owner path. Factory/workflow forward actual owners inline.

Concretely, add one private orchestrator caller:

```python
async def TwoPassSearchOrchestrator._record_receipt(
    self, draft: SearchReceiptDraft, *, handoff: _OperationHandoff,
    record: _Record, validation_key: SearchOperationKey,
    validation_revision: int, validation_sources: _SourceIds,
) -> SearchReceipt: ...
```

It checks the real owner before `_prepare_input`, captures the already supplied
validation fence unchanged, awaits that store method, checks owner after full
exit, issues the real permit, compares the retained fence and then awaits record.
`status_receipt` itself checks the exact live validating source tuple, so a mere
active owner after the read cannot accept changed sources. A drifted revision
fails before write binding even if phase/IDs happen to match. This helper adds
no capability, cursor DTO, retained owner or automatic retry. `_run_started_turn`
passes its acknowledged validation key/revision/sources directly to this helper
for normal output; `_limitation_outcome` receives those same required keywords
plus handoff/record from both of its existing call sites and calls the same helper.
`SearchReceiptWriterPort` declares `_prepare_input`, `record`, `_resume_receipt`
and `_read_committed_receipt` with the exact signatures above; no optional owner
or settlement/cost inputs. Resume is selected only by the still-live owner at
the store boundary before the orchestrator/workflow failure boundary, as §4 states.

Issuance and lookup require exact current record, lease, resumed body task,
phase ANSWERING, `plan is None`, not closing/retired/finish-attempted and no
pending transaction. The bridge verifies identity/epoch/nonce and authentic slot;
this is not authority supplied by a copied token or an equality DTO. Issuance
requires validating/v=true/no receipt and exact validation tuple. Lookup uses
the latest authentic receipt permit, sealed input, and genuinely resolved ack:

- rolled_back: original key/r, validating/v=true/cleanup=false, exact original
  sources with receipt absent;
- committed: same key/r+1, answered or rejected/v=true/cleanup=false, exact full
  receipt tuple and receipt terminal proof. Match the outcome to sealed draft at
  the store boundary; no parsing under the slot lock. SQL session is null, while
  the permit keeps original admission/session proof.

Reject unknown/unclaimed/incomplete exit, newer mutation, wrong task/record,
DECIDING or PENDING_PLAN, finished/cleanup/lifecycle/restart owner and replacement.
Do not reuse issuance's validating/no-receipt predicate for committed lookup.

record decodes only authentic retained input, checks the full passed draft's
canonical bytes and exact IDs/key/admission/event against it before a write UoW,
and uses sealed now/settlement rather than capturing either afresh. Its lexical
callback captures only prepared immutable data, permit and trusted source/
repository services; handoff/record/lease/task remain on the event-loop side.
Use the unchanged original-UoW bind/commit/exit/ack shell, preserve primary failure
or cancellation if acknowledgement also fails, and publish only known commit.

First-write callback: claim -> exact source absence -> genuine canonical route,
controlled shape, signature/usage/settlement verification and full baseline
comparison -> deterministic signed receipt -> strict first INSERT/rowcount 1 ->
repository bind/index/current CAS/candidate. Repository uses require_claim, not
a second claim. Equal source is a first-write conflict even with intact index;
replace INSERT OR IGNORE, never backfill a missing index or adopt a new ledger.

`_resume_receipt` takes no replacement input. It obtains the real latest attempt
through the narrow lookup and decodes its sealed input. Affirmative rollback
requires actual status_retry on that exact permit before invoking record with
the decoded original draft. No new prepare/time/UUID/normalization/reasoning/
validation/settlement operation. Committed goes only to _read_committed_receipt.
There is no boolean outcome argument, auto-loop or public retry endpoint.

Committed read repeats the exact lookup before opening its read-only UoW and
requires that identical permit/committed outcome. In one callback reopen route,
successful settlement and canonical receipt; compare sealed terms and reconstruct
both existing source/result HMACs using the original draft/root/key and captured
now; compare full canonical SearchReceipt bytes. Run the repository's exact
key/r+1/source/current-index verifier in the same snapshot. Roll back/fully exit
the read and repeat the exact same committed-permit lookup, not merely check().
Only then return the verified ordinary persisted SearchReceipt. No claim/bind/
ack/write/repair/first-insert callback or signing-time recapture. Deterministic
HMAC recomputation for equality is verification, not creation of a new source.

Use adopted repository signatures:

```python
bind_receipt_in_uow(db, *, key, expected_revision, ownership,
    route_authorization_id, receipt_id, decision_code, occurred_at) -> int
verify_bound_receipt_in_uow(db, *, key, resulting_revision,
    route_authorization_id, receipt_id, decision_code, occurred_at) -> None
```

Both reopen real source relationships/complete coverage, exact pointer/current/
index agreement and authentic finance. Bind compares accounting call/ledger IDs
against permit._sources; committed store additionally compares ALL IDs against
that same retained tuple. Missing, altered, replaced or removed source/index is
failure without reconstruction. Historical pure verification of retained sources
is not current-owner continuation and must never grant first-write authority.

## 4. Caller/lifecycle fidelity and required scope

The real public answer failure boundary immediately enters owned cleanup, and
orchestrator.run dismisses citations when failure escapes. The bounded store
continuation is callable only by the still-current ANSWERING body before that
abandonment boundary. Exercise it there in genuine owner/store tests. Do not
re-enter public answer/run, re-create a plan/task, restore citation entries or
silently recover an answer to manufacture a public retry feature. Existing
workflow behavior stays intact; an escaped failure still closes. Cleanup needs
the acknowledged receipt cursor even when its SearchReceipt return was lost.
Claim-before-close may commit and transfer terminal r+1; close-before-claim must
prevent INSERT; rollback after closing is permanently ineligible for body retry.
No first receipt for legacy or retained non-current new routes. No terminal,
GateB, restart or retention redesign follows from this report.

Required production paths, after budget and route groups' acceptance:

- search/status_writes.py and search/operation_handoff.py: receipt-only sealed
  field/issuer/lookup against their then-final implementations and lifecycle.
- search/receipts.py: closed codec/preparation, genuine shared _ReceiptSource
  verification/build and strict insertion kernels, required store owner/status
  dependencies, actual record/resume/committed read transaction shells.
- search/two_pass.py: required owner/key/revision ports, genuine validation
  preflight/transition before validation loop, exact tuple propagation through
  all three branch routes, draft preparation and receipt issuance.
- search/workflow.py: SearchOrchestratorPort, actual _answer forwarding, captured
  first-pass fence and AttemptBackedSearchOrchestratorFactory dependencies.
- bootstrap/container.py: same actual bridge worker facet/repository injected
  into store and required verification dependencies into the real factory.
- adapters/sqlcipher/search_status_repository.py: genuine receipt bind/verifier,
  atomic exact index/current update, terminal source proof and candidate capture.
  Route-authorizations shared synchronous read helper is a route-group dependency;
  do not copy its implementation. No budget or public contracts/schema edits are
  needed for this receipt refinement; existing authentic finance is reused.

Required direct caller/double migrations: tests/integration/search/
test_search_receipts.py (including repeated-record tests and signature assertion
at :629), test_two_pass_search.py (ReceiptWriter/FailingReceiptWriter/builders),
test_search_operation_handoff.py (held receipt wrapper),
test_search_operation_engine_handoff.py (_Orchestrators and receipt hooks),
test_search_status_persistence.py (genuine predecessor recipe), and
tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py:486–494.
The sole migration0022 fixture may call genuine extracted builder/insert kernels
before the barrier; every post-install fixture uses actual owned wrappers. Keep
real consume/mark_sent/call-finish/usage-attestation/settle in those fixtures.
The adopted source-writer §5 wider budget/route caller list remains required by
those groups; it is not silently excluded because this report isolates receipts.

## 5. Genuine RED/GREEN matrix for the later release

None of these cases were collected or executed here. Draft failures must be
behavioral failures of the missing source/owner contract, not import failures.

| Exact test path | Genuine required RED, then GREEN assertion |
| --- | --- |
| tests/unit/search/test_status_writes.py | Missing/empty/non-bytes/oversized envelope; generic receipt issuance; copied token; exact retained bytes; original latest-ack lookup; no parsing under slot lock; all non-receipt fields None. Mechanics-only bytes do not prove source authenticity. |
| tests/integration/search/test_search_operation_handoff.py | Real published-plan/resumed ANSWERING owner can issue/lookup; DECIDING, pending plan, wrong task, copied record, cleanup and retired owner cannot. Rollback r/validating vs committed r+1/terminal predicates; same task remains exact through receipt preparation; close/supersession during committed read exit rejects. |
| tests/integration/search/test_search_receipts.py | Codec full canonical round-trip, version/field/type/nesting/bounds negatives; every valid altered draft field/order/commitment/route/time/receipt UUID/signing key rejects against baseline before INSERT. Use independently valid changed drafts, not only invalid contract construction or fake HMAC verification. |
| tests/integration/search/test_search_receipts.py | Real scratch SQLCipher, authentic signed pricing/provider usage, consumed route, finished succeeded call and guard settlement, complete status coverage and real owners. Fail after source INSERT and before/at bind CAS: source/index/current rollback together; exact same-owner store _resume_receipt succeeds once at r+1 with original bytes/now/time/tuple. |
| tests/integration/search/test_search_receipts.py | Advancing clock cannot refresh captured now or replace occurred_at; settled_at remains distinct. Authenticated replacement call/ledger IDs reject even with same reservation/route. Same-ID internally coherent settlement-time/cost substitution rejects against sealed baseline; invalid authentic-chain cases still reject independently. |
| tests/integration/search/test_search_receipts.py | Real commit+complete exit followed by lost callback/commit delivery: ack installs terminal cursor without returned receipt; actual store continuation returns exact canonical receipt with zero INSERT/UPDATE/DELETE/claim/bind/ack, no new preparation/provider/reasoner calls and unchanged revision. Both receipt decisions covered. |
| tests/integration/search/test_search_receipts.py | Committed replay missing/changed/removed canonical receipt, route, source index/current or finance fails without repair; corrupted source/result commitments fail full recomputation even when IDs/counts pass the general verifier. Equal existing receipt in a new first-write attempt conflicts with intact or missing index. |
| tests/integration/search/test_search_receipts.py and test_search_operation_handoff.py | Genuine queued worker claim/close races, claim-winning commit handoff, rollback-after-close, cancellation, unknown original outcome and incomplete exit: no refreshed token/revision or retry from absence. Primary exception survives secondary ack/read/exit failure. |
| tests/integration/search/test_two_pass_search.py | Actual first-pass fence, genuine settled success preflight, unchanged tuple/key/revision after awaits; validation must commit before loop. Normal, no-source and rejected-citation branches issue complete receipt input from real owner. Missing/unsettled/swapped sources, drift and close before issuance fail without source effects. |
| tests/integration/search/test_search_operation_engine_handoff.py | Actual workflow/factory/body propagation across decision-plan-answer; missing receipt return still transfers committed terminal cursor to real cleanup. Store continuation is selected before abandonment only; failure escaping answer follows existing cleanup, no second search or public replay. |
| tests/integration/search/test_search_status_persistence.py | Genuine predecessor0022 production kernels before barrier; post-barrier mandatory writers. First receipt for retained A after B/cleanup or legacy rejects; no sequence/source resurrection or observer backfill; truthful answered/rejected/v/session/null and cleanup=false invariants. |
| tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py | Migrate setup through real owned receipt path; preserve actual deletion/recovery test policy and verify absent committed receipt cannot be recreated by old body continuation. |
| tests/integration/reachy/test_production_composition.py | Required same real facet/repository/owner wiring into store and factory; no optional owner/status path or unauthorized kernel caller. Re-run existing accounting, status mutations and lifecycle gates appropriate to the exact final delta. |

Root should adopt/reject the receipt-only sealed envelope, preparation baseline,
ANSWERING lookup and actual store continuations before a focused implementation
brief. Later release still requires genuine RED/GREEN, independent spec/quality
review, exact before/final patches and hashes and fresh proportional verification.
No private helper-only acceptance narrows the existing complete writer, caller,
workflow, lifecycle, GateB, installed/home or commissioning/release obligations.

## 6. Inspected source hashes

```text
receipts.py 68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
two_pass.py 3557a007a1216f61e901e806928e3a6b0bbbbfdef7ccec442f33a252b1826a8f
contracts/search.py 9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07
workflow.py 805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f
operation_handoff.py b08c0ee5f5460ba312f6f94a9683ee6d1a4d2f3429eb54d0c967702ce786b655
status_writes.py ca842e989002067d24a0ee1e4da2571ed47d2ea2ad9ad06fbd40ef742bdc942e
search_status_repository.py 6ca60279717221493fa4a74edfb2bb8fde61da9313f4d5bc9b1d1466f6b02e7a
```

Last three are concurrent writer-owned observations, not frozen acceptance inputs.
