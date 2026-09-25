# Search Status Task 3 repository foundation — implementation blueprint

2026-09-22. Source-only preparation. No implementation, migration creation,
runtime execution, SQL, tests, provider activity, or release is claimed.

**Goal:** implement authentic historical selection and the durable operation
foundation, then complete its producer, recovery and consumer connections before
claiming Task 3 acceptance. This document separates those obligations; a
permanently unavailable partial implementation is not the delivery.

**Architecture:** one exhaustive installation barrier, one household sequence
watermark/current pointer, one bounded current operation per household, and one
source-coupled metadata index entry per retained route. Reopen real accounting
and receipt sources in the caller's transaction. The process publisher is Task
2's independent immutable primitive and provides no durable or cleanup authority.

**Tech stack:** existing SQLCipher/SQLite, SQLAlchemy driver SQL inside the
existing synchronous UoW, its serialized async `run_sync`, canonical contract
parsers, existing budget evidence/pricing verification, synthetic scratch tests.

For future implementation use the existing root-coordinated execution lane.
This preparation authorizes no child agents, commits, installed database work,
or application execution. All checklist items below are future work, not work
performed by this blueprint.

## 1. Inputs, graph, and exact scope

Read first: `search-status-task3-repository-blueprint-brief.md`; read the complete
`search-status-task3-persistence-preflight.md`, independently matching SHA-256
`dfe2fea8adf2b6cf4b27c13c4839cc9c02a6ba97b6a2f64b06f650bd45d64dc7`.
Controlling design: `search-status-design-draft.md` sections 1–3 and 7–9, and its
immutable producer/read fence. Task 2 public contract is taken only from
`search-status-task2-publication-blueprint.md`, not its in-progress source.

Fresh static scan of every `apps/core/migrations/versions/*.py` revision and
down_revision confirms one linear chain `0001_foundation` through
`0022_owner_approval_evidence`. The latter's parent is
`0021_child_memory_locators`; its SHA-256 is
`9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d`, matching
the accepted source. Root acceptance is recorded in
`owner-approval-evidence-schema-root-final.md` and
`owner-approval-source-acceptance.md`. `0014_argon2id_human_credentials` is only
the last Git-tracked revision. Untracked revisions 0015–0022 remain accepted,
uncommitted, undeployed working-tree sources.

Future sole migration writer must re-read the entire actual graph immediately
before authorship, record its current head/hash, and stop on a second head or
another active migration writer. Create exactly
`apps/core/migrations/versions/search_status_lifecycle.py`, revision
`search_status_lifecycle_v1`; use `down_revision = "0022_owner_approval_evidence"`
only if that is still the actual accepted sole head. No Alembic operation ran
during this inspection.

Required creation paths:

- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`:
  schema mapping, frozen evidence, typed errors, install/select/CAS/source links.
- `apps/core/migrations/versions/search_status_lifecycle.py`: schema and an
  incomplete marker only, never an unverified data backfill.
- `tests/integration/search/test_search_status_persistence.py`: actual scratch
  source chains, interruption, isolation, corruption and recovery coverage.

Required existing ownership paths:

- `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`: mandatory-head
  integration using the existing backup/exclusive migration transaction. Its
  current implementation discovers Alembic head; do not invent a numeric registry.
- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`,
  `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`, and
  `apps/core/src/tuntun_core/services/transactions/protocols.py`: typed repository
  facade integration if needed by consumers, preserving transaction ownership.
  `execute`, `exec_driver_sql` and `run_sync` already suffice; do not add a second
  transaction mechanism or cosmetic edits solely to make a file list look met.
- `apps/core/src/tuntun_core/services/budget/guard.py`: atomic reservation link,
  including real denied reservations, with exact operation ownership.
- `apps/core/src/tuntun_core/services/search/route_authorization.py`: canonical
  route verification, atomic route link, and the central owned removal seam.
- `apps/core/src/tuntun_core/services/search/receipts.py`: shared source verifier,
  immutable receipt parsing and atomic receipt/index link.
- `apps/core/src/tuntun_core/bootstrap/lifecycle.py` and
  `apps/core/src/tuntun_core/bootstrap/container.py`: pre-readiness recovery
  ownership and composition using the exact shared storage/budget dependencies.

Those five producer/startup additions are root-adopted scope. The I1–I3 correction
in section 10 additionally requires the real handoff issuance/revocation seam
and its narrowly scoped private fence module; the original source-only repository
signatures cannot establish that ownership by themselves. Read-only inspection
also used `services/budget/accounting.py`, `services/budget/evidence.py`,
`services/budget/reconciler.py`, `services/providers/call_repository.py`,
`services/storage_time.py`, `packages/contracts/src/tuntun_contracts/search.py`,
and the fixtures/tests named below to establish actual contracts. No provider
call writer modification is required: exact calls are reopened by reservation.

Later required workflow integration uses already-designated
`services/search/workflow.py`, `mode_policy.py`, `consent_budget.py`,
`two_pass.py`, and mandatory ownership-fence integration in
`operation_handoff.py`; Task 4 owns `services/search/decision_audit.py`. These
are named handoff obligations, not additional foundation implementation release.

## 2. SQL representation and constraints

The following is a precise proposed schema, not executed SQL. All UUID columns
in these new tables store canonical `UUID.bytes` as BLOBs. Existing source IDs
are converted to their canonical string form only when reopening the existing
text-keyed source. This avoids interpreting UUID text collation as chronology.
Every non-null UUID column has this exact additional CHECK, with `x` replaced
by its column name:

```sql
CHECK (typeof(x)='blob' AND length(x)=16
       AND x<>X'00000000000000000000000000000000')
```

For nullable UUIDs use `CHECK (x IS NULL OR (...same predicate...))`.
Every non-null timestamp column has
`CHECK (typeof(x)='text' AND length(x)=27 AND length(CAST(x AS BLOB))=27)`;
nullable timestamps use the explicit `x IS NULL OR (...)` form. Repository
validation additionally requires an exact round trip through `parse_utc_storage`
and `utc_storage`; length alone never proves a date. All integer checks include
`typeof(x)='integer'`, not affinity/coercion alone. Public method inputs reject
bool where int is required before SQLite binding.

The DDL below includes the relational/state constraints; expand the UUID/time
checks just defined onto **every** listed UUID/time column in the migration.
No source FK to `runtime_settings` is fabricated from a parsed suffix. The
producer transaction and canonical-source verifier enforce that relationship.

```sql
CREATE TABLE search_status_coverage (
  singleton INTEGER NOT NULL PRIMARY KEY CHECK(singleton=1),
  projection_version INTEGER NOT NULL CHECK(projection_version=1),
  writer_protocol_version INTEGER NOT NULL CHECK(writer_protocol_version=1),
  state TEXT NOT NULL CHECK(state IN ('incomplete','complete')),
  admission_baseline INTEGER NOT NULL CHECK(admission_baseline=0),
  installed_route_count INTEGER,
  installed_receipt_count INTEGER,
  CHECK(typeof(singleton)='integer'),
  CHECK(typeof(projection_version)='integer'),
  CHECK(typeof(writer_protocol_version)='integer'),
  CHECK(typeof(admission_baseline)='integer'),
  CHECK((state='incomplete' AND installed_route_count IS NULL
                           AND installed_receipt_count IS NULL)
     OR (state='complete' AND typeof(installed_route_count)='integer'
                         AND installed_route_count>=0
                         AND typeof(installed_receipt_count)='integer'
                         AND installed_receipt_count>=0))
);
INSERT INTO search_status_coverage VALUES(1,1,1,'incomplete',0,NULL,NULL);

CREATE TABLE search_status_household (
  household_id BLOB NOT NULL PRIMARY KEY,
  last_sequence INTEGER NOT NULL,
  current_operation_id BLOB,
  current_sequence INTEGER,
  CHECK(typeof(last_sequence)='integer' AND last_sequence>=0),
  CHECK((current_operation_id IS NULL AND current_sequence IS NULL)
     OR (current_operation_id IS NOT NULL
         AND typeof(current_sequence)='integer' AND current_sequence>=1
         AND current_sequence<=last_sequence))
);

CREATE TABLE search_status_current (
  household_id BLOB NOT NULL PRIMARY KEY,
  operation_id BLOB NOT NULL UNIQUE,
  admission_sequence INTEGER NOT NULL,
  turn_id BLOB NOT NULL,
  context_session_id BLOB,
  revision INTEGER NOT NULL,
  phase TEXT NOT NULL,
  validation_entered INTEGER NOT NULL,
  cleanup_complete INTEGER NOT NULL,
  admitted_at TEXT NOT NULL,
  transitioned_at TEXT NOT NULL,
  reservation_id BLOB UNIQUE,
  route_authorization_id BLOB UNIQUE,
  receipt_id BLOB UNIQUE,
  decision_audit_receipt_id BLOB UNIQUE,
  CHECK(typeof(admission_sequence)='integer' AND admission_sequence>=1),
  CHECK(typeof(revision)='integer' AND revision>=0),
  CHECK(phase IN ('starting','deciding','reserved','first_pass','validating',
                 'answered','rejected','no_web','closing','interrupted','failed')),
  CHECK(typeof(validation_entered)='integer' AND validation_entered IN (0,1)),
  CHECK(typeof(cleanup_complete)='integer' AND cleanup_complete IN (0,1)),
  CHECK(phase<>'validating' OR validation_entered=1),
  CHECK(phase NOT IN ('answered','rejected')
        OR (receipt_id IS NOT NULL AND validation_entered=1)),
  CHECK(receipt_id IS NULL OR route_authorization_id IS NOT NULL),
  CHECK(route_authorization_id IS NULL OR reservation_id IS NOT NULL),
  CHECK(cleanup_complete=0
        OR phase IN ('answered','rejected','no_web','interrupted','failed')),
  CHECK(phase IN ('answered','rejected','no_web','interrupted','failed')
        OR context_session_id IS NOT NULL),
  CHECK(phase NOT IN ('answered','rejected','no_web','interrupted','failed')
        OR context_session_id IS NULL),
  CHECK(decision_audit_receipt_id IS NULL),
  FOREIGN KEY(household_id) REFERENCES search_status_household(household_id)
    ON DELETE RESTRICT,
  UNIQUE(household_id,operation_id,admission_sequence)
);

CREATE TABLE search_status_route_index (
  route_authorization_id BLOB NOT NULL PRIMARY KEY,
  household_id BLOB NOT NULL,
  turn_id BLOB NOT NULL,
  reservation_id BLOB NOT NULL UNIQUE,
  issued_at TEXT NOT NULL,
  receipt_id BLOB UNIQUE,
  ordering_kind TEXT NOT NULL,
  operation_id BLOB UNIQUE,
  admission_sequence INTEGER,
  revision INTEGER NOT NULL,
  phase TEXT,
  validation_entered INTEGER,
  CHECK(typeof(revision)='integer' AND revision>=0),
  CHECK(typeof(ordering_kind)='text'),
  CHECK((ordering_kind='legacy_issue_time'
         AND operation_id IS NULL AND admission_sequence IS NULL
         AND phase IS NULL AND validation_entered IS NULL)
     OR (ordering_kind='admission_sequence'
         AND operation_id IS NOT NULL
         AND typeof(admission_sequence)='integer' AND admission_sequence>=1
         AND phase IS NOT NULL
         AND phase IN ('starting','deciding','reserved','first_pass','validating',
                       'answered','rejected','no_web','closing','interrupted','failed')
         AND typeof(validation_entered)='integer' AND validation_entered IN (0,1))),
  CHECK(phase IS NULL OR phase<>'validating' OR validation_entered=1),
  CHECK(phase IS NULL OR phase NOT IN ('answered','rejected')
        OR (receipt_id IS NOT NULL AND validation_entered=1)),
  UNIQUE(household_id,admission_sequence)
);
CREATE INDEX search_status_legacy_order
  ON search_status_route_index(household_id,issued_at DESC,route_authorization_id DESC)
  WHERE ordering_kind='legacy_issue_time';
CREATE INDEX search_status_new_order
  ON search_status_route_index(household_id,admission_sequence DESC)
  WHERE ordering_kind='admission_sequence';
```

