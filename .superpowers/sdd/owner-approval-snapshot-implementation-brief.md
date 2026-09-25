# Owner Approval SQL Snapshot Implementation Plan

## Current exact source release

SOURCE RELEASED to owner_privacy_projection_binding for the exact new selector,
owned snapshot test and note below. Root main-read brief53cc65, independent review
837b36 and actual DBAPI/engine3323b4/d3945d. Review I1/M1 test corrections are now
main-read eedf69/0d1c25 and static-checked, test hash
4cee2d6e8d71495a3dfc52fc249a23d61291187291a73278083f62d04e9e8b01.
Original authored beforecopy b89c22f3 is preserved/byte-equal e5f178.

Sequencing override: root storage SQL75043 is terminal158pass269.97s (c4d07b),
all root handles terminal. C2 production781ddfaa and domain7e37c810 are frozen,
independently Approved777b8d; only a separate pure TEST precision correction is
released to the C2 author. It cannot change production without a HOLD handshake.
Thus selector SQL can execute as the sole heavy lane now; it need not wait for
that disjoint pure test-only gate. No acceptance of unverified C2 test changes is
implied. Preserve these dependency hashes; stop before changing shared code.

Add only declared callable NotImplementedError scaffolds, run actual empty-test
RED, then fully implement and test. No successful stub may remain. Do not count
fixture/import failures as behavioral RED. Keep every complete exec response and
exact nested handle; poll to terminal. All other production/fixture/Git/live-
system prohibitions remain. Root later performs independent source review/gates.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this bounded task. Steps use checkbox syntax. Root owns source release, independent review and acceptance; no Git operations are authorized.

**Goal:** Implement the two adopted bounded, metadata-only SQL selectors consumed
by the authenticated owner approval history boundary.

**Architecture:** Both synchronous selectors receive the actual caller-owned
UnitOfWorkProtocol. Pure MAC authentication and typed reconstruction execute
outside the worker between two run_sync calls in the same rollback-only UoW.
SQL returns closed immutable primitives, never authority objects or private bodies.

**Tech Stack:** Existing Python, SQLAlchemy driver SQL, private synthetic SQLCipher,
pytest/pytest-asyncio, Ruff and strict mypy. No new dependency.

## Global constraints and release prerequisites

- This document is preparation, not source release. C2 corrective production and
  tests must be frozen, independently reviewed and accepted before imports/tests.
- Root must finish/release the event-storage author's sole heavy SQL lane and
  verify dependency hashes before this task executes. Preserve every full exec
  result/session ID and drain the exact yielded handle to terminal completion.
- No new public field, route, schema, capability, authentication authority,
  retention policy or signed grammar. No event writer, projection, cursor/token,
  reader, builder or HTTP implementation in this task.
- No Git, install/download, network/browser/listener, real credentials/DB,
  provider/robot/native/VPN or OS-process discovery operations.
- All local edits use apply_patch except the explicitly scoped Ruff formatter.
- Existing transaction ownership/factory guards remain unchanged; selectors do
  not commit, rollback, start transactions, await, resample clocks, decrypt, load
  action bodies, authenticate or invoke callbacks.
- Capacity is 4096 combined action+memory candidates and 4096 cumulative unique
  support rows INCLUDING request/event envelopes. ID batches are at most128.
- Wholly detached orphan envelopes cannot be household-scoped: migration0022 has
  no household field and parent FKs normally cascade. Do not inspect unsigned
  payloads, scan global inventory or disable constraints to invent that ability.

## Exact ownership and stable inputs

Create only `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py`.
Modify only `tests/integration/storage/test_owner_approval_snapshots.py` for
bounded implementation/fixture corrections and `.superpowers/sdd/owner-approval-snapshot-test-note.md`
for execution evidence. Root must preserve the current authored test beforecopy:
`b89c22f3588190486d0006b9965f1176c8adf2c20e8b213e7841d8fe843da502`.
No existing production/helper/fixture edits; report a concrete required expansion
before touching another path.

