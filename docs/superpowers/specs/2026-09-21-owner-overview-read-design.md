# Owner Overview read — design

2026-09-21. Accepted under delegated small-design authority after root's complete read, independent semantic adjudication and source-backed self-review. Source authorization remains task-by-task. Installed owner-app assembly remains separate. The existing TypeScript overview decoder parity repair is assigned independently.

## Contract

Implement existing `GET /api/v1/overview` and unchanged `OverviewView`: `generated_at`, `profile_count`, `active_profile_count`, `consent_health`, `pending_operation_count`. Preserve public bounds 0..16, 0..16, 0..128 and active ≤ total, including zero in the browser decoder. No new fields/routes/dependencies/migrations/authority/visibility/retention changes.

`profile_count` is the number of retained subject rows in the installed household; `active_profile_count` is active and non-revoked rows. This does not authorize inactive row details, reconstruct deleted subjects, or decrypt labels. A real authorized current owner implies at least one active subject in the same snapshot; inconsistency fails the reader without changing public zero acceptance.

`consent_health` is a nonblocking consent-record review advisory, not permission completeness. For every applicable purpose of each active subject: `granted`, `revoked`, `missing`, `not_yet_valid` are neutral; `expired` or `authority_changed` yields `needs_attention`. Otherwise the result is `ok`. Optional refusal/absence never makes consent unhealthy. Unknown/malformed/unverifiable source fails unavailable; no partial matrix or permanent successful `unavailable` placeholder. The summary grants nothing and does not alter existing per-profile metadata health.

`pending_operation_count` means **owner-console prepared operations**, not all approvals/jobs/household work. Count coherent `open` preparations whose expiry is strictly after observation, plus coherent `external_pending` preparations until their prepared state becomes terminal, even after expiry. Include retained old/revoked/expired sessions as operation provenance, not actionability. Exclude raw action/memory approvals and Privacy jobs, `executed`, `expired`, and elapsed `open`. No new UI count or misleading “all approvals” label is required.

## Files and interfaces

New `apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py` owns only detached metadata selection/parsing, no async calls or secret material:

```python
@dataclass(frozen=True, slots=True)
class OverviewSubject:
    subject_id: UUID
    profile_class: ProfileClass
    active: bool

@dataclass(frozen=True, slots=True)
class OverviewSnapshot:
    subjects: tuple[OverviewSubject, ...]
    pending_operation_count: int
    next_operation_change_at: datetime | None

type OverviewSubjectData = tuple[UUID, str, bool]
type OverviewSnapshotData = tuple[
    tuple[OverviewSubjectData, ...], int, datetime | None
]

def select_owner_overview(
    tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime
) -> OverviewSnapshotData:
    """Bounded metadata-only snapshot; invalid or oversized source raises."""

def overview_snapshot_from_data(data: OverviewSnapshotData) -> OverviewSnapshot:
    """Reconstruct exact domain records after the worker boundary."""
```

Worker-boundary correction, source-verified during Task 1: `run_sync` permits
registered contract enums, not the domain `ProfileClass`, and normalizes caller
dataclasses. Follow the existing `ProfileSnapshotData` pattern: only immutable
tuples with exact UUID/string/bool/int/UTC datetime scalars cross the worker;
profile class is its canonical `.value`. Reconstruct the exact frozen records
outside `run_sync` with `overview_snapshot_from_data`, validating exact tuple
shapes, at most 16 subjects, exact UUID/bool, canonical non-Guest ProfileClass,
pending count 0..128 and optional exact UTC boundary. Do not alter the shared
worker quarantine or its enum allowlist. This changes only the internal transfer
representation, not the public DTO, authority, SQL selection or count semantics.

New `adapters/sqlcipher/owner_overview_views.py` exposes `SqlOwnerOverviewReader(*, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort, authority: ProductionOwnerPasskeyAuthService, consents: ConsentService)` and `async overview(context: OwnerRequestContext) -> OverviewView`. Require exact factory/service/consent types, callable clock, exact household UUID; production auth's `require_uow_factory` must accept that same factory. No source bundle, keys, new public port or one-shot envelope is needed for this ordinary household SQL snapshot.

Modify only the overview construction/slot in `bootstrap/owner_read_views.py`; use its already-held household/factory/clock/auth/consents. Existing route helper remains unchanged and supplies ordinary post-read auth. Coordinate builder ownership with any concurrent approvals increment before editing.

## Bounded subject selection

Select only `id,household_id,profile_class,active,revoked_at,created_at,updated_at` from `subjects WHERE household_id=? ORDER BY id LIMIT 17`. Reject 17 rows, canonical-ID/time failures, non-integer/non-0/1 active values, Guest stored class, contradictory lifecycle and future-created/updated metadata. Require exact household and `created_at <= updated_at <= observed_at`; active requires no revocation. Inactive may have NULL revocation under the actual schema; when present, revocation must be canonical and not before creation or after observation. No ciphertext or template field is selected. Keep the owner subject active and present after authorization; zero active is unavailable.