The explicit non-null phase predicate in the new index branch prevents SQLite
CHECK from accepting an otherwise valid branch through SQL NULL. The legacy
branch deliberately requires NULL phase and validation. These are mandatory
representation checks, not permissions to admit loosely typed state.

`decision_audit_receipt_id` is a reserved, enforced-null reference slot, not an
audit sidecar. Gate B/Task 4 must explicitly replace that CHECK under its reviewed
schema/source contract before populating it. No audit-only rows or authenticated
lineage claims are created by this foundation schema.

The current table itself is the bounded latest operation projection. Its
household pointer must always match the exact current triple. There is no
unbounded operation table. The per-route new-operation annotation preserves
only ordering identity, validation fact, phase and revision needed to reopen
that still-retained route after current-row replacement. It is metadata coupled
to a genuine route, not a standalone summary archive: no session/subject,
admission timestamp, reason, charge, decision body, or cleanup history is copied
there. Delete it with its legitimately removed route. Legacy rows never acquire
an operation ID, sequence, phase or validation fact merely by installation.

The index lacks a FK to the current summary deliberately: replacing the bounded
current summary must not delete legitimate retained route metadata. Repository
transactions enforce new-index/current equality while the operation is current.
SQL constraints prevent shape errors; they do not authenticate a copied pointer
or authorize a terminal transition. Missing expected rows are typed integrity
failures even where a FK cannot model a heterogeneous source.

## 3. Exact immutable evidence and errors

Use frozen, slots dataclasses, exact primitive checks and tuples only. Evidence
contains references and verified source times; no costs, mutable SQL rows,
contracts containing content, citations, commitments or private handoff objects.

```python
@dataclass(frozen=True, slots=True)
class LegacySearchRouteKey:
    household_id: UUID
    route_authorization_id: UUID

@dataclass(frozen=True, slots=True)
class SearchStatusEvidence:
    ordering_kind: Literal['legacy_issue_time', 'admission_sequence']
    operation_key: SearchOperationKey | None
    legacy_route_key: LegacySearchRouteKey | None
    admission_sequence: int | None
    revision: int
    phase: SearchOperationPhase | None
    validation_entered: bool | None
    turn_id: UUID
    route_authorization_id: UUID | None
    reservation_id: UUID | None
    provider_call_id: UUID | None
    cost_ledger_id: UUID | None
    search_receipt_id: UUID | None
    decision_audit_receipt_id: UUID | None
    receipt_outcome: Literal[
        'answered_with_citations', 'no_accepted_public_sources'
    ] | None
    admitted_at: datetime | None
    route_issued_at: datetime | None
    reservation_created_at: datetime | None
    provider_call_finished_at: datetime | None
    settled_at: datetime | None
    receipt_occurred_at: datetime | None
    decision_audit_occurred_at: datetime | None
    transitioned_at: datetime | None

class SearchStatusSourceUnavailable(PermissionError):
    # Content-free closed reason code, never a raw parser/SQL exception body.
    pass

class SearchStatusWriteConflict(PermissionError):
    pass
```

Legacy shape: exact legacy key; `operation_key`, `admission_sequence`, `phase`,
`validation_entered`, `admitted_at`, and `transitioned_at` are None. Its actual
route/turn/reservation IDs are mandatory; optional receipt/call/ledger fields
are populated only after proof. A receipt can prove citation outcome even when
legacy phase remains unknown. An optional proven-unsent citation refinement is
computed from verified transport evidence by the consumer; installation never
writes a fictitious historical validation marker.

New shape: exact Task 2 `SearchOperationKey`, matching positive
`admission_sequence`, `legacy_route_key=None`, non-null phase and bool validation
marker. Every key UUID is exact/non-nil. Current evidence includes its real
admission/transition times; replaced route-only evidence has those two fields
None because the bounded summary is gone. Its issue and accounting times still
come from the retained source. Revision is the durable metadata revision, never
the household sequence or Task 2 process publication revision.

No SearchReceipt means both `search_receipt_id` and `receipt_outcome` are None.
Receipt time is exactly its verified `occurred_at`, which the current store
sets to `settlement.settled_at`; it is not receipt commit or answer completion
time. Audit reference/time remain None until Gate B/Task 4. Public
`latest_receipt_id` can only use `search_receipt_id`.

Typed unavailable reasons: `coverage_missing`, `coverage_incomplete`,
`coverage_version`, `coverage_mismatch`, `source_missing`, `source_corrupt`,
`source_binding`, `accounting_unavailable`, `unsupported_source_contract`, and
`pending_recovery`. Do not catch these and return None. Stale expected revision,
wrong key and attempted current-row replacement before owned completion raise
`SearchStatusWriteConflict`, leave the transaction unchanged, and are not
permission to retry with a newer operation's identity.

## 4. Public repository and source-verifier seams

Keep the four repository method names. Root's accepted I1–I3 review requires
the following narrow internal signature correction: explicit start ownership,
and the captured mutation ownership/event in addition to the existing durable
key/revision. These are private producer inputs, never API DTO fields or public
Task 2 observations. Their executable issuance rules are in section 10.

```python
install_legacy_index_in_uow(uow: UnitOfWorkProtocol) -> None
start_in_uow(uow, *, household_id: UUID, operation_id: UUID,
             turn_id: UUID, context_session_id: UUID,
             admitted_at: datetime,
             ownership: SearchStatusStartPermit) -> SearchOperationKey
transition_in_uow(uow, *, key: SearchOperationKey, expected_revision: int,
                  phase: SearchOperationPhase, validation_entered: bool,
                  event: SearchStatusTransitionEvent,
                  ownership: SearchStatusMutationPermit) -> int
select_in_uow(uow, *, household_id: UUID) -> SearchStatusEvidence | None
```

Repository composition supplies the trusted clock and a synchronous source
verifier over the same caller UoW. These methods never commit, open another UoW,
publish the process lifecycle, call providers, or repair observer state.

Required narrow methods:

```python
bind_reservation_in_uow(uow, *, key, expected_revision, ownership,
                        reservation_id, recorded_at) -> int
bind_route_in_uow(uow, *, key, expected_revision, ownership,
                  route_authorization_id, budget_reservation_id, issued_at) -> int
bind_receipt_in_uow(uow, *, key, expected_revision, ownership,
                    route_authorization_id, receipt_id,
                    decision_code, occurred_at) -> int
remove_route_source_in_uow(uow, *, source_fence: SearchStatusSourceFence,
                           ownership: SearchStatusMutationPermit) -> None
mark_cleanup_complete_in_uow(uow, *, key, expected_revision,
                             ownership: SearchStatusMutationPermit) -> int
pending_for_recovery_in_uow(uow, *, after_household_id: UUID | None,
                           limit: int = 256) -> tuple[SearchStatusEvidence, ...]
```

