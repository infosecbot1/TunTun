# Private bridge executable contract — root review adjudication

2026-09-23. Internal sequencing clarification under the user's delegated small
design-change authority. No new phase, audit/source policy, owner, lease,
scheduler, task, retention or live-system authority. SOURCE-ONLY; no bridge
implementation is released by this note.

Root fully read contract42122855 (527 lines) and independent review203202b9
(e49cb1): C0/I2/M1, architecture aligned, executable contract needs fixes.
Root accepts all three findings. Revise only the existing execution-contract
document via apply_patch; preserve its bounded interfaces and staged/nondeployable
disclosure, then return to the same reviewer. No runtime/production/test edits.

## I1 — authorized outer preflight, never a wait inside the mutation UoW

Separate the actual authorized loop owner from the synchronous removal helper.
The genuine outer owner establishes exact authorized scope, fences/revokes
matching unclaimed work, drains only prior bound/claimed attempts through
original terminal exit and acknowledgment, and keeps that fence effective
before entering its mutation UoW. Unknown/incomplete original outcome stays
pending. Target IDs/source fences alone do not grant cancellation authority.

Inside the later UoW, capture and revalidate actual authorization and exact
source/current/index identities. Issue/bind the distinct lifecycle permit via
owner-controlled plumbing; claim before the first associated mutation and keep
all source release/deletion/status effects in that original UoW. If values must
cross the worker boundary for loop issuance, return only explicit primitive
descriptors and revalidate them in the writing callback. Commit/exit/ack remain
with that same outer owner. Never await an earlier transaction while holding
this new writer transaction, commit someone else's UoW, or have a worker invoke
loop-owned admission/cleanup checks.

Root confirmed current consent flow at6a2ff5: revoke can reuse an existing
active UoW; receipt append precedes the search apply_in_uow callback. That helper
cannot itself supply the required preflight. Identify the existing genuine
outer caller as requiring explicit integration/refactor and same-transaction
reauthorization; do not invent an authorization-free pre-cancel API or pretend
the current entered helper suffices. Unprepared in-UoW mutation must reject,
not wait. Keep lifecycle variants unreleased in the small body mechanics slice
until actual outer-owner plumbing and drift/unknown/ordering tests exist.

## I2 — cause/event decision linearizes at worker claim

Capture the bounded actual cleanup cause/scope generation used to choose a
failure/interruption terminal permit. Under the same short lock as claim,
validate generation and the selected event against the actual captured cause
set. A newly relevant cause before claim invalidates the old unclaimed permit;
settle its bound original UoW before issuing a new owned event from the unchanged
committed cursor. Never refresh the losing token. Interruption precedes error
when selecting the not-yet-claimed terminal event, exactly as accepted.

After claim, the original admitted transaction resolves normally. Known commit
preserves its real terminal result; subsequent causes/scopes use the already
accepted terminal-preserving close_requested edge, with real source proof,
resource cleanup and acknowledgment before finish. No failed-to-interrupted
rewrite or unconditional fail-pending substitute is introduced. On proven
rollback, select the next owned event from unchanged cursor/current actual
causes. Unknown remains unresolved. A committed receipt still takes precedence.

Generation distinguishes newly recorded causes/scopes rather than an unbounded
history of duplicate close requests. Preserve the closed six-cause set and
two physical scope buckets. Final generation check, actual finish_body and
one-shot sealing remain synchronous with no intervening await. Specify separate
queued-before-claim and claimed-before-new-cause tests, including error then
cancel in the same narrow bucket and a newly added wide scope.

## M1 — non-owning completion-task identity after real finish

Clear active body-task authority at finish as required. Retain only a non-owning
weak identity witness for the exact designated finishing asyncio task while its
one-shot completion permit is pending. Compare current_task by object identity
to that witness for completion binding/ack/retry; the token alone is not owner
proof. Clear witness on acknowledged completion/removal/retirement. A dead or
different task cannot take over; persisted pending work needs the distinct real
restart owner. No task join, new task, renewed lease or strong body-owner retain.
Existing original-UoW ownership during incomplete exit remains with that UoW's
original task and is not weakened by this witness.

Include this representation in the exact contract and its first TDD cases.
No tests are run in this correction lane: this is a source contract review,
not an implementation-fix test report. Actual behavioral RED/GREEN remains
mandatory when the source task is released.