Read the frozen C2 public types, adopted
`.superpowers/sdd/owner-approval-history-next-boundaries.md`, formal Task5,
the authored test note, and actual migrations0004/0005/0008/0022. Actual synchronous
Tx interface is `services/transactions/protocols.py:12–28`; the real async facade
at `adapters/sqlcipher/async_unit_of_work.py:345` rejects nonprimitive/deferred
worker results. Follow the existing Overview canonical parser pattern, but do not
import its unrelated private implementation or expand its scope.

## Exact interfaces and transfer

```python
from datetime import datetime
from uuid import UUID
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryData, ApprovalSupportSelectionData, HistoryFields,
)

def load_approval_evidence_data(
    tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime
) -> ApprovalHistoryData:
    raise NotImplementedError

def load_approval_support_data(
    tx: UnitOfWorkProtocol, selection: ApprovalSupportSelectionData
) -> tuple[tuple[str, HistoryFields], ...]:
    raise NotImplementedError
```

Those bodies are temporary callable RED scaffolds only after explicit root
release. Replace both before GREEN; no successful stub/default-empty fallback.

`ApprovalHistoryData = (household_UUID, observed_datetime, tuple(rows))`.
Each row is `(table_name, tuple((field_name, scalar), ...))`; scalar is exactly
None/bool/int/str/bytes/UUID/datetime. SQL rows, mappings, services, ORM objects,
dataclasses and generators never cross run_sync. Action version is literal exact
int1; memory version comes from proposal_version, never hardcoded to hide drift.

Selection is exactly `(household, observed, evidence_count, action_ids, grant_ids,
claim_ids, receipt_ids, enrollment_ids, enrollment_create_grant_ids)`.
Require exact tuple length9, exact UUID/UTC-aware datetime, exact int0..4096
(reject bool), exact tuple vectors of exact UUIDs, sorted by UUID.bytes, unique,
each length<=8192. The selector consumes this validated primitive selection only;
it cannot manufacture the authenticated evidence_count or derive it from JSON.

## Closed SQL column mappings

Use explicit SELECT lists and fixed internal table/column identifiers. The lists
below are exhaustive return fields, not permission for SELECT *.

- action_proposals -> `action`: `id AS request_id`, `1 AS version`, household_id,
  `subject_id AS actor_subject_id`, `subject_authority_generation AS actor_authority_generation`,
  resource_type, resource_id, resource_scope, session_id, turn_id, idempotency_key,
  origin, `action_name AS action`, required_assurance, policy_version,
  parameter_commitment_key_id, parameter_commitment_hmac, created_at, expires_at,
  status, execution_receipt_id, approval_evidence_format.
- memory_proposals -> `memory`: `proposal_id AS request_id`,
  `proposal_version AS version`, household_id, actor_subject_id,
  `subject_id AS target_subject_id`, session_id, turn_id, idempotency_key, operation,
  target_memory_id, expected_memory_version, sensitivity, created_at, expires_at,
  status, decided_at, decided_by_subject_id, decision_grant_id, approval_evidence_format.
- Each namespace's request/event evidence: constant namespace, request_id,
  request_version, payload, key_id, mac; event also record_kind. Do not decode
  payload. Envelope bytes are signed bounded metadata, not private source bodies.
- prepared_mutations -> `prepared`: id, proposal_id, grant_id, claim_id,
  provider_name, receipt_id, state, admin_session_id, idempotency_key, created_at,
  expires_at, executed_at. No admin-session join/equality with action session.
- action_execution_claims -> `claim`: `id AS claim_id`, proposal_id, grant_id,
  provider_name, state, receipt_id, created_at, sent_at, finished_at.
- action_receipts -> `receipt`: id, proposal_id, household_id, action_name,
  resource_scope, resource_id, idempotency_key, outcome, occurred_at.
  There is no receipt resource_type column.