Bind methods require exact `SearchOperationKey`, int expected_revision and
`SearchStatusMutationPermit` inputs, and return the committed-candidate durable
revision. Every first bind uses the caller's captured revision, not a revision
freshly read after awaiting. Exact replay follows section 10's verification-only
path and cannot perform an insert, advance phase, or recreate a removed source;
different binding conflicts. Genuine first bindings advance revision. The
route/receipt functions must cover their current early idempotent-return branch,
so an existing source with a missing expected index cannot silently bypass the
link verification. Recovery enumeration includes `cleanup_complete=0` even if
phase is already terminal; page by household UUID BLOB, validate `1<=limit<=256`.

`mark_cleanup_complete_in_uow` is a producer-owned seam, not callable from a
read adapter. It requires the exact current key/revision, terminal source proof,
and completion of the existing handoff/restart cleanup owner. A terminal phase
or a zero balance alone is insufficient. No opaque cleanup task/lease is stored.
Interrupted-before-decision rows cannot pass its terminal-source proof until
Gate B/Task 4 provides the actual minimized failure audit.

In `receipts.py`, expose a caller-UoW source verifier with these concrete forms:

```python
verify_search_accounting_in_uow(
    uow, *, reservation_id: UUID, household_id: UUID, turn_id: UUID,
    route: SearchRouteAuthorization | None, budget_evidence, now: datetime,
) -> VerifiedSearchAccounting

verify_persisted_search_receipt_in_uow(
    uow, *, route: SearchRouteAuthorization, budget_evidence, now: datetime,
) -> VerifiedSearchReceipt | None
```

`VerifiedSearchAccounting` is frozen and contains exact reservation/call/ledger
IDs, closed reservation/transport/call state, source-defined created/finished/
settled times, and transient verified reserved/charged amounts. The latter are
not persisted in any status table or copied into `SearchStatusEvidence`.
`VerifiedSearchReceipt` is frozen and contains only receipt ID, exact route,
turn/reservation/call/ledger IDs, the two-member outcome and settlement-derived
occurred_at. Keep these definitions next to the verifier in `receipts.py`; no
generic evidence framework or separate accounting cache is needed.

The verifier must enforce all of the following:

1. Parse the real `search.route.authorization.<UUID>` canonical contract through
   `parse_persisted_search_route_authorization`; require the full storage key to
   equal the canonical ID key, not merely a parseable UUID suffix. Require exact
   household, turn, purpose `web_search`, request/attempt/reservation, provider,
   model, and pricing equality. When initially binding, require the pending
   summary's context-session to equal route.session_id as well.
2. Parse `budget.turn.<reservation UUID>` as the real `BudgetTurnBindingV1`
   canonical contract and require household/turn/request/attempt equality with
   both route and reservation. That record is an existing transactional source
   binding, not a new cryptographic per-household audit lineage proof. Do not
   describe this plain binding as a new authenticated audit contract.
3. Reuse/extract `_require_terminal_settlement`'s canonical usage, authenticated
   pricing/usage receipt, charge recomputation, key/HMAC, call, reservation and
   ledger comparisons. Preserve its `call.outcome == 'succeeded'` requirement
   for creating or verifying a SearchReceipt. Do not broaden receipt validity
   merely to cover status accounting.
4. For successful settled routes without SearchReceipt, the same exact terminal
   verifier proves booked money; missing result receipt leaves citation phase
   unknown for legacy. Missing receipt is not missing accounting.
5. For failed/cancelled/ambiguous **settled** routes with no SearchReceipt, use
   the separate read-only accounting branch corresponding to
   `BudgetGuard._settle_locked`: one matching finished call, allowed non-success
   outcome, no usage-receipt triplet, authenticated pricing snapshot, exactly
   one matching ledger, charged/reserved equality for conservative full
   reservation, `usage_json='null'`, null provider receipt/accounting basis,
   conservative flag true, exact price/FX/reservation policy fields and matching
   settled time. Verify estimate-overrun and the immutable recorded fields from
   that settlement transaction. Do not re-evaluate historical hard-cap flags
   against today's monthly totals or limits. If any proof is absent, reject;
   never synthesize a provider usage receipt or assign zero.
6. Outstanding reservations require authenticated pricing, exact amount bounds,
   canonical usage ceiling and a consistent real transport/call state. There
   may be zero calls only for an intact not-claimed reservation, not when a
   source says transport began. Open/finished-but-unsettled work remains
   outstanding under the real budget rules until owned reconciliation. Released
   state must satisfy the existing authoritative proven-unsent release proof:
   finished/reconciled, no charge/settled time/ledger, and no contradictory sent
   call. Denied reservations are real rows with their exact denial outcome,
   zero reserved amount and no transport/ledger; unknown-price denial need not
   invent the pricing snapshot its writer intentionally omitted.
7. Parse every candidate `search.receipt.<turn UUID>` canonically, exact key to
   receipt turn. For controlled mode require exactly the verified route,
   reservation and ledger tuples, deterministic existing receipt ID
   `uuid5(route_id, 'tuntun.search-receipt.v1')`, request commitment, provider/
   review, charge, pass/count shape, recognized outcome and occurred_at equality.
   `load_for_turn` alone is insufficient because it only parses. Do not require
   expired consent to be current when reading authentic historical evidence.
8. Unexpected extra calls/ledger rows, partial HMAC columns, missing bound
   sources, cross-household binding, noncanonical JSON/keys, or unsupported
   retained source forms are typed failures. Do not filter them out before
   coverage. The current production-shaped recipe is controlled one-pass;
   an experimental/multi-pass source is not silently reclassified as controlled
   or made available by enabling the currently absent feature.

Exact no-reservation/new-operation zero cost is affirmative only because start
precedes all instrumented preparation and every reservation writer is mandatory
and atomic. A missing non-null reservation pointer target is always corruption.
After a restart, absence plus an unfinished operation is pending work; a new
terminal no-call assertion additionally needs the approved actual audit source.

## 5. Bounded installation and exhaustive coverage proof

Installation runs with admissions quiesced, process lease held, all producer
hooks installed, and the existing single writer transaction (`BEGIN IMMEDIATE`).
It never runs in GET. Page size is 256; use keyset pages, not OFFSET and not a
single unbounded `fetchall`:

```sql
SELECT key,value_json FROM runtime_settings
WHERE key GLOB 'search.route.authorization.*' AND key>?
ORDER BY key COLLATE BINARY LIMIT 256;

SELECT key,value_json FROM runtime_settings
WHERE key GLOB 'search.receipt.*' AND key>?
ORDER BY key COLLATE BINARY LIMIT 256;
```

Start cursor `''`; advance only to the last fully processed key. These prefix
scans intentionally include malformed suffixes so corruption cannot disappear
through a UUID-shaped WHERE filter. Check the bounded serialized value size in
the canonical parser (route 65,536 bytes; receipt 32,768 bytes).

- [ ] Require exactly the schema-version-1 marker. Missing marker after schema
  creation is damage, not permission to recreate it. Existing complete marker
  triggers owned validation of existing coverage; it does not relabel new
  operations as legacy or zero a watermark.
- [ ] For fresh incomplete installation require no committed operation/watermark
  sequence and no partial index rows. Because all pages belong to this one
  caller transaction, interruption must roll back every inserted row. Unexpected
  partial committed rows are corruption requiring explicit owned recovery.
- [ ] Exhaust routes. Verify each real route and accounting proof in that same
  transaction; insert one legacy row with original canonical UTC issued_at,
  UUID bytes and revision 0. Do not derive time from runtime_settings.updated_at,
  migration date, receipt occurred_at or settlement order.
- [ ] Exhaust receipts independently. Verify every exact receipt key and all
  source relationships; attach its receipt ID to the exact indexed route. Any
  orphan, duplicate conflicting relationship or unsupported contract aborts the
  whole installation. An unassignable household orphan blocks the global marker;
  do not assign it to the installed owner or a guessed household.
- [ ] Reconcile both directions using bounded verification/counts: every source
  route has exactly one index row; every index row reopens its source; every
  receipt joins exactly its verified route; each discovered receipt agrees with
  the route index's optional pointer. Counts alone are insufficient. Verify the
  index contains no unexpected source, new key or phase annotation.
- [ ] Set marker complete and installation counts only after every page and
  reverse check. Caller commits once, then readiness can proceed. The counts
  describe this installation and are not mutable lifetime counters. No per-page
  commit or durable resumable cursor is proposed.

Memory is page-bounded although installation's single write transaction may
span many pages. If operational scale later requires staged installation, that
is a separate design change requiring generation fencing and an atomic cutover;
do not quietly weaken this proof with per-page commits.

Startup verification after installation may validate retained sources and
source-coupled mappings under the owned barrier. A damaged expected source
cannot be repaired by silently deleting its index or by resetting coverage.
Repair must establish the legitimate lifecycle source/removal and preserve
existing new sequences. No observer infers missing historical events.

## 6. Allocation, CAS, source bindings, selection

`start_in_uow` requires complete coverage version/writer protocol and exact
non-nil IDs/aware UTC time. Check the household watermark and pointer; if a
pointer exists, reopen exactly that current operation and verify its terminal
sources and `cleanup_complete=1`. Otherwise reject replacement. A receipt
commit can set answered/rejected while cleanup is still pending and therefore
does not unlock replacement.

Within one UoW, insert a new household watermark at 0 if genuinely absent;
read `last_sequence`; reject int64 exhaustion; allocate `last_sequence+1`;
delete only the proven replaceable current row; insert the new current row at
revision 0, phase starting, validation false, cleanup false and no sources;
update watermark plus exact new current pointer. Predicate the update on the
previous watermark/pointer and require rowcount 1. Section 10's one-shot
actual-admission permit is required before this fresh allocation branch. A
committed start replay takes only the exact-key verification branch and can
never fall through to fresh allocation when its row was replaced/removed.
Check operation UUID conflicts across both current rows and retained new-route
index entries before the first insert. A conflicting UUID is not a new admission.
Never reuse/reset sequence because a summary or source was removed.