Existing `owner_metadata_snapshots.select_profiles` selects encrypted labels and applies pagination/filter contracts, so do not reuse it for these counts. Reuse the public `parse_utc_storage`/`utc_storage` functions and local strict canonical UUID/int parsers; do not import unrelated private snapshot helpers.

## Prepared scope and bounded validation

Use metadata-only LEFT JOINs from `prepared_mutations pm` to `action_proposals p ON p.id=pm.proposal_id` and `admin_sessions s ON s.id=pm.admin_session_id`. A candidate belongs to the check if either joined household equals the installed household **or either join is missing**. Unknown-scope dangling nonterminal rows make the read unavailable rather than silently becoming zero; fully linked foreign-household rows are excluded. A disagreement between the two joined households involving the target fails. Do not require the retained session to be currently authenticated or its generations equal the current viewer.

Inspect every candidate whose prepared state is not terminal (`executed`, `expired`), including expired-open and malformed/NULL state; do not filter by timestamp or `origin` before validation. Otherwise malformed dates, wrong origins or broken bindings could disappear. Select no ciphertext, wrapped keys, display, parameters, commitment, grant secret or draft body.

**Internal inspection ceiling: 4,096 nonterminal candidate rows, query LIMIT 4,097.** This is a resource ceiling, not a public count limit: exceeding it returns unavailable and never a truncated count. It includes elapsed open rows until the existing expiry lifecycle reconciles them; this reader never expires/writes them. Up to 128 actual pending operations may succeed even with many excluded elapsed opens. Do not use LIMIT 129 over all nonterminal rows and mistake historical elapsed opens for pending overflow. Root accepts this bounded internal inspection ceiling; it creates no background cleanup task. It bounds returned rows, not a promised constant-time database scan or physical latency.

Validate canonical UUIDs for prepared/proposal/session/idempotency references; equality of prepared proposal ID, prepared admin session, proposal `session_id` and `admin_session_id`, and both idempotency keys. Zero-valued UUIDs are not categorically invalid under these exact-type contracts; impose no new nonzero rule. Require proposal `origin='admin'`, target household agreement and proposal subject equal retained session subject. Require canonical UTC preparation/proposal creation and expiry (`created <= observed_at`, `created < expires` independently for each record); preserve the expiry relationship stated below. Prepared state must be `open` or `external_pending`. Open requires a pending proposal without an execution receipt. External-pending must allow the real completion interval where the proposal is executed and claim succeeded but the separate prepared finalization has not committed (`actions/executor.py:1042`, `api/mutations.py:520–581`); do not require every external-pending proposal to remain pending. Require the existing proposal closed states and executed/receipt coherence; a succeeded claim's receipt must match an executed proposal's receipt. Validate optional metadata state coherence as in the prepared schema: open has no grant/claim/provider/receipt/executed timestamp; external-pending has grant/claim UUIDs and bounded provider name, no prepared receipt/executed timestamp. Do not infer current execution authority from those historical identifiers.

For external-pending, include a metadata-only claim join to check the exact proposal/grant/provider binding. Do not decide operation completeness from claim status alone: a claim may have settled while prepared-state reconciliation is outstanding. Accept the existing closed claim states with their own receipt/timestamp coherence; a missing/mismatched claim fails. Open must not have a claim or execution receipt. Preserve state-machine semantics using the actual repository `_claim_matches_prepared` implementation as a reference, not by calling a mutation/locking/decrypting repository method from GET. Any valid claim terminal status still counts while prepared state is external-pending. Final implementation must test the actual post-dispatch/prepared-reconciliation interval, not forbid a legitimate transitional graph.

Preparation/proposal interval relationship: require each record's own `created_at < expires_at`, both creation times no later than observation, and `prepared.expires_at <= proposal.expires_at`. Do not impose any ordering between the two creation timestamps or require equal expiry. `api/mutations.py:262` samples preparation time before awaiting staging, persists that earlier value at `:327`, and computes expiry at `:300` as `min(staged.expires_at, now + _MAX_PREPARED_LIFETIME)`. `services/actions/proposals.py:321,346` samples and persists a later staging time. `_require_staged` at `api/mutations.py:655–685` requires staged expiry after the initial time but does not require proposal creation before preparation. Test the actual writer with increasing deterministic clock values (`prepared.created_at < proposal.created_at`) and shorter preparation expiry. Also do not invent `proposal.created_at < prepared.expires_at`: long staging may leave the preparation elapsed while the proposal remains valid; validate its own intervals and exclude elapsed open preparation from the count.

