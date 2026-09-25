# Owned reservation retry — adopted internal contract amendment

2026-09-23. Internal design correction under the user's delegated small-design
authority. No public permission, retention policy, GateB, financial amount/rate,
automatic retry, installed or external authority changes. SOURCE DESIGN ONLY;
code release follows current repository correction acceptance and runtime handoff.

## Evidence, alternatives and decision

Root fully read diagnosis6f3a1a38c4b7ebeff61036dc81ef5aa549a5d9d8e0135f68429dfe9a5072d694
in ba495b; actual bridge mutation/ack/retry, handoff begin/check/publish/answer,
and signed pricing preparation were inspected. The actual token binds only
reservation UUID, key/revision and admission, not original request/attempt or
signed preparation. A new validly signed request under the same UUID cannot be
distinguished after rollback. The new draft's immutable-input negatives reveal
an interface gap, not an executed code failure.

The three approaches considered are: lexical locals only (do not survive a
propagated exception); an additional per-record invocation holder (duplicates
the existing one-attempt lifetime); immutable input sealed into the existing
authentic permit (chosen). No shared-service owner map or transaction broker.

Adopt complete canonical prepared-input bytes retained by the existing permit
and slot. An exact repeated transaction is a continuation of one logical
reservation invocation, not resurrection of its Python coroutine. Existing
same-task owner, original UoW, rollback proof and captured revision rules remain.

## Mandatory issuance and input binding

Add private field `_reservation_input: bytes | None` to the existing immutable
SearchStatusMutationPermit. It is nonempty exact bytes ONLY for bind_reservation;
all other events have None. Start permits and _SourceIds are unchanged.
Use a bounded 1,048,576-byte in-memory envelope limit for this private value;
financial decoding also retains existing individual request/pricing bounds.
This is a defensive memory limit, not a new stored/source contract or permission.
Bridge validates primitive type/length outside its slot lock; it does not parse,
price, sign, decode, call user code or verify finance while holding that lock.

Required private handoff seam:

```python
def status_reservation(self, record: _Record, *, reservation_id: UUID,
                       prepared_input: bytes) -> SearchStatusMutationPermit: ...
```

It requires the actual current record/active body task, `record.phase ==
'DECIDING'`, no plan/closing, and the same deciding cursor/empty reservation
preconditions as today's bind_reservation issuance. It issues the ordinary real
identity token in the existing one-attempt slot, with exact source UUID and
sealed input. The generic status_mutation path REJECTS bind_reservation, so a
missing input cannot create an alternate issuer. Other event issuance and the
three-method worker facet remain unchanged. Private bridge implementation may
share its existing mutation kernel, but no optional production reservation path.

Budget preparation encoding covers every original input: full canonical request,
UUID, creation/expiry, explicit quote-success/failure, exact signed pricing snapshot
and commitment, all primitive pricing fields used by the kernel. Use a closed,
versioned canonical schema in guard.py with exact field/type/size validation.
Encoding/decoding pure data does not invoke UUID/time generation, pricing or
signing. The financial kernel independently revalidates signed input. No raw
owner/UoW/callback or mutable quote object is retained in prepared data.

Use exact pure guard helpers `_prepared_reservation_input(prepared) -> bytes`
and `_prepared_reservation_from_input(payload: bytes) -> _PreparedReservation`.
BudgetReservePort includes them for the real service's issuance/continuation.
These helpers have no authority or transaction effect and never replace the
kernel's source/signature verification. The constructor/data layout of
_PreparedReservation remains private; tests need not forge that class.

SearchBudgetService prepares once, encodes once, and uses status_reservation.
Before opening a source-write UoW, _reserve_search compares its complete encoded
input to the authentic token's baseline, in addition to exact owner/event/UUID
checks. A changed request/attempt/time/expiry/quote/commitment rejects BEFORE
source INSERT even when freshly signed and internally valid. Matching bytes
alone never authorize a write: bind/worker claim/original outcome still govern.
The callback revalidates prepared values before insertion; repository binding
checks exact persisted source identities/times and authenticated finance against
the captured input where represented. Frozen/unknown-price denial intentionally
omits pricing columns; do not invent a snapshot solely for comparison.

## Explicit continuation and committed read recovery

Provide one private read-only handoff lookup:

```python
def _status_reservation_attempt(self, record: _Record
    ) -> tuple[SearchStatusMutationPermit, Literal['rolled_back', 'committed']]: ...
```

It requires the current active deciding task/record (same DECIDING/no-plan checks
as issuance), no close/retirement/pending attempt, the exact most-recent authentic
reservation permit with sealed input, and its genuine resolved acknowledgment.
Rollback requires unchanged captured key/revision; committed requires captured
key and resulting r+1 with the matching reservation source. Reject unknown,
unclaimed, incomplete exit, superseded ack, changed cursor, foreign task/record,
post-plan answer task, cleanup owner and retired operation. This is not a public
observation DTO or authority lookup by UUID/revision supplied by a caller.

Use that lookup in a narrow SearchBudgetService continuation:

```python
async def _resume_reservation(self, *, handoff: _OperationHandoff,
                              record: _Record) -> BudgetReservation: ...
```