The exact transition predicate is:

```sql
UPDATE search_status_current
SET phase=?, validation_entered=?, revision=revision+1,
    transitioned_at=?, context_session_id=?
WHERE household_id=? AND operation_id=? AND admission_sequence=? AND revision=?;
```

Before it executes, reopen exact row and source proof, verify household pointer,
validate allowed producer transition, monotonic validation bit, clock and
terminal prerequisites; require rowcount 1 afterward. If a route is bound,
advance its new index metadata to the identical revision/phase/validation bit
in the same transaction using the same old key/revision predicate. Any mismatch
aborts the whole UoW. Even an accepted equal-phase/value transition increments
revision. `validation_entered` is never cleared. Late A callbacks cannot update
B by substituting household-only predicates or selecting the latest row.
Sample trusted time once per mutation and require it not precede admitted_at or
the previous transitioned_at; source-derived times must not be in the future.
Do not require still-current consent, route expiry or current provider review
when verifying a legitimate historical record.

Section 10's closed event/precondition table defines every permitted mutation;
all absent entries reject. Answered/rejected are entered only by the verified
receipt bind. Audit-dependent entries cannot be accepted until Gate B/Task 4
supplies their exact approved source. Cleanup_complete freezes ordinary mutation
except read-only exact replay. The repository does not interpret a private
handoff disposition string as standalone evidence for any of those events.
After answered/rejected is durable, process-only closing may represent later
cleanup; keep the durable receipt-derived terminal phase and null session.
Never transition that terminal row back to active closing simply to mirror the
process overlay. Marking cleanup complete advances/synchronizes durable revision
but does not replace the receipt-derived outcome.

Atomic writer seams:

| Writer | Required transaction content |
| --- | --- |
| BudgetGuard.reserve | Carry the actual owner's captured key/revision/reservation-bind permit across awaits. Claim it before the first source insert in reserve_locked; source and binding share that callback/UoW, including denied outcomes. Compare source.created_at to recorded_at. Stale ownership/revision rolls back the whole source transaction. Non-search categories stay unchanged. |
| SqlSearchRouteAuthorizations.persist_issued_in_uow | Carry captured key/revision/route-bind permit; first source insert and index bind share one claimed callback/UoW. Verify household/turn/context-session/reservation and issued_at. Early identical-source branches are verification-only and cannot fill a missing index. |
| ControlledSearchReceiptStore.record | Carry captured key/revision/receipt-bind permit from validating. First verified immutable receipt insert, bind and terminal phase change share one claimed callback/UoW. Retained non-current new routes cannot receive a first receipt; only their already-committed identical source can be verified read-only. Legacy pointers are installed from already-persisted receipts under the installation barrier. |
| Owned phase/validation producer | Carry captured key/revision/event permit; claim and CAS before validation executes. Publish process overlay only after known commit. Rollback has no durable status effect. |
| Central route removal helper | Carry the actual lifecycle owner's exact source/key/revision fence, invalidate unclaimed producer permits, then serialize behind any already-claimed transaction. Source/index/current removal is one transaction under section 10's rules. Apply the distinct ordinary cleanup/profile deletion classification; never delete an audit-chain row. |

If unsent route removal concerns a current operation, remove the route/receipt
references only on that exact summary while retaining reservation/validation/
operation ownership needed for cleanup. This is a recorded legitimate removal,
not missing-row inference. It does not make the current operation terminal or
erase its pending audit obligation. Legacy removed route has no invented
replacement summary. Selection then uses surviving legitimate sources.

Selection inside one caller UoW:

1. Require exact complete coverage. Validate household watermark/current pointer
   agreement even when the eventual winner is a route source.
2. Consider current new operation and retained new route-index candidates for
   that household. Choose greatest admission_sequence. If the same key appears
   as current plus index, require identical annotation/source pointers and
   collapse it to one operation. The current sequence cannot exceed watermark,
   nor can retained sequence exceed it. Unexpected missing pointer target fails.
3. Only when no eligible new operation/source exists, select legacy greatest
   `(issued_at UTC, route_authorization_id bytes)`. SQLite ordering is valid
   only after canonical-time validation; the pure Task 2 `legacy_display_key`
   supplies the semantic comparison. New rows always outrank legacy regardless
   of wall clocks; legacy rows remain eligible after approved newer removal.
4. Reopen the selected exact source and all its accounting/receipt relationships.
   Also check the selected turn's exact receipt key against its pointer so a
   missing expected receipt or unexpected unbound receipt is damage. Do not
   splice any older receipt into a newer no-receipt operation. Source verification
   reads do not refresh index metadata.
5. Return frozen evidence. Return None **only** when complete coverage plus
   maintained source-coupling invariants prove no current operation and no
   eligible new/legacy route for the household. A surviving empty watermark is
   compatible with legitimate source removals and never resets its counter.

Post-barrier correctness requires all actual producer/removal transactions to
maintain those invariants. GET is not a periodic full-history scanner. Startup
owns exhaustive verification; selected-source integrity failures fail the read.
An admission currently committing start is covered by the Task 2 keyless starting
overlay and the owner's coherence fence, not misrepresented as durable empty.

## 7. Restart ordering and held source-policy work

Current `StartupTurnRecovery` performs global safety, data lifecycle recovery,
budget `drain_restart_open_attempts`, old-session cancellation and proposal
preservation while holding the process lease. `BudgetReconciliationSupervisor`
then runs `drain_before_ready` before marking its own readiness.

Add the search-status owned startup step after existing restart budget cleanup
and old-session cancellation have completed, before
`StartupTurnRecovery.recover_before_ready` sets `_ready=True`. Compose the
repository/source verifier and recovery callable in `bootstrap/container.py`
using the exact existing UoW factory, budget evidence and clock. Keep the process
lease checked on either side of awaits. Do not create an independent timer,
provider worker or status retention TTL.

The startup step installs/verifies coverage, pages pending current operations,
reopens exact sources and preserves validation/receipts/booked costs. It does not
send providers, replay search, restore active conversation authority, or recreate
a citation registry. Where budget cleanup still has owned work, keep readiness
withdrawn and use that existing mechanism; do not release ownership after an
arbitrary timeout and call the row terminal.

A completed genuine SearchReceipt retains its outcome after restart even if
the operation was interrupted during later presentation/cleanup. An operation
interrupted before its decision requires the real minimized failed/interrupted
audit event, exact replay check, authenticated operation/household proof and
terminal pointer commit under Gate B/Task 4. Until that source contract is
approved, detect and retain pending work and fail readiness; this is a temporary
implementation hold, not Task 3 completion or a product-mode compromise.

Held decisions and acceptance obligations:

- **Gate B/Task 4:** authenticated per-event lineage, retained metadata,
  version/disclosure/deletion policy, actual decision and actual pre-decision
  interruption producers. Never use current-owner binding, universal legacy
  adoption or an alternate sidecar/TTL to bypass it. Audit-only schema/index
  entries are added only under this approved contract.
- **Settled-source lifecycle implementation:** the separate
  `search-status-settled-route-lifecycle-adjudication.md` and its supplement now
  identify ordinary close/consent/privacy preservation as the existing
  proven-unsent boundary repair, and exact target-linked ordinary SearchReceipt/
  consume-marker/route/index removal on profile deletion as existing dependent
  record destruction. Root has adopted that existing-policy classification. This
  blueprint does not repeat their audit or select a new retention duration.
  Implement the distinct transactions and prove fallback selection; do not use
  one permissive shared settled-deletion branch for both lifecycles.
- **Whole producer chain:** start before authority preparation, exact key through
  reserve/route, validation before its loop, real receipt/audit/cleanup, and
  post-commit Task 2 callbacks. Missing wiring cannot be hidden behind optional
  constructor defaults in the production container.
- **Owner consumer:** real source reader, accounting projection from the same
  verification, current boundary independent of historic result, immutable
  generation/time bracket, rollback-only UoW and exact API DTO. No observer
  repairs, money reducers, fabricated lineage or audit ID as SearchReceipt.

The lifecycle supplement names necessary paths beyond the original preflight:
`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` owns actual
profile deletion plus backup content indexing, and
`apps/core/src/tuntun_core/services/data_lifecycle/backup.py` owns post-deletion
backup verification. These are required to prove that exact target-linked
search artifacts do not survive or reappear through a managed backup; the
current active-subject inventory alone cannot establish that. Include
them in the later integration ownership lane, not in this foundation's current
write authority. Tests additionally require
`tests/integration/data_lifecycle/test_export_delete.py` for real profile/backup
workflow, plus the existing receipt/revocation/privacy modules for their actual
callers. Profile deletion must preserve the audit chain and established cost/
accounting retention, remove only exact target-linked search dependents, verify
all routes in a multi-pass receipt before deleting it, and reject mixed/missing
ownership rather than broad prefix deletion. Do not remove or reset a household
sequence watermark merely because one subject's projection is deleted.

If legacy installed data contains multi-pass/experimental source contracts,
the implementer must report that concrete case to root and preserve coverage
failure rather than guessing its scalar evidence projection. No such installed
data is asserted by this source-only preparation; enabling experimental behavior
is not authorized by this contingency.

## 8. Actual synthetic fixture and test matrix

