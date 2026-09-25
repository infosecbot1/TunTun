# Search Status Task 2 — publication primitive blueprint

Status: preparation only. This is the bounded source-and-unit-test contract for
`apps/core/src/tuntun_core/services/search/status_lifecycle.py` and
`tests/unit/search/test_status_lifecycle.py`. It does not deliver Search Status,
wire the workflow, or authorize durable, audit, owner-read, route, provider, or
composition work.

## 1. Exact public value contract

Use `dataclass(frozen=True, slots=True)` for both public values. Use the literal
alias below rather than an open string or enum whose member objects would change
the prescribed call shape:

```python
SearchOperationPhase = Literal[
    "starting", "deciding", "reserved", "first_pass", "validating",
    "answered", "rejected", "no_web", "closing", "interrupted", "failed",
]

@dataclass(frozen=True, slots=True)
class SearchOperationKey:
    household_id: UUID
    operation_id: UUID
    admission_sequence: int

@dataclass(frozen=True, slots=True)
class SearchOperationObservation:
    process_epoch: UUID
    revision: int
    key: SearchOperationKey | None
    phase: SearchOperationPhase | None
```

Constructor checks are exact, not coercing:

- `household_id`, `operation_id`, and `process_epoch` must have
  `type(value) is UUID` and must not be the nil UUID.
- `admission_sequence` must have `type(value) is int` and be at least one;
  `bool` is rejected.
- `revision` must have `type(value) is int` and be non-negative; `bool` is
  rejected. It is a process publication counter, not a durable revision.
- A non-null key must have `type(key) is SearchOperationKey`. A non-null phase
  must have `type(phase) is str` and be one of the eleven literals above.
- `(key=None, phase=None)` is the idle/reset shape. `(key=None,
  phase="starting")` is the required pre-allocation active shape. Keyless
  `closing`, `interrupted`, and `failed` are also valid so cancellation or start
  persistence failure can be represented without inventing a sequence.
  `deciding`, `reserved`, `first_pass`, `validating`, `answered`, `rejected`,
  and `no_web` require a key because durable start must precede authority
  preparation. A non-null key with a null phase is invalid.

Type-shape failures raise `TypeError`; well-typed domain/range/cross-field
failures raise `ValueError`. Constructors never normalize or generate IDs.

The pure helpers have these exact signatures and behavior:

```python
def citation_from_evidence(
    *,
    receipt_outcome: Literal[
        "answered_with_citations", "no_accepted_public_sources"
    ] | None,
    validation_entered: bool | None,
) -> Literal["not_started", "partial", "validated", "rejected", "unavailable"]:
    ...

def legacy_display_key(
    issued_at: datetime,
    route_id: UUID,
) -> tuple[datetime, bytes]:
    ...
```

`citation_from_evidence` accepts only exact `str` values in the two-member set
or `None`, and exact `bool` or `None`. Reject wrong primitive types with
`TypeError` and an unsupported exact string with `ValueError`. Its complete
precedence is:

```python
if receipt_outcome == "answered_with_citations":
    return "validated"
if receipt_outcome == "no_accepted_public_sources":
    return "rejected"
if validation_entered is None:
    return "unavailable"
return "partial" if validation_entered else "not_started"
```

Receipt outcomes deliberately win before the nullable legacy flag. The caller,
not this reducer, must first prove receipt identity/outcome and operation
consistency. The helper must not be reused for money; cost remains derived from
verified reservation/settlement accounting.

`legacy_display_key` requires an exact `datetime`, an exact non-nil `UUID`, and
an aware time (`tzinfo` and `utcoffset()` non-null). Reject naive time with
`ValueError`; do not assume local time. Return exactly
`(issued_at.astimezone(UTC), route_id.bytes)`. Thus equal instants sort by UUID
bytes and equivalent offsets normalize to the same UTC instant.

## 2. Lifecycle and producer-only publication API

`SearchStatusLifecycle(process_epoch: UUID)` validates an exact non-nil epoch
and starts with:

```python
SearchOperationObservation(process_epoch, 0, None, None)
```

It owns one ordinary synchronous lock, one current frozen observation, and one
optional opaque private publication handle. It owns no provider call, async
task, lease, mutable handoff record, SQL transaction, durable revision, receipt,
decision, or cleanup authority. No method awaits or invokes a caller callback.
`observe() -> SearchOperationObservation` returns the current frozen value under
the lock; returning the immutable object itself is a snapshot, not a mutable
view.

The producer API is synchronous and concrete:

```python
def begin(
    self,
    expected: SearchOperationObservation,
    *,
    household_id: UUID,
    operation_id: UUID,
) -> tuple[_SearchOperationPublication, SearchOperationObservation]: ...

def attach_committed_key(
    self,
    publication: _SearchOperationPublication,
    expected: SearchOperationObservation,
    key: SearchOperationKey,
) -> SearchOperationObservation: ...

def publish_phase(
    self,
    publication: _SearchOperationPublication,
    expected: SearchOperationObservation,
    *,
    key: SearchOperationKey | None,
    phase: SearchOperationPhase,
) -> SearchOperationObservation: ...

def reset(
    self,
    publication: _SearchOperationPublication,
    expected: SearchOperationObservation,
    *,
    key: SearchOperationKey | None,
) -> SearchOperationObservation: ...
```