Read and decode only sealed retained input, never replacement input. On genuine
rolled_back, actual status_retry must succeed before executing the same mandatory
guard wrapper in a fresh original UoW. Recheck live current time/month/expiry,
provider review/freeze/commitments without changing original financial inputs.
On committed, perform only the exact read-only source/status verifier and rebuild
the ordinary result from the canonical source; never bind/claim/reprice/sign/write.
Recheck actual owner after read exit. Preserve cancellation and primary failures.
No auto-loop, new outcome flags, latest-SQL authority or fresh service invocation
fallback. A new reserve_one_call remains a new invocation and cannot substitute
for continuation. Later workflow integration must invoke recovery only from its
actual owner; this private method does not introduce a new user-visible retry policy.

### Committed read/result seam (source-review I1 resolution)

Root verified review2ff66f26 against the actual service/port (which owns no UoW
factory) and guard (which already owns that factory and finance evidence). The
repository verifier returns None. Exposing the factory to the service would
duplicate finance reconstruction there; returning a previously cached result
would evade current canonical-source verification. Use one private guard read
method, also required by BudgetReservePort:

```python
async def _read_committed_search_reservation(
    self, prepared: _PreparedReservation, *, handoff: _OperationHandoff,
    record: _Record, ownership: SearchStatusMutationPermit,
    status_repository: _ReservationStatusWriter,
) -> BudgetReservation: ...
```

Before opening the read, require `_status_reservation_attempt(record)` to return
that exact authentic permit and committed outcome, and require complete encoded
prepared-input equality. Use the guard's existing factory for one read-only UoW.
Its callback captures only immutable input/permit and trusted guard/repository,
never handoff/record. In that same callback invoke the exact status verifier at
the captured key/r+1/source ID/creation time, compare all represented canonical
request/turn/attempt/usage/creation/expiry/signed-pricing fields against the sealed
input, and reconstruct BudgetReservation from the authenticated stored source.
Reuse genuine finance/source verification; no copied or weakened validator.
Frozen/unknown-price denial may legitimately omit stored pricing. Verify this
outcome-specific shape rather than requiring or synthesizing absent pricing.

After successful complete read exit, repeat the narrow actual committed lookup,
requiring identical permit identity and captured resulting cursor. A mere
handoff.check is insufficient. Propagate cancellation and any mismatch; return
only the verified ordinary result. Never claim/bind/acknowledge this read as a
status mutation, invoke the reserve kernel, commit a write, reprice/sign/prepare,
or reevaluate live policy to change the original committed result. This method
adds no guard-held operation state, owner, broker or public replay authority.
The service's committed branch must call it; the rollback branch still uses
the existing mandatory _reserve_search after genuine status_retry.

Committed lookup uses the actual DECIDING/no-plan record, but accepts the
reservation-only resulting cursor in reserved or deciding phase according to
the genuine allowed/denied source. It must not reuse issuance's empty-source
cursor predicate. Rollback uses the original deciding/empty-source r cursor.

Lifetime stays in the existing slot/most-recent acknowledgment. A later mutation
supersedes old recovery eligibility; completion/retirement drops retained permit
references. External immutable-token references do not authorize reuse. Do not
add a replay archive, strong retained task on a shared service or another owner.

## Test-first implementation/review obligations

- Bridge/handoff genuine tests: missing/empty/oversized/non-bytes payload,
  generic unsealed issuance, copied token/record and wrong task; unchanged
  original claim/commit-exit mechanics; input retained across real rollback,
  same-current-owner lookup, superseding mutation/close/plan handoff/retirement
  rejection and cleared active references. Mechanics-only byte fixtures do not
  prove authentic pricing; actual financial tests supply that proof.
- Preserve the prepared budget draft's changed request/attempt/UUID/token cases,
  add changed creation/expiry and validly changed signed price/commitment/usage
  cases, plus actual service _resume_reservation through genuine UoWs. Never
  replace these with UUID-only equality or a mocked signature verifier.
- Production continuation tests prove decode without new prepare/UUID/clock
  capture/signing, real same-token rollback/retry and source field equality;
  current constraints may still legitimately change allow/deny outcome.
- Committed continuation is read-only even after lost delivery. Unknown or
  incomplete outcome stays fenced; original-task close recovery is still the
  only way to complete a pending original exit. No secondary exception erases
  primary cancellation/failure.
- Test the actual guard/port committed read path, including canonical-result
  reconstruction for allowed and each denial shape, changed represented source
  fields despite otherwise genuine signatures, and close/supersession before
  read exit. No current-policy drift may reclassify the committed result.
- Independently review the exact bridge/handoff delta with actual finance
  integration; re-run accepted bridge/transaction tests and all owned budget/
  mutation/persistence gates. No source acceptance until the actual requirement
  and caller behavior are demonstrated. Prior 108 is historical for that later
  changed bridge, not automatic proof of the amended interface.

This amendment overrides only the unsealed reservation issuance and literal
original-coroutine wording in the adopted source-writer report, and the upcoming
budget brief's prohibition on this exact bridge/handoff correction. The current
repository author still owns runtime; no concurrent bridge/source edit is released.
All remaining Task3/Phase1 requirements and every standing external/Git/policy
hold persist. Current budget draft and implementation brief need these exact
scope/API amendments before dispatch; they are not executable acceptance yet.