Use scratch SQLCipher only in the separately released implementation/testing
lane. Existing `tests/fixtures/provider_routes.py:24–62` creates a private tmp
database, real migration-to-head and `AsyncUnitOfWorkFactory`.
`tests/fixtures/budget.py` provides real price/review/evidence dependencies.
`tests/integration/search/test_search_receipts.py:85–218` demonstrates the real
source construction: BudgetGuard.reserve → persist route → consume/claim →
mark_sent → mark_network_invocation_starting → attest_provider_usage →
ProviderCallRepository.finish → BudgetGuard.settle → actual receipt store.
Use the same fake clock and synthetic keys; no live provider is involved.

Create a local helper in the new persistence test module taking explicit
household, turn, route UUID, issued_at, terminal call outcome, settle flag and
optional receipt outcome. It must exercise those actual writers. Split first
pass finishing from settlement so two issued routes can settle in reverse order.
Do not seed happy-path DTO/index rows directly. Direct scratch SQL mutation is
reserved for named corruption/failure cases and must start from a real chain.

For genuine pre-upgrade fixtures, create the scratch database at the verified
predecessor head, build legacy sources through the old-capable actual producers,
then migrate to the new head before installation. Any test-only legacy setup
option must be confined to pre-installation scratch setup; production complete
coverage must forbid an uninstrumented post-barrier writer. Do not assign a
synthetic admission sequence to preexisting data to make tests convenient.

| Case | Real fixture/action | Required assertion |
| --- | --- | --- |
| Exhaustive empty | Empty predecessor DB → migration → owned install | Before install unavailable; after complete commit select None; no history claim. |
| Equal issue times | Two real routes in one household with fixed different UUID bytes, same issue instant | Larger bytes wins; both have admission_sequence None, phase/validation None. |
| Reversed settlement | Earlier route settles later, then receipt is inserted later | Latest issue/byte key still wins; settlement/receipt time never orders display. |
| Latest no receipt | Older answered route and later succeeded/settled route without receipt | Later exact costs/source IDs, null receipt, legacy unavailable citation. |
| Known successful receipt | Real answered and real no-accepted-source store paths | Exact selected receipt/outcome; source money equals verified ledger, no copied status amounts. |
| Conservative no receipt | Failed/cancelled/ambiguous calls settled by real guard | Exact reserved charge booked, null receipt, no invented successful usage receipt. |
| Retained unsent | Actual reserved/not_claimed route | Real outstanding amount; no missing-call shortcut; legacy validation remains null. |
| Deleted unsent | Real central proven-unsent cleanup | Route/index removal atomic; next retained source selected or verified empty; no invented outcome. |
| Orphan receipt | Real settled receipt, then delete only source route in corruption transaction | Install aborts, marker remains incomplete and all tentative rows roll back. |
| Malformed/key mismatch | Corrupt canonical route or move valid payload under wrong suffix | Typed failure, candidate never silently dropped. Repeat for receipt key/turn and budget binding. |
| Missing accounting | Delete/tamper expected call, ledger, HMAC, price or settled amount after real production | Unavailable, never zero or an older fallback receipt. |
| Missing/incomplete marker | Remove marker after migration or leave it incomplete | Both unavailable; neither GET nor start recreates it. |
| Page boundary | More than 256 genuine source routes/receipts, including tie across pages | Exhaustive indexes/counts; peak fetched page <=256; original order preserved. |
| Interrupted install | Inject failure after page 1 and just before marker update/commit | Entire transaction rolls back; next owned attempt repeats exhaustive scan; no half-complete marker. |
| Two households | Two real independent chains with overlapping issue times | Isolated latest source, sequence counters, bindings; cross-household route/receipt key rejected. |
| Atomic start | Install, start, force transaction rollback | No new row/pointer/sequence; committed starts monotonically advance independent of clocks. |
| Cleanup gate | Terminal receipt but cleanup_complete false, then actual owner completes | Next start rejected first, accepted only after owned completion; no arbitrary TTL. |
| Exact CAS | Same key/revision twice; equal-phase accepted once; wrong household/sequence | Exactly one revision advance, immutable failed attempts, validation never true→false. |
| Stale A writer | A completes cleanup, B starts, A reserve/route/phase callback arrives | B pointer/revision unchanged; stale source insert rolled back; older retained receipt cannot replace B. |
| Source atomicity | Fail each reservation/route/receipt bind before producer commit | Source and status changes roll back together; exact replay checks existing index, no duplicate receipt. |
| Receipt after earlier source | Late receipt is genuinely produced before legacy installation, or an already-committed retained receipt is replay-verified | Legacy issue order unchanged; post-replacement first receipt denied; no newer operation is polluted. |
| Restart validation | Durable true marker, settled actual cost, interrupted operation | Marker and booked amount survive; zero search/citation-registry calls; recovery uses existing budget owner. |
| Restart pre-decision | Real durable start, crash before mode audit | Temporary foundation test detects pending and withdraws readiness; full required test later proves actual Gate B failure audit/terminal commit and replay. |
| Receipt then cancellation | Real receipt committed before later cleanup/restart | Validated/rejected fact and exact receipt survive approved lifecycle; no registry resurrection. |
| Source-coupled replacement | Replace current summary while older genuine route remains, then approved newer-source removal | Original new sequence/validation retained in route metadata; latest eligible fallback selected; legacy remains eligible too. |
| Terminal minimization | Complete operation via real permitted source producer | No direct subject field ever; context_session null at terminal; only required opaque references remain. |
| No hidden side effects | Read inside rollback-only actual UoW, trace writer/provider/audit calls | No install/repair/commit/provider/audit append from select/GET. |
| Settled source lifecycle | Real ordinary close/consent/privacy and distinct profile deletion, force rollback | Ordinary cleanup retains settled verifiable pairs; profile deletion removes exact route/receipt/consume/status artifacts and managed-backup copies; audit/accounting retention remains intact. |