Claim validation reuse: construct the existing scalar-only `services.actions.claims.ActionExecutionClaim` from canonical selected claim IDs, provider, closed state and UTC timestamps. Its `__post_init__` already validates exact UUID types, provider syntax, six states, timestamp order and receipt/sent/finished shape. This creates neither an authenticated claim authority nor a persisted commitment and performs no I/O, HMAC verification, decryption or mutation. Add only cross-row prepared/proposal/grant/provider/receipt equality and observation-time checks here; do not duplicate its state-shape table or construct `ActionExecutionClaimAuthority`/`PersistedActionExecutionClaim`.

Source-backed revoked-claim correction: an `external_pending` preparation with
`cancelled_subject_revoked` or `settled_subject_revoked` remains counted whether
its proposal is `pending` or `expired`, with no proposal/action receipt. The
revocation handler (`subject_revocation_handlers.py:494–501`) and executor
(`actions/executor.py:644–660`) commit disposal without expiring the proposal;
profile deletion (`data_lifecycle.py:2835–2868`, helper at :1973) also expires it
while leaving the preparation unresolved. Both are legitimate retained graphs.
Other non-succeeded claim states require a pending proposal with no receipt;
succeeded requires executed with its exact matching receipt. Do not infer
prepared completion from revocation or loosen unrelated state/binding validation.

Exact receipt membership clarification, proven by the Task 1 corruption test:
matching claim/proposal receipt IDs alone is insufficient. The action receipt
with that exact ID must also belong to that exact proposal. A different receipt
for the proposal cannot satisfy this check while both references point to a
foreign receipt. Check only this metadata relationship; no receipt-body read,
new receipt authentication authority or mutation is introduced.

Increment count for every valid external-pending and every valid open with `expires_at > observed_at`; reject 129 actual pending entries. `next_operation_change_at` is the minimum expiry among counted open rows only. Elapsed-open rows are validated then excluded. Do not collect expiry for external-pending, since elapsed preparation expiry does not end its retained operation.

## Auth, consent and time sequence

Use exact context/principal validation and immutable field reconstruction, installed-household equality, exact UTC clock and session window checks following current consent-reader practice. Always call actual production `require_current_in_uow` inside the same rollback-only UoW as all source reads; it checks the owner session and WebAuthn credential. Global sole-owner authorization is not necessary for household-scoped SQL aggregates; do not copy Privacy's global-process exclusivity rule.

1. Validate context/dependency identity before SQL; enter the exact factory UoW.
2. Sample authorization time after lock acquisition, validate session window, authorize and require exact unchanged returned context.
3. Sample `observed_at` after that await; reject backward time. Select detached overview data with `uow.run_sync`, then reconstruct exact records with `overview_snapshot_from_data` outside the worker.
4. For each active subject/class, use `applicable_consent_purposes` and real `ConsentService.assess_latest_in_uow` via `IdentityUnitOfWork`, always at `observed_at`. Validate exact `ConsentLatestAssessment`, its dataclass invariants and exact state/time values; any non-null latest receipt must be exact ConsentReceipt with the requested subject, purpose and installed household; collect every purpose, never stop early on first attention state. No label/draft decryption. Maximum 16×8 assessments.
5. Build exact OverviewView with retained `generated_at=observed_at`. Earliest boundary is minimum of all canonical assessment `next_change_at` and `next_operation_change_at`.
6. Sample terminal time; authorize again in the same UoW and require unchanged exact context. Sample after that await, verify no rollback, session still live and `now < boundary` if present. Await rollback and fully exit.
7. Synchronously sample clock/check context/session and earliest boundary once more after cleanup, reconstruct exact OverviewView from exact fields with strict validation, return. No SQL after exit. Any crossed boundary fails unavailable rather than resampling the DTO.

The existing generic route performs another ordinary auth await afterward. This result is a transaction snapshot evaluated at `generated_at` and checked through reader cleanup—not an atomic guarantee through later route auth, serialization, middleware or network delivery. Do not add a Privacy-style terminal envelope or claim perpetual freshness. A fresh GET re-evaluates the snapshot.

Expected reader faults become the existing owner-read unavailable response at the route; cancellation propagates. No commit/expiry reconciliation/audit writes, no decrypted display/labels, no native/provider calls. Existing proof nonce writes and ordinary route-auth commits remain unchanged.

## Acceptance and boundaries

Real head-migrated private SQLCipher + actual production owner auth; canonical signed consent fixtures for all six states; independent source/snapshot and reader/composition gates; exact HTTP serialization/current auth; traps for writes and decryption. Test source bounds, dangling joins, old sessions, late external-pending, transition crossings during auth/rollback/exit and cancelled cleanup. Root's separate decoder parity change must pass unchanged zero-acceptance and enum/range/active≤total tests before whole-increment acceptance. No public schema regeneration is needed.

This completes one overview source integration, not installed serving, approval projection, consent mutation/enrollment, or any external commissioning. Root has fully read and self-reviewed this design and plan; separate task briefs authorize implementation. Actual snapshot facts are distinct from current authority and eventual physical delivery.
