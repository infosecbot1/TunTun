# Budget retry input contract: bounded source diagnosis

2026-09-23. SOURCE ONLY. No implementation, approval, runtime, import, collection,
database access, Git action or test execution. Mutation execution retains sole
runtime. This report concerns only prepared reservation identity across rollback
retry and its callable boundary.

## Finding

The proposed `_reserve_search(prepared, handoff, record, ownership, status,
status_repository)` cannot presently distinguish a legitimately re-prepared
different request/attempt under the same reservation UUID from the original
prepared input. There is no retained baseline for that comparison. Authentic
permit identity, actual task ownership, original-UoW outcome and revision checks
are necessary, but none encodes the missing financial input identity.

The draft's immutable-retry requirement is sound. Its request/attempt substitution
negatives demand an additional internal binding that the adopted interface has
not specified. They are not an implemented behavioral RED: the production
preparation/owned reserve methods themselves are also still absent.

## Exact source trace

- `status_writes.py:53–59`: `_SourceIds` contains reservation/route/receipt/call/
  ledger/audit UUIDs only. `SearchStatusMutationPermit` at 86–101 adds owner,
  operation key, revision, event, turn/session and lifecycle fields, but no
  request, attempt, timestamps, quote or signed pricing identity.
- `_body_event` at 266–283 permits `bind_reservation` from deciding with exactly
  one reservation UUID. `_mutation`/`_mutation_value` at 493–547 create the
  identity token from that shape. No financial input is supplied or captured.
- `_Record` in `operation_handoff.py:105–114` has admission/turn/lifetime/plan and
  its status slot. `begin` creates it without request/attempt. `publish_plan`
  installs the plan only after deciding; it cannot supply the missing baseline.
- Actual handoff methods at 147–213 delegate mutation issuance, bind,
  acknowledgment and retry after exact owner checks. `_status_owner` and
  `check` enforce the current record and actual current task. These APIs do not
  accept or remember prepared input.
- Bridge `_bind` at 549–570 retains the genuine entered original UoW and its
  transaction ID. `_worker` at 572–614 requires that exact attempt/permit and
  transaction before claim/candidate. It cannot compare financial identity.
- `_ack` at 616–693 derives rollback/commit only from the original outcome and
  complete exit. On a resolved result it retains the acknowledged permit/result,
  clears `slot.attempt`, and drops original/candidate references. After rollback,
  SQL source/binding rows are absent and the status cursor is unchanged.
- `_retry` at 695–716 requires the exact retained permit, affirmative rollback,
  no active attempt and unchanged key/revision; it allocates a new `_Attempt`
  carrying the same permit. No previous source bytes survive there.
- Current `SearchBudgetService.reserve_one_call` in `consent_budget.py:33–58`
  builds a request then calls ordinary reserve. Current `BudgetGuard.reserve`
  in `guard.py:236–397` generates UUID/time, quotes/signs, and writes within one
  invocation. The proposed extraction and owner shell are not implemented.
- `BudgetEvidenceService.issue_pricing_snapshot` at `evidence.py:120` signs the
  supplied request, including request/attempt IDs. Re-preparing a changed request
  through the genuine guard can therefore produce a valid signature for the
  changed input. Signature verification establishes consistency/authenticity,
  not equality with an absent original baseline.

Concretely, after rollback, old and changed prepared inputs can have the same
household, turn, month, reservation UUID, authentic permit and captured revision.
Both can be internally valid and freshly signed. The current owner, current SQL
cursor and future source verifier have no distinguishing historical fact. A
comparison against the newly inserted row would merely compare changed input
against its own output and occurs too late for the draft's no-INSERT assertion.

## What the draft actually proves or demands

`test_search_status_budget_writes.py:264–277` prepares and issues a permit, then
calls the future production wrapper. `_rolled_back` at 568–581 awaits that
wrapper until it raises, checks the genuine original rollback/exit, and returns
prepared input and permit to its test caller.

The positive case at 584–603 then calls real `status_retry` and starts a **new
Python coroutine invocation** of `_reserve_search`, retaining the same data/token
in the test task. The negatives at 606–629 do the same but re-prepare a changed
request or attempt under the old reservation UUID, or change UUID/copy the token.