`_SearchOperationPublication` is a frozen, `slots=True`, `init=False`,
`eq=False`, `repr=False` identity capability issued only by `begin`. It retains
only its issuer identity, process epoch, household ID, operation ID, and a
self-identity sentinel. It is never returned by `observe`, serialized, persisted,
or exposed to the owner reader. This follows the existing opaque-handle pattern
in `services/privacy/observations.py:44-69`.

All producer methods execute the following checks and swap under the same lock:

1. `expected` is an exact `SearchOperationObservation`, its epoch is the
   lifecycle epoch, and every field equals the current observation. A different
   revision, key, or phase is stale. Equality is sufficient for the value check;
   handle identity supplies callback ownership.
2. The handle is exact, was issued by this lifecycle, has a valid self-identity,
   matches the lifecycle epoch, and is the currently active handle. A foreign,
   reset, or superseded handle is rejected even if it presents a freshly read
   observation.
3. `attach_committed_key` is accepted only from keyless `starting`; the key's
   household and operation IDs must exactly equal the private handle binding.
   It preserves phase `starting` and adds only the committed sequence-bearing
   key.
4. `publish_phase` requires its `key` to exactly equal `expected.key`; it cannot
   attach, replace, or remove a key. The phase must pass the closed-type and
   key/phase-shape checks above.
5. `reset` likewise requires the exact current key, publishes `(None, None)`,
   and invalidates the handle. It does not decide whether cleanup is complete;
   the handoff owner decides when calling it is legal.
6. Every accepted call, including begin, key attachment, equal-phase
   replacement, terminal publication, and reset, constructs a new observation
   with `revision = current.revision + 1`. Rejected calls leave observation,
   revision, and active handle unchanged.

Malformed arguments raise `TypeError`/`ValueError` as above. A well-formed but
foreign, stale, inactive, or mismatched publication raises `PermissionError`
with a content-free stable code. Do not catch failures and return a boolean.

`begin` is accepted only when there is no active handle. It compares the exact
expected idle observation, issues the private handle, and publishes keyless
`starting`. This deliberately does not duplicate `_OperationHandoff` lease or
transition authority. The producer must reset the prior handle after its owned
cleanup before beginning another operation.

### Why STARTING and stale callbacks are safe

The required public shape can distinguish idle from pre-allocation activity:
idle is `(None, None)` and active pre-allocation is `(None, "starting")`. No
fake `admission_sequence` is needed. A public `(epoch, key)` fence alone is not
enough while the key is null: two starts in one process would be an ABA shape.
The monotonic expected revision rejects an old snapshot, and the private active
handle rejects an old failed-start or close callback even if defective caller
code re-reads the new observation. Once attached, the exact key additionally
fences household, operation, and sequence. Restart changes `process_epoch`.

Therefore the prescribed public types need no extra public field. The private
identity handle is required; permitting keyless callbacks to publish using only
`observe()` would be a genuine stale-overwrite bug. A rejected callback must
never retry by substituting a fresh observation or the newer operation's handle.

## 3. Planned producer usage (no durable implementation here)

1. `_OperationHandoff.begin` first establishes exact admission and enters its
   lease. Immediately afterward, before the first await, the workflow creates
   the operation UUID and calls lifecycle `begin`, publishing keyless
   `starting`.
2. The future durable start transaction receives the same household/operation
   IDs. Only after successful commit does its owner call
   `attach_committed_key`. A rollback or known failure publishes keyless
   `failed` (or `interrupted` for authoritative interruption) on the same
   handle, runs normal handoff cleanup, and then resets. It never fabricates a
   key or persisted state.
3. After committed attachment, the workflow publishes `deciding` before
   authority preparation, then uses `publish_phase` for actual `reserved`,
   `first_pass`, and `validating` entry points. `validation_entered=true` is a
   durable-source fact written before the validation loop; the process phase is
   only an overlay.
4. Close ownership publishes `closing` on the exact handle/key. Authoritative
   cleanup outcome publishes `interrupted` or `failed`. A durable no-web source
   publishes `no_web`; verified committed receipt outcome publishes `answered`
   or `rejected`. The lifecycle never infers these choices.
5. After the handoff's owned finish/cleanup and required durable callback have
   completed, the producer calls `reset`. A later operation receives a new
   handle and a higher process revision.

Process publication revision, durable summary revision, and household admission
sequence are three separate counters. None initializes, overwrites, or predicts
another. A durable commit callback must carry the observation and handle from
its own operation; if a close races the callback, rejection is surfaced to the
future coordinator/reconciliation path, never silently applied to current state.

## 4. TDD and adversarial unit matrix

Write the complete tests first against the signatures above. The collection-only
scaffold must include callable frozen types/helpers/methods; its reducer returns
`not_started` and its accepted publication retains the prior revision. The RED
run must collect and fail behaviorally for legacy unknown, partial, validated,
rejected, and publication revision advancement. Import, fixture, or setup
failures do not count.