Required RED/PASS command, only after root releases runtime:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_status_persistence.py -q -m "not live_cloud and not reachy_hardware"
```

- [ ] Write the named production-shaped fixtures and assertions first; require
  RED on missing repository/migration behavior, not a misleading fixture failure.
- [ ] Implement schema, verifier, install/select, sequence/CAS and atomic binds.
  Preserve existing UoW cancellation/commit/rollback ownership.
- [ ] Run the targeted suite and inspect terminal PASS. Run the relevant existing
  migration/receipt/route/budget/startup regression modules after root grants
  their lane; do not alter unrelated accepted migration expectations silently.
- [ ] Add the source-lifecycle tests under root's adopted classification and Gate
  B recovery tests once that audit source contract is approved; prove full
  required behavior, not expected permanent unavailability or skip markers
  counted as acceptance.
- [ ] Complete workflow and owner consumer integration in the governing plan,
  with cancellation at reservation/route/send/validation/receipt/cleanup await
  boundaries and both engine paths. Status observer-only tests are insufficient.

## 9. Root handoff and unresolved choices

Foundation choices in this blueprint are implementation recommendations within
the already-selected design: BLOB UUID keys, page size 256, initial revision 0,
single-transaction installation, explicit cleanup-completion marker, and minimal
source-coupled new-route annotations to preserve ordering/validation after current
summary replacement. They introduce neither content retention nor a new TTL.

The unavoidable unresolved major authority choice remains Gate B's authenticated
audit-source policy and Task 4's actual failure/decision events. The later
lifecycle supplement resolves profile deletion by existing dependent-record
policy; it is adopted integration scope rather than an invented retention
choice. Root also needs to accept the concrete schema
recommendation before migration authorship, particularly the enforced-null
audit slot and small per-route sequence/phase/validation annotation necessary
for honest fallback after one-current-summary replacement. No privately chosen
audit policy or deletion semantics is embedded here.

Task 3 is complete only when its full persistence, source maintenance, restart
terminalization and integration evidence passes. A foundation PASS is a bounded
intermediate milestone and cannot close those remaining obligations.

## 10. I1–I3 correction: executable writer ownership and state relation

This section and the corrected signatures/writer rows above supersede the
original key-only binds, underspecified phase relation, and replaceable-row
start replay. Root accepted the three Important findings in the complete
`search-status-task3-blueprint-review.md`, reviewed against original blueprint
SHA-256 `711e2bae583a2dbbc32881647144d3a84d02bc469bc2d1034970dbf1b25c0479`.
This correction changes no SQL schema, retention policy, Gate B boundary or
Task 2 public value. No code, migration or runtime was executed.

### 10.1 Actual owner and bounded private fence

The authority is the actual `_OperationHandoff` record and its existing
admission/`OperationLease`, not an operation UUID, status observation, route
existence, or freshly read revision. The inspected code establishes the seams:
`operation_handoff.py:114–133` admits/enters once; `check:135–139` rejects
closing/inactive work; `answer:149–167` resumes the same exact admission/plan;
`_request:224–248` synchronously fences close; `_clean:306–342` owns cleanup and
`finish:169–178` releases the existing body. `OperationLease.require_active`
and tracker affinity are event-loop-owned (`privacy/operation_lifetime.py:55–110,
531–536`); never call them from the SQL worker.

Narrow extra path/signature needs for root's implementation scope:

- Add `apps/core/src/tuntun_core/services/search/status_writes.py` solely for
  private frozen start/mutation/source fence values and their bounded claim
  state. This separates them from Task 2's public observation primitive and
  prevents repository/budget imports of the workflow-private `_Record`.
- Modify `apps/core/src/tuntun_core/services/search/operation_handoff.py` for
  issuance, revocation, actual-owner handoff and known-result acknowledgement at
  the concrete seams below. This is required ownership integration, not an
  optional observation hook. Keep the existing lease/cleanup task and body
  suspension/resumption; add no lease, cleanup task, scheduler or whole-task join.
- Thread mandatory private ownership and expected_revision keywords through
  the existing instrumented `BudgetGuard.reserve`, route persist and receipt
  record forms, and through `workflow.py`, `mode_policy.py`, `consent_budget.py`
  and `two_pass.py` call sites already designated by the governing design.
  Non-search reserve calls retain their existing contract. There is no optional
  production bypass for instrumented search when coverage is complete.
- Repository mutations receive the section 4 corrected inputs. Their issuer is
  injected at composition; worker validation uses only the private bounded claim
  state, never the loop-affine lease or a public status reader.

`SearchStatusStartPermit` and `SearchStatusMutationPermit` are private
`frozen=True, slots=True, init=False, eq=False` identity capabilities. Their
constructor key/issuer are inaccessible to producer callers; handoff issuance
is the sole body-authority entry. A permit captures issuer/process epoch,
record nonce, exact admitted household/turn/context-session and one newly
generated operation UUID; a mutation also captures exact SearchOperationKey,
event, expected_revision and any exact source IDs needed for that event. Values
contain no `_Record`, lease, task, body or caller callback. Each issuer retains
one current record slot and at most one issued/claimed mutation plus its
unacknowledged result; it is not an operation-history registry.
That admitted tuple describes body/live-cleanup permits. The already-specified
actual lifecycle variant instead captures its exact SearchStatusSourceFence:
legacy removal has a legacy key/index revision and no operation/admission tuple.
The startup variant captures a fresh recovery-owner nonce and the existing
pending operation key/revision under the held process lease; it does not capture
or reconstruct an old-process `_Record`, `_Cleanup`, body task or OperationLease.
All variants retain the same issuer/claim/commit fencing rules.

The slot uses an ordinary synchronous lock shared by event-loop issuance/
revocation and worker claim. It does not hold that lock while awaiting or doing
SQL. Exact permit identity, issuer, epoch and record nonce must match the slot;
copying fields or having the same UUID is insufficient. The claim state machine
is closed:

| State and owner action | Allowed next state/effect |
| --- | --- |
| Actual body enters `begin`; same exact current record, active admission/lease, not closing | Generate operation UUID exactly once; issue its sole start permit. No caller-supplied recycled UUID and no second start permit for that record. |
| Body requests a mutation | On event loop, require `handoff.current is record`, actual current body owner, `handoff.check(record)`, exact committed key and acknowledged durable revision; issue a permit capturing those values before the producer await. No second mutation while one is issued/claimed/unacknowledged. |
| Handoff suspends/publishes plan or resumes answer body | Before suspension require all issued transactions acknowledged, revoke unused body permits and clear body-task identity. At the existing successful same-plan/same-admission `answer` resume, capture the actual resumed task identity and continue only from the already-acknowledged key/revision. Resume does not issue a second start. |
| `run_sync` mutation callback begins with issued permit | Under slot lock require exact identity and unrevoked generation/event/key/revision; mark claimed **before the first source INSERT/UPDATE/DELETE**. Release lock, then run source verification/mutation and repository CAS inside the same UoW. A previously queued callback claims only when it actually runs, not when queued. |
| `_request` closes exact record | Under slot lock close body issuance and revoke any issued-but-unclaimed permit synchronously with record.closing. A claimed transaction keeps its original admission point; record pending close and await only that owned transaction's terminal result before any competing durable status mutation. Native privacy/close fencing remains immediate. |
| Claimed mutation completes its SQL callback | Store only its candidate key/revision/result in the bounded slot; remain claimed until the **original UoW's** commit/rollback and exit are known. Callback return alone is not commit. |
| Original transaction commits and acknowledgement is delivered | Mark committed; install the exact returned durable key/revision as the owner's cursor once. If body is closing, hand that result to the already-owned closer instead of issuing a new body permit or retrying an old Task 2 publication. |
| Original transaction is proven rolled back | No durable cursor change. A retry can reuse the same captured input/expected revision only if that same actual owner is still active and not closing and no mutation intervened. Revoke otherwise. Never mint a fresh fence to rescue a failed old callback. |
| Commit/exit outcome unknown, including cancellation during commit | Keep slot unresolved; no retry, new mutation, start, replacement or cleanup-complete claim. Finish observing the original UoW's terminal operation using existing ownership. After actual connection exit an owned read-only exact key/source verification can confirm an identical committed result; absence cannot itself prove rollback. Retry requires affirmative original-transaction rollback completion; conflicting/missing expected committed source remains an integrity failure for owned recovery. |
| Close owner receives known transaction result | Issue the **next** close event from its own `_Cleanup` identity and exact transferred cursor. This is a new owned event, not refreshing the losing body callback. Body permits stay revoked. |
| Actual successful `finish_body` has completed | Revoke body/close mutation permits. Retain one designated, one-shot cleanup-complete permit derived from the actual successful finish proof and the last acknowledged cursor. `_OperationHandoff.begin` must reject replacement until its commit/exit acknowledgement or an exact owned projection-removal acknowledgement. |
| `finish` reports CLEANUP_FAILED or cleanup proof is absent | Do not issue cleanup-complete. Preserve pending recovery/readiness failure; a private disposition string alone cannot assert terminal proof. |
| Record replaced, authority-target deletion, or process restart | Revoke/drop the old slot and all its tokens. A later callback cannot re-register itself. Recovery owns new exact pending-row fences under the existing process lease; it cannot issue fresh admission starts. |

The private bridge only fences mutations already authorized by those owners.
It cannot admit work, select a decision, assert successful cleanup or keep an
operation alive. Cleanup issuance checks the actual `_Cleanup`/finish proof,
not `require_active` after privacy has closed authority. Startup issuance
requires the existing held process lease, quiesced admission and exact pending
row/source verification. A profile/route lifecycle writer uses its actual
verified target transaction; it cannot borrow a body permit.
The private slot records `asyncio.current_task()` identity when the actual
handoff begins or resumes its body and requires that same identity for body
issuance. Its task reference is cleared on suspension/finish; no task enters a
permit/evidence/observation and no task is joined. `handoff.check(record)` alone
does not establish task ownership, so this exact issuing-task comparison is
required in addition to its active-lease/closing checks. Cleanup identity is the
already-owned `_Cleanup.owner` or its existing fallback driver, never an
arbitrary task holding a copied record reference.

The existing async UoW may finish a commit and then raise cancellation
(`async_unit_of_work.py:390–408`). Therefore exception type never decides
rollback. The original transaction's source/key/revision evidence and terminal
exit must establish its outcome before ownership transfers. A known commit
advances the private cursor even if process publication is stale/rejected; it
never changes the old callback's captured expected_revision.

### 10.2 Fresh start, retry and verification-only replay

The corrected `start_in_uow(..., ownership=...)` checks the permit against the
slot before entering the fresh allocation branch in section 6. Its exact
household/operation/turn/session/admitted_at inputs must match the immutable
first invocation recorded by that start permit. It is valid only from actual
`begin`, before authority preparation or any reserve/route work. The UUID is
generated inside that one issuance and is never accepted from a later retry as
a substitute for a new actual admission.

| Start permit history | Repository action |
| --- | --- |
| Issued, never claimed, actual same owner active | Claim once; verify coverage, predecessor cleanup/pointer and absence of that operation UUID in **both** current and retained new index; allocate in one transaction. |
| Claimed, result/exit unresolved | Reject concurrent invocation; resolve original transaction. Do not ask SELECT latest for a new starting point. |
| Proven rollback, original owner still active and unchanged | Retry same start permit/input. No committed operation or sequence was created; recheck original actual ownership and replacement gates. B cannot begin while this slot is unresolved. |
| Known committed start, exact current operation still present | Verification-only lookup using the permit's recorded committed key/sequence and original admitted tuple. It may return that same key after later same-operation phases; it must not modify phase/revision/sources, use terminal-minimized session as replay evidence, or enter allocation. Original session equality is checked against the permit's original tuple, not reconstructed from a null terminal field. |
| Known committed start whose current row was replaced or legitimately removed | Conflict, even if the new current row is terminal and replaceable or no row remains. A retained A index is historical evidence, not permission to restart A. No sequence increment or insert. |
| Old permit after A→B, after target deletion, after finish acknowledgement/slot retirement, or from an old process | Identity/slot rejection before any source mutation. Never issue a new permit from its cached arguments or a refreshed household pointer. |

This closes resurrection even when A had no retained route or audit source.
There is no retained UUID tombstone or archive: the actual admission capability
is one-shot and invalid after its bounded owner is retired. Operation UUID
conflict checks across current/index additionally reject reuse while genuine
sources remain. After restart the old process capability cannot be valid; the
startup owner reconciles persisted A instead of re-admitting it.

### 10.3 Closed event/precondition relation (I1/I2)

Define `SearchStatusTransitionEvent` exactly as
`Literal['decision_entered','first_pass_entered','validation_entered',
'active_phase_refresh','close_requested','no_web_decided',
'failure_finalized','interruption_finalized']`.
Separate bind/removal/completion methods imply their named events; the private
permit must carry that exact event. `transition_in_uow` checks both event and
requested phase/validation against this table. No caller can reach a bind-only
terminal by passing its phase to generic transition.

For every first mutation: exact actual-owner permit claim, complete coverage,
captured variant-specific identity/revision, canonical source proof, one source
transaction and exact affected-row counts. New **current-operation** events
add exact household+operation+sequence, current pointer/current/index agreement,
and cleanup_complete=0 except explicitly permitted lifecycle removal; a surviving
current revision advances exactly once and is mirrored to its bound new index.
Legacy **index-only removal** instead requires the exact household/route legacy
key, captured index revision, ordering_kind=legacy_issue_time and NULL operation,
sequence, phase and validation fields; it requires no current summary, cleanup
flag, phase transition or admission permit and may not modify one. A retained
new-index-only profile removal compares its exact operation/index key/revision
without manufacturing a removed current summary. These exceptions authorize only
the explicitly listed lifecycle removal events, never new binds or starts.
Inputs never take ownership from SQL's freshly observed revision. All unlisted
phase/event/source combinations reject before committing any source. `v` below
is the stored bool; absent validation argument on binds preserves v except
successful receipt binding.
For deletion, advance only a surviving current summary's revision; a deleted
index/projection has no successor revision. Never create a tombstone to retain
one. The original captured source revision is still mandatory in its DELETE.

| Event/method and actual issuer | Prior → resulting phase | Additional executable preconditions/effect |
| --- | --- | --- |
| Fresh start / actual admitted body | absent → starting | Section 10.2; no sources; v=false, cleanup=false, revision=0. This is the only entrance to starting. |
| decision_entered / workflow before authority prepare | starting → deciding | No reservation/route/receipt; v=false. |
| bind_reservation / same deciding body via BudgetGuard | deciding → reserved for allowed reservation; deciding → deciding for denied reservation | Reservation pointer previously null; v=false; actual just-inserted canonical budget binding matches the captured key/turn and source.created_at. Denied row is real zero-reserved/no-transport evidence; do not label it reserved. |
| bind_route / same body via mode policy | reserved → reserved | Bound allowed reservation exactly matches; no previous route/receipt; v=false; canonical just-inserted route matches captured key/turn/session. Create exact new-index annotation at resulting revision. |
| first_pass_entered / resumed answer body before dispatch | reserved → first_pass | Exact bound valid route and allowed reservation; no receipt; v=false; actual same-admission plan/adapter authorization passed. This is entry to the first-pass attempt, not assertion of successful response. |
| validation_entered / first-pass result owner | first_pass → validating | v becomes true; exact same route's successful first response accepted, verified successful terminal accounting source exists, receipt absent. Persist before entering validation loop. No state alone creates provider/receipt work. |
| active_phase_refresh / currently executing body | starting→starting; deciding→deciding; reserved→reserved; first_pass→first_pass; validating→validating | Exact same v and source pointers; enforce that phase's source predicates above (reserved requires allowed reservation, first_pass/validating require route, validating requires v=true). No refresh into a different phase; revision still advances. No terminal refresh via this event. |
| bind_receipt / validating body through real receipt store | validating → answered or rejected | v=true; exact bound route/index/key, no prior receipt pointer, real succeeded-call settlement and just-inserted same-operation SearchReceipt; answered_with_citations→answered, no_accepted_public_sources→rejected. Set context_session null; cleanup remains false. Claimed-before-close transaction follows section 10.4. |
| close_requested / exact _Cleanup owner | starting/deciding/reserved/first_pass/validating → closing | No receipt; preserve v and any exact sources. Revoke body issuance first. No first bind from closing. Equal closing→closing is allowed only for that cleanup owner's additional close scope, preserving all facts and advancing revision. |
| close_requested / exact _Cleanup owner after committed receipt | answered→answered; rejected→rejected | Verify the already-bound receipt; preserve v=true, sources and null context-session. Revision advances; process may show closing while durable result stays terminal. |
| close_requested / exact _Cleanup owner after another terminal outcome | no_web→no_web; interrupted→interrupted; failed→failed | Require the already-approved exact terminal audit/source proof; preserve outcome/v/source pointers and null context-session, advance revision only while cleanup_complete=false. This is cleanup-scope acknowledgement, not a new decision or generic terminal refresh. |
| close_requested / actual startup recovery owner | starting/deciding/reserved/first_pass/validating → closing; closing→closing | Existing process lease held, admission quiesced, prior-process pending row with cleanup_complete=false, exact captured key/revision/current pointer and verified source state after existing budget recovery. Preserve v and all exact source/accounting references; CAS once, mirror bound new index. No live _Cleanup, new admission, provider call, citation registry or body lease is created. |
| close_requested / actual startup recovery owner for pending terminal cleanup | answered→answered; rejected→rejected; no_web→no_web; interrupted→interrupted; failed→failed | Same startup ownership and exact pending-row fence; cleanup_complete=false. Reopen existing exact receipt for answered/rejected, or required approved terminal audit/source for other outcomes; preserve terminal result/v/source references/null session and advance revision. Then use only the listed owned-restart completion event after successful actual cleanup. Missing required proof remains pending/unavailable. |
| no_web_decided / actual decision producer | deciding → no_web | Gate B/Task 4 approved actual decision event and authenticated exact key, no route/receipt/call, and either no reservation under mandatory producer coupling or the exact denied zero-reserved reservation. v=false; context_session null. Not available from starting or from an allowed reserved attempt. |
| interruption_finalized / actual cleanup or restart owner | closing → interrupted | No SearchReceipt; owned cleanup finished, real reservation absent-with-approved-proof/released/denied/settled (never outstanding), exact admitted interruption cause in {cancel, privacy_shield, restart, session_end, stop}; preserve v, null context-session. Require actual approved minimized interrupted source/audit where needed, including every pre-decision interruption. Gate B-dependent source absent→reject/pending. |
| failure_finalized / actual cleanup owner | closing → failed | Same terminal accounting/no-receipt rules; actual owned cause=error, not cancellation. Require actual approved failure source/audit, never a guessed mode decision. Cleanup failure itself does not satisfy successful completion; it remains pending. |
| mark_cleanup_complete / one-shot actual successful finish proof or owned restart completion | answered/rejected/no_web/interrupted/failed → same terminal phase | Exact source-backed terminal state plus successful completion of owned cleanup/body lifetime, no unresolved transaction, v unchanged, context-session null; set cleanup_complete=1 and advance revision. Not accepted from closing or mere source settlement. New begin remains fenced until this commit/exit is acknowledged. |
| remove_route_source / actual proven-unsent lifecycle owner | reserved/first_pass/validating → closing; closing→closing; source-backed failed/interrupted→same | Captured exact source fence and same-UoW authoritative released/unsent proof; receipt absent; actual close ownership has already fenced the body. Delete route/index and clear current route pointer atomically, preserving reservation/v and pending cleanup. For an active source row, the single current CAS simultaneously sets closing, clears route and advances r→r+1; do not mint an intermediate permit or read-refresh a revision. Closing is justified by the actual close owner, never disappearance alone. |
| remove_route_source / actual ordinary close or revocation lifecycle owner, legacy variant | legacy phase NULL → index/source absent | Exact installed legacy route/index revision and real same-transaction proven-unsent/released proof; no bound receipt and no contradictory sent/settled evidence. Delete only that canonical route source and its exact legacy index entry in the same authoritative release/removal UoW. No operation ID, sequence, phase, cleanup flag, current-summary CAS or watermark mutation is invented. Rollback restores release/source/index changes together. This branch is ordinary cleanup, independently of profile deletion. |
| Profile-dependent removal / actual profile deletion transaction | exact current projection removed, or retained index only removed | Root-adopted target proof across complete route/receipt set, closed producer issuance and drained claimed mutation. Compare captured current/index key+revision even when cleanup_complete=1; remove exact route/receipt/consume/index/current pointer projection together under the existing policy, preserve watermark/accounting/audit chain. Never create a replacement operation. |
| Exact source/start replay / original known-committed token or pure verification reader | unchanged | Verify already committed identical source and exact original identity; no INSERT OR IGNORE, bind, phase/revision change, source recreation or latest-pointer replacement. Missing source/index after legitimate removal means unavailable/conflict, never first-write fallback. |

Rows with answered/rejected/no_web/interrupted/failed reject every ordinary body
event even when cleanup_complete is still false. Only the table's close-result
preservation, successful finish completion, verified replay and applicable
lifecycle deletion may touch them. Once cleanup_complete=true, only verified
replay or applicable lifecycle deletion is allowed. Equal-phase acceptance is
limited to the explicit table rows; it is not a universal self-transition.

Selection and recovery also validate the resulting **state** invariants before
projecting evidence: starting has no sources and v=false; deciding has no route
and at most the exact denied reservation; reserved has an allowed reservation;
first_pass has its exact route/reservation; validating has those sources plus
v=true and successful first-pass accounting; answered/rejected have their exact
receipt and v=true; every terminal summary has null context-session. Closing
may preserve or legitimately remove a proven-unsent route but retains its exact
reservation/recovery obligation. A persisted malformed phase/source combination
is typed source corruption, never an affirmative no-reservation zero-cost state.

If multiple close causes occur, the actual cleanup owner captures their closed
set. Any real interruption cause takes precedence over error for the requested
interruption_finalized event; errors remain cleanup faults and never manufacture
successful cleanup. A receipt already committed takes precedence over either
terminal failure event. The table is the repository's rule; private strings
SUCCEEDED/NO_WEB/CLOSED/CLEANUP_FAILED must be translated by the actual producer
with the required receipt/audit/cleanup facts, not passed through as authority.

Terminalization and finish ordering is explicit: once the actual cleanup body
has completed all required resource cleanup successfully, it commits the
source-backed failure/interruption terminal transition while it still owns
that existing body. It then calls the real `finish_body` and uses the designated
finish proof to commit cleanup_complete. Answered/no_web similarly commit their
real terminal source before actual finish. A failed audit/terminal transaction
or unknown commit cannot produce a successful finish-completion proof. Preserve
the existing failure/recovery ownership; do not let the current unconditional
finally/finish pattern declare this new durable obligation completed. This adds
no second lease and never joins the enclosing conversation Task.
Startup uses its separate process-lease-owned sequence instead: after the
existing budget cleanup and old-session cancellation, capture the exact pending
row, commit the listed startup close_requested event, and acknowledge its exact
returned revision before the next recovery event. For an interrupted active row,
the next terminal event is interruption_finalized with actual restart cause and
the unchanged required approved audit/source proof; then owned-restart
mark_cleanup_complete follows successful cleanup. With Gate B absent, closing
may be recorded but the operation stays pending and readiness stays withdrawn;
no failed/interrupted terminal substitute is fabricated. A pending terminal
receipt/audit outcome uses the preservation edge and successful restart cleanup,
never a new interruption result. Startup never calls or reconstructs an old
handoff's finish_body; its actual recovery completion supplies the existing
restart-completion alternative. Original-UoW unknown-commit rules still apply.

`SearchStatusSourceFence` is frozen and discriminated: either exact
`LegacySearchRouteKey` plus captured index revision, or exact
`SearchOperationKey` plus exact route ID and captured current/index revision.
Never supply both key forms. Actual lifecycle owners capture it from their
already-authorized source read within their transaction; compare it again in
the removal predicate. If they must await before that transaction, retain the
captured fence and fail on drift; only a new lifecycle-owner reconciliation
event may re-evaluate its own target, never a stale producer retry.
For the legacy ordinary-removal branch, the index DELETE predicate includes
exact household_id, route_authorization_id, captured revision,
ordering_kind='legacy_issue_time', operation_id IS NULL, admission_sequence IS
NULL, phase IS NULL, validation_entered IS NULL and receipt_id IS NULL. Require
one deleted index row and one exact canonical route-key deletion after verifying
the source still equals the captured contract and real unsent/released proof.
Do not delete a whole prefix or update any current operation for that household.
Releasing the reservation, deleting the route and deleting its index share the
same transaction; any predicate failure rolls all of them back. After commit,
selection reopens the greatest remaining eligible source under its normal order,
or returns None only on its existing exhaustive-empty proof.

No first receipt for a retained non-current **new** route is permitted: its
summary could be replaced only after cleanup completion, and no public source
can undo that freeze. Even a perfect succeeded-call proof plus old index key/
revision does not reauthorize a first receipt. An exact already-committed receipt
can be verified read-only against that retained key/index revision and source;
the verification cannot yield authority to mutate the current operation.

Authentic **legacy** receipts are indexed only as already-persisted sources by
the quiesced incomplete-coverage installer: exact legacy key, exact revision 0
from that transaction and verified source receipt. This is an installation
link, not a first SearchReceipt producer; legacy key/sequence/validation remain
null-discriminated as before. No legacy producer survives the startup admission
barrier. After complete coverage, an unexpected unindexed legacy receipt is a
coverage fault for owned recovery, not permission for `bind_receipt` to invent
an operation. Test late legacy receipt ordering by producing it genuinely
before the installation barrier, not by installing an observer repair path.

### 10.4 Receipt/close transaction and revision handoff

The receipt writer must combine final canonical route/settlement verification,
first receipt insert and status bind in one synchronous callback in its existing
UoW. Earlier pure reads may precede it, but its permit claim and every first
source mutation occur in that callback. Calling record with stale ownership
must roll back any candidate source write in the entire original UoW.

| Interleaving | Required result/next owner |
| --- | --- |
| Receipt callback queued; close revokes before callback claims | Claim fails even if SQL row revision has not yet changed. No receipt/source/status mutation commits. Close uses its own exact transferred cursor to CAS closing; validation stays true. |
| Close CAS commits before a delayed first receipt callback | Captured receipt revision fails, as does body ownership. Do not re-read closing's revision to retry the receipt. No first receipt from closing. |
| Receipt callback claims first; close requested while it is running/committing | Close immediately fences future body work but waits only this owned transaction's known result. Receipt transaction may commit its already-admitted source/answered-or-rejected transition. On commit, transfer exactly its returned revision to close owner; close preserves terminal receipt result. |
| Receipt mutation returns but commit is pending/cancelled | Do not publish terminal process receipt status or advance cleanup cursor from callback return. Resolve original commit/exit. Known commit transfers new revision; proven rollback transfers unchanged revision. Unresolved remains pending/readiness-blocking. |
| Receipt committed; body acknowledgement delayed; cleanup arrives | Slot blocks any competing status mutation. Resolve/acknowledge that exact commit once, then issue cleanup event with resulting revision. An old callback retaining the pre-commit revision cannot publish/bind again. |
| Receipt committed; later ordinary close/privacy/consent | Verify receipt and preserve terminal phase, costs, source chain; clear ephemeral citation registry using existing owner. Mark completion only after actual successful finish. |
| Receipt rolled back; body was already closing | Revoke receipt permit permanently; close uses unchanged committed revision, preserves true validation marker, reconciles actual budget and the required interruption/failure audit. No first-receipt retry. |
| Exact receipt replay after B or legitimate source deletion | Already-retained identical source can be verified read-only without touching B. If removed, reject; never recreate receipt, route/index, A summary or sequence. |

Reservation and route binds follow the same claim/commit/close handoff rules.
For active-source removal, its one owned callback uses the compound CAS in the
table: expected r → closing with cleared route at r+1, alongside source/index
deletion. Final cursor is acknowledged only after commit. The removal writer
does not call a stale body bind with that newly produced revision.

### 10.5 Added adversarial acceptance cases

Add these concrete cases to the real scratch persistence/producer matrix. The
private fence mechanics can additionally have focused tests at
`tests/unit/search/test_status_writes.py`; this is a narrow extra test path for
the new private bridge, not a substitution for actual UoW/source-chain evidence.

| Test | Required assertion |
| --- | --- |
| Reservation/route first bind captures r; same operation closes at r+1 | Old first bind fails, source insertion rolls back; no fresh revision lookup rescues it. Test both before and after source insertion in the original transaction. |
| Receipt first bind captures validating r; close claims/commits first | No receipt row/index pointer/terminal phase is committed; v=true remains. |
| Callback queued in run_sync while close invalidates unclaimed permit | Rejection occurs on worker claim, even when SQL revision is still r; no call to loop-affine OperationLease from worker. |
| Receipt claim wins, close requested before commit acknowledgement | Exactly one immutable receipt commit; close receives r+1 from transaction completion, preserves outcome, then completes cleanup. No stale body retry. |
| Cancel commit acknowledgement after actual commit versus proven rollback | Committed branch is verification/acknowledgement only; rollback branch preserves r and may retry only same live owner/input; unresolved branch cannot release ownership or start B. |
| First receipt attempts after current A cleanup and B replacement | Reject although A route/settlement/index are valid and expected old index revision matches; no implicit revival of cleanup authority. |
| A committed start → cleanup → B start/cleanup → replay A start | No sequence increment, B replacement, source insert or A recreation; exact original permit is invalid/verification-only. |
| A committed start → legitimate current/source removal → replay A start | Same rejection with no retained A index/audit/UUID tombstone; watermark unchanged. |
| A's first start transaction unknown; caller attempts second invocation/new permit | Reject until original terminal outcome; same actual admission cannot mint another UUID/start token. |
| New admitted start supplies UUID of retained A | Reject cross-table UUID conflict before mutation; first issuance generates its own UUID once. |
| Illegal phase transitions | Reject starting→reserved without bind; deciding→validating; reserved→first_pass without route; first_pass→validating without verified successful result; validating→starting; true→false marker; generic transition to answered/rejected; arbitrary terminal self-refresh. |
| Denied real reservation binding | Deciding stays deciding with exact denial reference/revision; route/first-pass entry reject; no_web requires approved real decision proof. |
| Equal allowed active refresh vs equal terminal refresh | Allowed active event advances exactly one revision with identical facts; terminal body event rejects; exact replay advances none. |
| Finish/cleanup-complete race | Mere terminal phase or settled balance cannot mark complete; actual successful finish proof permits one CAS; begin B rejects until its commit/exit is acknowledged. CLEANUP_FAILED never produces that proof. |
| Legacy receipt installation vs post-barrier unowned insertion | Authentic pre-barrier receipt binds under legacy null shape; post-barrier unindexed receipt is coverage failure; no invented operation or observer repair. |
| Root-adopted profile deletion vs issued/claimed producer permit | Issued permit revoked; claimed transaction resolved before exact target deletion; delayed callback cannot recreate route/receipt/index/current. Preserve watermark and audit/accounting retention. |
| Installed legacy ordinary-close/revocation removal | Install two real legacy routes, latest genuinely unsent, then use the actual ordinary close/revocation transaction. Commit removes exactly its route/index and reveals the earlier source; repeat with sole legacy route to prove verified empty. Assert no operation/current row, sequence or phase was created and watermark unchanged. Inject failure between route/index deletes to prove release plus both deletions roll back, and stale legacy revision rejects. This test is independent of profile deletion. |
| Startup from each persisted active phase | Restart with starting, deciding, reserved, first_pass and validating fixtures produced through their real writers. The process-lease owner with admissions quiesced enters closing by exact key/revision, preserving v and real costs; no live _Cleanup/body lease/provider/registry is reconstructed. Without Gate B remain pending/readiness-blocking; with approved actual restart audit/source, use interruption_finalized then owned-restart completion. |
| Startup with pending terminal cleanup | Restart after real answered/rejected receipt commit but before cleanup_complete; preserve exact receipt/outcome/v/cost through startup close_requested and successful owned cleanup. Cover approved no_web/interrupted/failed source variants when Gate B exists. Missing terminal proof or stale pending-row revision rejects; an already completed row receives no new close/completion transition. |

No source release or Task 3 completion follows from this document correction.
The complete corrected blueprint returns to the same reviewer; full recovery
still requires Gate B/Task 4 and the actual production writer/consumer chain.