The UUID and copied-token cases are supported by the specified checks. The
request/attempt cases require a trusted retained expected input. The live
constraint cases at 635–689 correctly retain original input while re-reading
current expiry/month/review/freeze/commitments; immutable input does not require
an identical final allow/deny outcome when those facts change.

Thus the tests express a reasonable **continuation of one logical reservation
invocation**, but not retry inside the still-running original `_reserve_search`
coroutine. The adopted report's “in the original invocation” cannot literally
describe these tests: its exception shell returns control by raising. Re-running
`reserve_one_call` would be a new logical invocation too, because it allocates and
prepares again. Merely documenting “the caller must pass the same object” would
not enforce these negative cases or preserve a production continuation.

## One proposed correction: seal input in the existing reservation permit

Bind the complete immutable prepared-input representation to the existing
authentic `bind_reservation` permit at its issuance. Retain it through the
existing one-attempt/most-recent-ack slot; introduce no second invocation owner,
bound service, guard owner map or execution broker.

The bound value should be canonical immutable bytes containing **all** prepared
fields: full canonical request, reservation UUID, original creation and expiry,
quote/failure representation and exact signed pricing snapshot/commitment and
primitive quote fields. Comparing request/attempt alone is insufficient. A UUID,
caller digest with no stored expected value, or later SQL equality is insufficient.
The representation is frozen data, never a handle, callback, owner or proof of
transaction outcome. The financial kernel still independently validates it.

Use one narrow actual-handoff reservation issuance method, conceptually:

```text
prepared = guard._prepare_reservation(request, reservation_id=once_only_uuid)
input_bytes = canonical_prepared_input(prepared)
permit = handoff.status_reservation(record,
    reservation_id=prepared.reservation_id, prepared_input=input_bytes)
await guard._reserve_search(prepared, handoff=handoff, record=record,
    ownership=permit, status=facet, status_repository=repository)
```

This method performs the same actual current-record/task checks and issues the
ordinary authentic mutation permit through the bridge. A new private immutable
permit field holds the bytes. The reservation event must require the field;
other events must reject a reservation-input payload. Generic `status_mutation`
must not provide an unsealed reservation issuance route. A default `None` in an
internal implementation is acceptable only if reservation issuance rejects it;
it is not an optional compatibility path. Do not extend `_SourceIds` with
non-source values or turn pricing objects into owner capabilities.

Before opening the source-write UoW, `_reserve_search` validates event/UUID and
compares its full canonical prepared input against the authentic permit's sealed
input. Actual owner/permit checks and real worker claim remain mandatory; matching
bytes alone grant nothing. Any mismatch rejects before source INSERT, including
a newly signed, otherwise valid input under the same UUID. The worker callback
captures only immutable prepared data, authentic permit and trusted guard/facet/
repository. All original owner/UoW binding/commit/exit/ack behavior remains.

An alternative would retain prepared input plus permit in a new invocation
holder on `_Record`, with a registration/check/continuation lifecycle. That can
work, but duplicates lifetime state already represented by the permit/slot and
needs a new path preventing registration after rollback. A lexical local alone
disappears when the coroutine raises. Sealing the existing token is the smaller
correction for the already required `_reserve_search` callable and draft cases.

### Production retry and meaning of original invocation

The corrected contract must explicitly call this a continuation of the original
logical reservation invocation, sealed at issuance, **not** a resumed Python
coroutine. Retain the unchanged immutable-input requirement. No new preparation,
quote/signing, request/attempt, UUID, creation or expiry is allowed on continuation.

The existing proposed `_reserve_search` remains the production execution callable.
The same actual deciding task may explicitly continue it with the original
prepared/token only after the original call has exited, genuinely acknowledged
rollback and the real `handoff.status_retry(record, permit)` has succeeded. A new
UoW is then the original UoW for that new transaction attempt; the rolled-back
UoW is not reused or replaced before its outcome is settled. The sealed token
makes a different prepared argument reject rather than redefine the invocation.
This is an explicit continuation seam, not an automatic retry loop or policy.

