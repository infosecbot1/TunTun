# Search Status Task 2 — source-only publication interface preparation

2026-09-22. PREPARATION ONLY. No production/test source edits or runtime release.
Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Read this brief first. This task prepares the exact small lifecycle primitive
while the original Task 1A implementer fixes review findings. It is not a second
implementation lane and does not accept or bypass Task 1's review gate.

## Owned output

Only .superpowers/sdd/search-status-task2-publication-blueprint.md, via apply_patch.
All other paths are read-only. No tests, application imports, Python/SQL/Node,
dependency installations, network/browser/listener/device/provider/VPN/SSH,
installed DB/Keychain/credential access, Git writes or new worktree. Shell rg/sed,
hash and Git read-only inspection are allowed. Use current sources, not guesses.

Produce a compact concrete Task 2 interface/code-and-test blueprint. Trace only
the actual handoff/workflow/durable-source callers needed to prove its internal
publication API can implement the existing design. Resolve ordinary internal
API details, but explicitly flag contradictions rather than silently changing
the full design. Do not implement later durable/audit/authority tasks.

## Governing Task 2 (verbatim requirements)

**Files:** Create `apps/core/src/tuntun_core/services/search/status_lifecycle.py`; test `tests/unit/search/test_status_lifecycle.py`.

**Interfaces:** Define frozen `SearchOperationKey(household_id: UUID, operation_id: UUID, admission_sequence: int)`, `SearchOperationObservation(process_epoch: UUID, revision: int, key: SearchOperationKey | None, phase: SearchOperationPhase | None)`, and closed `SearchOperationPhase` values `starting`, `deciding`, `reserved`, `first_pass`, `validating`, `answered`, `rejected`, `no_web`, `closing`, `interrupted`, `failed`. Define `citation_from_evidence(*, receipt_outcome: Literal["answered_with_citations", "no_accepted_public_sources"] | None, validation_entered: bool | None) -> Literal["not_started", "partial", "validated", "rejected", "unavailable"]`. `None` validation means legitimate legacy unknown only. Define `legacy_display_key(issued_at: datetime, route_id: UUID) -> tuple[datetime, bytes]`, rejecting naive time. Monetary projection continues to use verified accounting, never this citation helper.

- Add the complete reducer test and timestamp/UUID display-order test; include frozen mutation rejection and equal-value publication revision tests.
- Add only callable frozen-type/publication/reducer scaffolds with the exact interfaces above so collection succeeds; the reducer scaffold returns `not_started` and observation publication initially retains its prior revision. Run `.venv/bin/python -m pytest tests/unit/search/test_status_lifecycle.py -q`; require behavioral failures for legacy unknown, valid/rejected/partial evidence and revision advancement. Missing modules, symbols or fixture/setup failures do not count as RED.
- Implement frozen types, exact checked constructors and this reducer body; callers must first verify receipt identity/outcome and operation consistency:
  - answered_with_citations -> validated
  - no_accepted_public_sources -> rejected
  - validation_entered is None -> unavailable
  - otherwise partial if validation_entered else not_started
- Make `legacy_display_key` return `(issued_at.astimezone(UTC), route_id.bytes)` after rejecting naive input.
- Implement `SearchStatusLifecycle.observe() -> SearchOperationObservation` as immutable snapshot only; producer-only publication checks exact epoch/key and increments revision on every accepted publication. It owns no provider call, task, lease, SQL transaction or decision authority.
- Re-run unit tests; require PASS. Review that this independently testable reducer is not claimed as delivered Search Status.

Required reducer cases:
(None, None, unavailable), (None, False, not_started), (None, True, partial),
(answered_with_citations, True, validated),
(no_accepted_public_sources, True, rejected).

## Binding design context

Design section 3:
An internal durable summary contains coverage version, household, operation UUID,
new admission sequence, turn/context-session references, revision, closed
phase/reason, validation_entered boolean, citation outcome, optional
route/reservation/receipt references, and timestamps. Do not duplicate charge totals.
A separate immutable process observation is content-free; no _Record, lease,
Task, plan, error object, prompt, answer, source or citation ID enters it.

_OperationHandoff.begin synchronously enters the admitted lease before the first
await. Immediately publish an immutable process STARTING overlay, then durably
allocate the next household sequence/start row before authority preparation can
reserve or produce a route. Failure to persist start fails that search operation
before provider work; its lease follows normal cleanup. Every later durable
transition uses exact operation/turn/sequence and expected revision. An older late
write cannot replace the current pointer.

Design section 6:
All new in-process observation values are frozen dataclasses/closed frozen
contracts with immutable nested fields; publication swaps one value and increments
a monotonic revision under the owning event-loop/lock discipline. Equal value
replacement still increments revision. Readers never retain a mutable dict or
private source object.

Search operation writers: workflow begin/stage/close plus durable-summary commit
callbacks after successful transaction; rollback clears an uncommitted overlay to
explicit failure, not fabricated persisted state. Owner read reconciles exact
durable summary revision. Handoff keeps private ownership and is not replaced by
this observer.

Plan global constraints relevant here:
- NO BLANKET EXECUTION RELEASE.
- No query, answer, source URL, citation registry, private subject label, secret,
  raw exception or mutable handoff record enters Search Status, logs, browser
  storage or audit source metadata.
- GET has no write, provider, WAN, cleanup, migration, grant or reservation effect.
- The optional experimental feature remains absent from production artifacts,
  routes, controls and runtime.
- Complete delivery requires actual later workflow writers, owner reader and
  source-connected composition; this primitive is not a reduced deliverable.

## Concrete questions to settle in the artifact

1. Exact constructor/runtime type checks, initial observation, producer-only
   methods, accepted/rejected publication rules and revision advance behavior.
2. How STARTING before allocation is represented by the exact prescribed nullable
   key/phase types without fabricating an admission sequence or hiding an active
   start as idle. How token/epoch/key fences prevent stale failed-start or old
   close callbacks from overwriting a newer operation. If prescribed types need
   more than an internal private token, identify the exact conflict.
3. How begin/committed-key attachment/stage/closing/terminal/reset would be used
   by the already-planned producer, keeping process revision distinct from durable
   revision and household sequence. No future SQL implementation.
4. Minimal adversarial unit matrix: immutable old snapshots; equal phase
   publication advances; wrong epoch/key/stale observation rejects without
   mutation; old operation cannot replace new; invalid exact primitive types;
   aware datetime UTC order and UUID tie-break; closed reducer input behavior.
5. Exact current source lines and constraints that justify API choices. Report
   genuine missing design authority separately from ordinary private API choices.

Write full result at the owned artifact and return only status/path/hash and
unresolved questions. Do not spawn other agents or implement/test code.