- authentication_grants -> `grant`: id, household_id, subject_id, consumed_at.
- enrollment_sessions e LEFT JOIN subjects s ON s.id=e.subject_id -> `enrollment`:
  e.id, `s.household_id AS household_id`, e.subject_id, e.auth_receipt_id.
  Do not inner join, guess household, or drop a missing subject. A null derived
  household is malformed reached data and fails conversion instead of vanishing.

Never select draft_ciphertext/draft_nonce/wrapped_dek/display_ciphertext,
memory content_json/reason/claim_commitment_json, binding_json, enrollment/private
template material, or encrypted profile labels. Do not call source body loaders.

## Implementation steps

- [ ] Verify root release/dependency hashes and test beforecopy. Read the complete
  authored tests; preserve their real signer and positive controls. No monkeypatch
  may bypass MAC authentication, worker facade, source integrity or FK constraints.
- [ ] Add only the two callable NotImplementedError scaffolds above. Execute:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py::test_empty_household_two_stage_snapshot_is_exact_and_rollback_only -q --tb=short
```

Expected RED: real private fixture reaches load_approval_evidence_data and raises
NotImplementedError. Import, constructor, SQL fixture and dependency errors are
not behavioral RED; diagnose them separately before claiming it.

- [ ] Implement strict conversion helpers. UUID storage must be exact str with
  `str(UUID(raw)) == raw` (zero UUID allowed). Times must be exact str accepted by
  parse_utc_storage with `utc_storage(parsed) == raw`; require exact datetime,
  aware zero UTC offset for supplied observed_at. Never coerce strings/int/bool,
  uppercase UUIDs, impossible calendar dates or bytes-like substitutes. Preserve
  nullable fields exactly. Actor generation stays exact positive int with no
  invented JS-safe upper cap; source target-version parsing is separate from
  signed-contract validation. Validate closed field types against frozen C2.

- [ ] Implement stage1. Select action and memory sources with exact household
  WHERE and combined candidate limit+1: first table max4097, second max
  `(4096 - first_count + 1)`. Fail on overflow, never return a prefix. No active,
  source-status, kind, creation-deadline or page filtering. Retain format0 source
  rows so the pure authenticated boundary rejects rather than silently drops.
  For each namespace's selected candidate IDs, query both request and event tables
  using parameterized <=128-ID batches. Missing request stays missing for pure
  denial; no inner join suppresses its source. Validate outer version/kind/scalars
  and count all envelopes cumulatively against4096. Namespace is fixed by the
  queried table, not inferred from unauthenticated payload. Return original
  household/time and deterministic table/identity order.

- [ ] Implement the stage2 union in this fixed dependency order:
  1. All prepared rows by candidate action proposal_id.
  2. All claim rows by candidate proposal_id UNION exact signed claim IDs UNION
     prepared claim IDs.
  3. All receipt rows by candidate proposal_id UNION signed/source receipt IDs
     from selection UNION prepared receipt IDs UNION reached claim receipt IDs.
  4. All grant rows by signed/source grant IDs from selection UNION reached
     prepared/claim grant IDs.
  5. All enrollment rows by exact signed result/cancel IDs UNION every row whose
     auth_receipt_id equals a signed enrollment-create grant.
  Do not apply household/subject/proposal-match predicates to these exact reached
  rows. A wrong link must reach full verification or fail strict conversion;
  absence remains absence. Enrollment cancel does not traverse all same-subject
  sessions or require its creation grant to equal cancellation grant.

- [ ] Use one per-table physical identity map plus a global unique support count
  initialized from selection.evidence_count. Physical identity is SQL primary ID
  (`claim_id` in normalized claim output; id in other support output). Reencounter
  with identical closed fields is a no-op; differing data for one ID is a failure.
  Admit a new row only if current total<4096, otherwise raise ValueError.
  Never count a repeated selector hit again or stop searching at exact capacity.

Concrete bounded query mechanics: fixed SELECT/association column chosen only
from internal constants; batch UUID strings into <=128 parameters. Within each
batch use SQL primary-key keyset pagination, `ORDER BY <id>`, with bound `id > ?`
after the first page. Fetch raw pages of at most128 rows. Continue after duplicate
pages until exhausted or the FIRST new row exceeding remaining capacity is found.
This implements remaining-unique-capacity+1 detection; raw duplicate rows do not
consume that allowance. At zero remaining unique capacity still query every
remaining association/batch, allowing duplicate pages and rejecting any unseen
row. A fixed raw LIMIT followed by dedup without continuation is forbidden.
The raw page cap bounds transient allocation; no growing interpolated NOT IN list
or 4096 one-row duplicate probes is necessary.

```python
# Loop invariant for each fixed association query/batch:
# seen contains every physical row already emitted, across ALL selector routes.
# last_id advances even when a complete page consists solely of duplicates.
last_id = None
while True:
    page = fetch_next_bound_page(last_id, 128)  # private helper, fixed SQL mapping
    if not page:
        break
    for physical_id, closed_fields in page:
        previous = seen.get(physical_id)
        if previous is not None:
            if previous != closed_fields:
                raise ValueError("owner_approval_snapshot_conflicting_row")
            continue
        if evidence_count + emitted_support_count == 4096:
            raise ValueError("owner_approval_snapshot_support_overflow")
        seen[physical_id] = closed_fields
        emitted_support_count += 1
    last_id = page[-1][0]