The outer production reservation caller must retain the prepared/token pair over
that explicit continuation, just as the draft caller currently does. Today the
proposed `reserve_one_call` creates these locals and immediately returns/raises;
no production outer continuation has been identified. Implementation must either
place an explicitly authorized continuation within that still-live service call,
or provide a narrow same-task continuation callable that reads the exact retained
reservation permit/input from the actual handoff's most-recent acknowledgment.
For this proposal choose the latter: a budget-specific `_resume_reservation`
method, taking the actual handoff/record and mandatory facet/repository wiring,
reads and validates the retained original input and invokes the same wrapper
after real rollback/retry checks. It accepts no replacement prepared input,
UUID-only lookup, outcome flag or caller-selected revision. It performs no
automatic retry and cannot recover a foreign/new/retired invocation. Deserializing
and validating sealed original bytes is not preparation or re-signing.

Committed delivery recovery must first obtain the actual idempotent committed
acknowledgment from that same retained attempt, then use the separate read-only
canonical source/status verifier. It must not call `status_retry`, bind/claim the
committed token again or enter the first-write callback. Unknown/unclaimed are
not rollback and cannot select continuation. Cancellation remains propagated.

The invocation lifetime remains bounded by the existing acknowledgment slot.
Advancing to another mutation or retiring the operation must drop the slot's
reference to the old prepared-input permit/continuation. External references to
an immutable old token cannot be erased, but must fail actual owner/current-token
checks. No replay archive or extra retained owners are permitted.

## Required code/test impact, not implementation authorization

This direction changes the frozen bridge/handoff interface. The budget brief's
“Do not modify accepted bridge” and owned-file list therefore cannot both remain
unchanged if this correction is adopted. A separately bounded bridge/handoff
change and its review would be required before treating the existing budget
draft as a runnable contract. This report does not authorize that change.

- Bridge/handoff: narrow mandatory reservation issuance, immutable permit field,
  event-shape validation, actual-owner retained-input access for continuation,
  and dropping retained references when superseded/retired. Preserve original
  transaction outcome mechanics, identity fencing and single-attempt ownership.
- Budget/service/port: deterministic full prepared-input encoding/decoding;
  mandatory sealed issuance; full comparison before writes; the explicit narrow
  production continuation described above. Never retain handoff/record on shared
  service instances. Existing finance extraction and live checks remain required.
- Draft fixtures: issue via the genuine new reservation seam. Keep both changed
  request/attempt negatives with fresh valid signatures and same UUID. Add
  creation/expiry, signed snapshot/commitment and other quote/request drift;
  no tests may forge a positive sealed permit or fake acknowledgment.
- Exercise the actual production continuation with genuine original rollback
  and complete exit, same actual task, same permit, original bytes, fresh UoW,
  and unchanged source fields when live constraints are unchanged. Also exercise
  replacement-input calls directly against the real wrapper, asserting no INSERT.
- Add new-invocation/service re-entry, missing binding, copied/foreign token,
  foreign task, close, cursor advancement and retirement rejection; verify old
  input is no longer retained by the active slot. Keep live constraint drift,
  real commit cancellation and unresolved/incomplete-exit cases.
- Direct repository verifier tests at draft lines 835 onward are useful but do
  not alone prove the producer chooses replay from a real committed ack. The
  production continuation/recovery control flow needs its own genuine-UoW tests.

No test result is claimed. The complete-input binding and the explicit logical
continuation are one contract correction; the rejected alternative is adding a
second per-record or shared-service invocation owner.

## Examined source hashes

```text
ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1  source-writer-interface-report.md
89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b  source-writer-interface-root-adjudication.md
4f961f58c9b4f4acbacdd1d3bee8da6663e3ad1bcd38f1efb8362d40aaaa55d8  budget-writer-implementation-brief.md
fec7ca9923d55966ee7993636f3a5fcfc80c4a2a3c8f7f8043c51445024e7a0b  test_search_status_budget_writes.py
21962398937721b8b32e90f87baa2bff7cebc6bb3615f36889fa934caf7b494b  status_writes.py
571bc988679e13287d9df67076d5e3e41befff1f342ba647275d1226bdecbc20  operation_handoff.py
d08e8cea8b24042764380007d7dfeb7ee72dadd841b73c9a1b719ce9e4bfd558  guard.py
4d9e924d7c7dc3ce9842bf5d67c263594631ffbaa3dab9ae5ffbd6abfcd0be2c  consent_budget.py
```