The final test file covers:

- The five required reducer cases exactly:
  `(None, None, unavailable)`, `(None, False, not_started)`,
  `(None, True, partial)`,
  `(answered_with_citations, True, validated)`, and
  `(no_accepted_public_sources, True, rejected)`.
- Closed reducer inputs: invalid receipt string, wrong receipt primitive,
  integer/string validation flags, and the receipt-first behavior for each
  valid receipt literal.
- Frozen mutation rejection for key and observation, plus proof that an old
  snapshot retains its fields after later publication.
- Initial `(epoch, 0, None, None)`, keyless starting, exact committed-key
  attachment, and strictly increasing revision for every accepted call.
- Equal key/phase publication still advances revision and returns a distinct
  frozen observation.
- Foreign process epoch/handle, wrong household/operation/sequence key, stale
  observation, malformed exact primitives, and publication after reset all
  reject without any state or revision change.
- Operation A fails or terminates and resets; operation B begins; A's old handle
  cannot publish even when paired with B's freshly observed snapshot. An old
  keyed close callback likewise cannot replace B's keyless or keyed state.
- Admission sequence zero/negative/bool, revision negative/bool, nil/wrong UUID,
  open phase string, invalid key/phase shapes, and naive datetime all reject.
- `legacy_display_key` normalizes non-UTC aware offsets, orders distinct
  instants, and for an equal UTC instant orders by `UUID.bytes`, not UUID text or
  insertion order.

Run only `.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q`
for RED and PASS during Task 2. Review the module for forbidden imports and for
absence of content-bearing fields. Passing this unit test delivers only the
primitive, not Search Status.

## 5. Current source anchors for the future writer

- `services/search/operation_handoff.py:114-133` validates the exact admitted
  turn, acquires the active binding lease synchronously, and installs the owned
  record. `workflow.py:802-821` calls this begin before `_decide`'s first await;
  `_decide` first awaits authority preparation at `workflow.py:823-835`. These
  are the exact insertion points for keyless `starting` and durable start before
  provider-affecting preparation.
- Handoff publication/ownership already uses the exact record and lease:
  `operation_handoff.py:135-147` checks close/lease and publishes the plan;
  `:149-167` validates the same plan/admission before resuming; `:169-190`
  finishes or routes failure through owned cleanup. The status primitive must
  not replace `_Record` or its lease.
- Close is exact-turn scoped at `operation_handoff.py:192-206`; requesting it
  sets `record.closing` and owns the cleanup task at `:224-248`; cleanup resumes
  and finishes the same record at `:306-342`. The observation may represent
  `closing` but may not retain `_Record`, `_Cleanup`, a task, plan, or exception.
- Workflow no-web and failure exits are at `workflow.py:810-821`; answer
  ownership and terminal finish are at `:915-937`. Route authorization and the
  orchestrator handoff occur at `:939-974`, and the exact decision code is copied
  only after the checked outcome at `:973-980`.
- The actual first-pass result is accepted at `services/search/two_pass.py:191-200`;
  source validation begins at `:201-208`; answer citation validation is at
  `:238-252`. These justify `first_pass` followed by explicit `validating`, not
  deriving validation from generic `ANSWERING`.
- Receipt drafts close the outcome to the two literals at
  `services/search/receipts.py:87-112`. The store verifies route binding and
  commits at `:166-199`; result shape binds citations and decision at `:264-289`.
  The answered and limitation receipt writes are invoked at
  `two_pass.py:253-268` and `:270-297`. Terminal `answered`/`rejected` must follow
  this verified committed evidence.
- Monetary truth is built from verified settlement into the receipt at
  `services/search/receipts.py:237-260`, with terminal settlement checks starting
  at `:301`. This is independent of `citation_from_evidence`.
- Exact-type practice is current: workflow rejects non-exact/nil turn UUIDs at
  `services/search/workflow.py:380-383`, while session admission checks exact UUID
  primitives at `services/sessions/manager.py:657-659`.

## 6. Unresolved authority outside Task 2

- The primitive cannot settle the future audit-source contract for durable
  pre-decision failure/no-web history, authenticated household lineage,
  retention, or deletion. The design's existing audit-policy dependency remains
  a gate for those later writers/readers; Task 2 must not create a sidecar or
  claim that authority.
- The future workflow/durable integration must serialize or explicitly reconcile
  the commit-callback-versus-close race. This primitive safely rejects stale
  publication but cannot decide whether a transaction committed or which durable
  transition is authoritative.
- Exact mapping from every current private handoff disposition (`SUCCEEDED`,
  `CLOSED`, `CLEANUP_FAILED`, cancellation/error) to the minimized terminal
  phases requires the later source-backed workflow/audit task. Task 2 exposes
  the closed phase values but must not guess that mapping.

There is no unresolved Task 2 public-shape conflict: keyless `starting` is
visible, a private identity handle plus epoch/revision/key fences stale writers,
and public observation remains exactly the prescribed nullable key/phase shape.