```

`fetch_next_bound_page` above is a private implementation helper to define in the
new module, not an imported/external API. It uses tx.exec_driver_sql and returns
only that bounded page inside the worker. Parse/canonical-check the cursor ID
before advancing; an invalid reached row cannot disappear as pagination syntax.
For evidence composite primary keys, use fixed request_id/request_version/kind
ordering or the finite per-ID rows with the same count proof; preserve every
outer row rather than collapsing versions or event slots.

- [ ] Run the focused empty test to GREEN, then the complete authored module.
  Correct concrete private synthetic fixture mistakes only within the owned test
  file, reporting them separately. Current test and note are authoring-only, not
  infallible acceptance or a reason to weaken production behavior.
- [ ] Preserve these explicit proof cases: source4096/4097; mixed support4096
  with duplicate claim/grant routes and unseen receipt4097; unrelated same-household
  inventory excluded; >128 authenticated IDs bound/batched; missing and wrong-link
  support; exact enrollment result/create-grant/cancel routes; SQL observer's
  deliberate private-column/write controls followed by clean selector statements.
- [ ] Self-review no SQL writes/body reads, one closed tuple grammar, no JSON
  parsing, deterministic output and no private field leakage in errors. Freeze
  production and tests before exact final gates below. Root independently reviews
  the before-relative change and runs its own covering gate before acceptance.

## Required caller sequence (already embodied by real test helper)

```python
async with factory() as uow:
    try:
        first = await uow.run_sync(
            lambda tx: load_approval_evidence_data(tx, household, observed_at)
        )
        initial = approval_history_snapshot_from_data(first)
        selection = approval_history_support_selection(initial, keys=keys)
        support = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
        full = approval_history_snapshot_from_data((first[0], first[1], first[2] + support))
        verified = verify_approval_history(full, keys=keys)
    finally:
        await uow.rollback()
```

This is internal snapshot integration, not public return authorization. The later
reader owns real initial/final owner/consent checks and publication fences after
actual UoW exit. No test here claims HTTP atomicity across later awaits.

## Exact final commands after freeze and root lane release

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py -q --tb=short
.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py tests/integration/storage/test_owner_approval_snapshots.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py tests/integration/storage/test_owner_approval_snapshots.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-snapshot-mypy apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py
```

No parallel heavy suites or fresh command while a yielded handle is unaccounted
for. Report exact RED/GREEN/full commands, terminal results/warnings, all handles,
final owned hashes, fixture corrections and remaining qualifications in the
owned note. No source/offline acceptance until separate review/root verification;
no whole Approval GET, installed readiness or Phase1 completion claim.
