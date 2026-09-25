# Owner Lockout Transaction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. ROOT must fully read and preflight this plan before dispatch. No implementation or runtime is authorized by the existence of this file.

**Goal:** Add the internal authenticated intact-install owner-passkey replacement transaction and prove that every real consumer rejects the retired owner authority while completed history remains readable.

**Architecture:** One additive migration, `0026_owner_lockout_transaction` after `0025_search_operation_subject_binding`, carries the narrow epoch, authenticated run/retirement evidence and lifecycle markers. Search 0025 is separately planned over the currently implemented `0024_installation_ownership`; lockout does not claim that prerequisite exists yet. A bound repository and `OwnerLockoutReplacementCommitter.finish(run_id, proof)` use the existing serialized writer, actual target-bound enrolled provenance and canonical credential insertion; replacement, retirement, epoch CAS, receipt and audit commit together. This internal entry point is not wired to any public production caller.

**Tech Stack:** Existing Python, SQLAlchemy/Alembic, SQLCipher, Pydantic strict models, cryptography P-256, canonical JSON/HMAC, AsyncUnitOfWorkFactory and pytest. No dependencies or installation changes.

**Draft status:** Source-only and unaccepted. The concrete repository and minimal
installation-backed 19-case connected gate are now supplied; the wider all-kind
consumer/history/race test matrix still needs complete bodies and ROOT preflight.
Do not dispatch or treat the minimal gate as Tasks 1–3 acceptance.

## Global Constraints

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`. Every command uses this cwd.
- Approved authority is `docs/superpowers/specs/2026-09-23-owner-lockout-authority-proposal.md`, Option A. Preserve owner identity, PIN, unused codes, adult/child identities, guardian authority and permanent setup/first-pair closure.
- Preserve `current_owner_authority.owner_generation`, `subjects.version`, and `subjects.authority_generation`. Advance only `owner_admin_recovery_generation`, from `g` to `g+1`.
- Retire all prior owner-admin credentials across all RPs, all owner admin sessions, their proofs/LAN rows, owner challenges/grants/presence and pending action/preparation authority. Retain actual consumption timestamps, encrypted payloads, signed bindings and completed history.
- Refuse finalization while any owner-bound external claim is `sent` or `ambiguous`. Unknown state or cross-owner linkage denies. Pending claims remain historical pending claims with retired authority; never fabricate `subject_revoked`.
- Read time after writer acquisition. Original run/candidate/challenge deadlines are at most 120 seconds; no extension after factor approval. Retirement timestamps may follow ordinary authority expiry.
- Canonical credential insertion and `close_ownership_in_tx` remain in one UoW. Do not edit historical migrations, build a parallel credential registry, change last-passkey policy or issue a session from recovery.
- Existing public readiness remains eligible-only. New closed-enrollment consumption requires signed intent/ready/context, actual original target-bound SQL, strict `closed_enrolled`, exact original closure ID and exact active current owner. Restored/failed/ambiguous provenance denies.
- ROOT owns all runtime after explicit connected-worker handback. No Git writes, installs, downloads, listeners/network, browser/native/Keychain/real credentials, installed database, clock/settings, SSH/VPN/Reachy/provider actions. Source planning runs no Python/Node/imports/linters/tests.
- Runtime gates are private temporary storage only, each bounded to 180 seconds; every barrier/event/thread join is at most 10 seconds. ROOT audits exact targets before any execution. No broad-suite collection as discovery.
- No synthetic run, migration, factor grant or replacement receipt claims a completed lockout drill. Task 4 real producers, ordinary login with its fresh key, first real DPoP qualification, both family writers, API/CLI and exposure remain follow-on.

## Source reconciliation and file ownership

Read `.superpowers/sdd/owner-lockout-transaction-plan-reconciliation.md` with this plan.
The first three adopted tasks are one connected acceptance boundary. The pending
Mac-local owner/Edge split does not block these internal changes. It still blocks
installed application composition/exposure.

New files:

| File | Responsibility |
| --- | --- |
| `apps/core/migrations/versions/0026_owner_lockout_transaction.py` | Sole lockout migration, following search 0025; explicit partial-fixture helpers; strict schema; guarded downgrade. |
| `apps/core/src/tuntun_core/services/auth/owner_lockout_records.py` | Strict versioned payloads, authenticated envelopes, exact state transitions, retirement members. |
| `apps/core/src/tuntun_core/services/auth/owner_lockout_proof.py` | Finish-only internal signed request proof bound to frozen run/key/evidence; no owner session. |
| `apps/core/src/tuntun_core/services/auth/owner_lockout_challenge.py` | Exact original prepare-binding/challenge authentication with explicitly injected existing WebAuthn binding root; no producer. |
| `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py` | Complete neutral UoW, repository and original-custody interfaces; no deployment/SQL imports. |
| `apps/core/src/tuntun_core/deploy/owner_lockout_scope.py` | Narrow closed-enrollment lease and authenticated file scope reader; no positive publication. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py` | Bound run/evidence repository, strict original-target/current-owner checks, exact snapshot/retirement/CAS/postconditions. |
| `apps/core/src/tuntun_core/services/auth/owner_lockout.py` | Internal finish orchestration, original-terminal custody and exact-run reconciliation. |
| `tests/owner_lockout_support.py` | Isolated synthetic run/candidate/factor support atop actual temporary installation producer and canonical storage; no production import. |
| `tests/integration/storage/test_owner_lockout_migration.py` | Upgrade preservation, shape, unique/FK/trigger and downgrade acceptance. |
| `tests/integration/storage/test_owner_lockout_transaction.py` | Full internal replacement, denial, preservation, rollback, reconciliation and concurrency. |
| `tests/unit/auth/test_owner_lockout_records.py` | Strict parsing/MAC/projection/transition and proof binding negatives. |

Existing-file changes are confined to the exact seams listed in Tasks 1–3.
`tests/identity_support.py` and migration/package/head updates have one owner;
ROOT integrates these before other worker tests. No concurrent schema owner.

## Runtime handoff, exact bounded command wrapper

This is text for ROOT's later authorized execution, not a command to run during
source planning. Use the existing local `.venv`; no dependency resolution. Every
pytest command includes `-p no:cacheprovider`.

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

Preserve raw gate outputs. After timeout, interruption or unresolved terminal
cleanup, stop; do not launch the next gate until ROOT has reconciled ownership.

## Task 1: One schema and strict lifecycle readers

**Files:** new migration and record module above; modify
`apps/core/pyproject.toml`, repository-root `Makefile`, `services/auth/persistence.py`,
`services/auth/local.py`, `services/auth/owner_passkeys.py`,
`services/actions/proposals.py`, SQL `owner_auth_repositories.py` and
`action_repositories.py`, plus `tests/identity_support.py`. Paths beginning
`services/` or `adapters/` here are under `apps/core/src/tuntun_core/`.

**Interfaces consumed:** `utc_storage(datetime) -> str`,
`parse_utc_storage(str) -> datetime`, `canonical_mapping_bytes(dict) -> bytes`,
`PrivateCommitmentService.commit_private(purpose, payload) -> Commitment`.

**Interfaces produced:** nullable exact-UTC `revoked_at` on `_GrantState` and
`_CredentialStepUpGrant`; nullable exact-UTC `authority_retired_at` on
`PreparedMutationRecord`, `PersistedActionProposal`, `StagedActionProposal`;
`WebAuthnChallengePurpose` includes `owner_recovery`; new strict run/epoch/receipt
records defined below. Missing SQL lifecycle fields fail closed.

- [ ] Require the separately reviewed search migration `0025_search_operation_subject_binding` to be implemented first. Write migration tests against that explicit prior revision before adding lockout 0026. Preserve all prior row bytes, FKs and trigger SQL, including `0015_owner_action_sessions` immutable bindings and search 0025's tables/triggers. Insert both unused and consumed grants and compare their `binding_json`, `binding_hmac`, `consumed_at` after upgrade. Missing search 0025 is an unmet prerequisite, not lockout behavioral RED.
- [ ] ROOT runs `bounded .venv/bin/pytest -p no:cacheprovider -q tests/integration/storage/test_owner_lockout_migration.py`. Expected RED is missing 0026 or missing new lockout schema, not SQLCipher/native/environment failure.
- [ ] Add the following migration helper code. These helpers own the same statements used by full upgrade and partial current-service fixtures:

```python
revision = "0026_owner_lockout_transaction"
down_revision = "0025_search_operation_subject_binding"
branch_labels = None
depends_on = None

def _marker(table: str, column: str) -> None:
    op.execute(
        f"ALTER TABLE {table} ADD COLUMN {column} TEXT "
        f"CHECK({column} IS NULL OR (typeof({column})='text' "
        f"AND length({column})=27 AND length(CAST({column} AS BLOB))=27 "
        f"AND {column} GLOB '????-??-??T??:??:??.??????Z'))"
    )

def upgrade_identity_retirement_columns() -> None:
    _marker("authentication_grants", "revoked_at")
    _marker("action_proposals", "authority_retired_at")

def downgrade_identity_retirement_columns() -> None:
    for table, column in (
        ("authentication_grants", "revoked_at"),
        ("action_proposals", "authority_retired_at"),
    ):
        if op.get_bind().exec_driver_sql(
            f"SELECT 1 FROM {table} WHERE {column} IS NOT NULL LIMIT 1"
        ).first() is not None:
            raise RuntimeError("owner_lockout_downgrade_would_restore_authority")
    op.execute("ALTER TABLE action_proposals DROP COLUMN authority_retired_at")
    op.execute("ALTER TABLE authentication_grants DROP COLUMN revoked_at")
```

Do not rebuild either legacy table. Full upgrade also calls
`_marker("prepared_mutations", "authority_retired_at")`. The names passed to
these helpers are code constants, never caller-supplied SQL identifiers.

- [ ] Create the schema in this order: epoch, rebuilt canonical challenge,
  runs, immutable retirement snapshots, immutable retirement receipts, future
  login evidence and qualification tables. There are no seeded run/receipt/login/
  qualification rows. Use the complete column inventory in the adopted persistence
  design, with the current-source name reconciliation below.

```sql
CREATE TABLE owner_admin_recovery_epochs (
 household_id TEXT NOT NULL REFERENCES households(id),
 owner_subject_id TEXT NOT NULL REFERENCES subjects(id),
 owner_admin_recovery_generation INTEGER NOT NULL
   CHECK(typeof(owner_admin_recovery_generation)='integer'
         AND owner_admin_recovery_generation BETWEEN 1 AND 9223372036854775807),
 PRIMARY KEY(household_id,owner_subject_id)
);
INSERT INTO owner_admin_recovery_epochs
 (household_id,owner_subject_id,owner_admin_recovery_generation)
SELECT o.household_id,o.subject_id,1 FROM current_owner_authority o
JOIN subjects s ON s.id=o.subject_id AND s.household_id=o.household_id
WHERE s.profile_class='owner' AND s.active=1 AND s.revoked_at IS NULL;
```

The epoch is narrow schema metadata, not successful recovery evidence. A corrupt
existing current-owner projection must abort upgrade rather than be silently
skipped; compare all current-owner rows to the valid join before this INSERT.
New-owner initialization is a same-writer insertion explicitly described in Task 3.

The run columns are exactly:

```text
id, idempotency_key, installation_epoch_id, household_id, owner_subject_id,
owner_generation, profile_version, subject_authority_generation,
recovery_generation_before, recovery_generation_after,
browser_proof_key_sha256, reserved_credential_id, registration_challenge_id,
reservation_json, candidate_json, binding_json, recovery_grant_id,
factor_evidence_json, replacement_evidence_json, state, revision,
created_at, expires_at, updated_at, closed_at, close_reason,
integrity_key_id, integrity_hmac
```

All IDs use canonical nonnil UUID TEXT; all generations/revisions use strict
positive signed-64-bit INTEGER; timestamps use strict TEXT/byte length 27 plus
canonical parser; hashes/HMACs are exact 32-byte BLOB; key IDs are 1..128-byte
TEXT. JSON BLOB bounds are reservation/candidate 32768, binding 8192,
factor/replacement 16384. SQL `typeof` checks assert stored-type invariants and
reject TEXT in BLOB fields. SQLite INTEGER affinity can convert numeral strings
before CHECK runs; strict repository input parsing separately rejects numeric
strings and booleans. SQL requires `after=before+1` and
`before<9223372036854775807`. Authenticated JSON uses the existing contract
canonicalizer's stricter safe-integer range through `9007199254740991`; a finish
therefore requires `before<9007199254740991`. The largest supported transition is
`9007199254740990 -> 9007199254740991`. Larger stored values deny before effects;
they are not rewritten and do not imply signed-64-bit recovery support.
FKs, unique constraints, pending-owner partial uniqueness and indexes are exactly
the adopted inventory; no FK from reserved credential to canonical credential.
State groups and nullable groups are enforced together:

```sql
CHECK(state IN ('reserved','candidate_verified','factors_consumed',
 'replacement_committed','replacement_login_verified','cancelled','expired','invalidated')),
CHECK((candidate_json IS NULL)=(binding_json IS NULL)),
CHECK((factor_evidence_json IS NULL)=(recovery_grant_id IS NULL)),
CHECK(factor_evidence_json IS NULL OR candidate_json IS NOT NULL),
CHECK(replacement_evidence_json IS NULL OR factor_evidence_json IS NOT NULL),
CHECK((state IN ('cancelled','expired','invalidated'))=(closed_at IS NOT NULL)),
CHECK((closed_at IS NULL)=(close_reason IS NULL)),
CHECK(close_reason IS NULL OR close_reason IN
 ('user_cancelled','deadline_elapsed','authority_changed','superseded')),
CHECK((state='reserved' AND candidate_json IS NULL AND factor_evidence_json IS NULL
       AND replacement_evidence_json IS NULL)
 OR (state='candidate_verified' AND candidate_json IS NOT NULL
       AND factor_evidence_json IS NULL AND replacement_evidence_json IS NULL)
 OR (state='factors_consumed' AND factor_evidence_json IS NOT NULL
       AND replacement_evidence_json IS NULL)
 OR (state IN ('replacement_committed','replacement_login_verified')
       AND replacement_evidence_json IS NOT NULL)
 OR (state IN ('cancelled','expired','invalidated') AND replacement_evidence_json IS NULL)),
CHECK(created_at<expires_at AND created_at<=updated_at),
CHECK(closed_at IS NULL OR (created_at<=closed_at AND closed_at=updated_at))
```

Reserve `owner_lockout_retirement_snapshots` with `run_id` PK/FK run, canonical
`members_json` BLOB 1..1048576, `member_count` INTEGER 0..4096,
`integrity_key_id`, `integrity_hmac`. Run reservation's retirement intent stores
the snapshot commitment, exact per-kind counts and run ID locator, not duplicated
unbounded members inside its 32768-byte payload. A separate immutable
`owner_lockout_retirement_receipts` row has `id` PK, `run_id` UNIQUE/FK,
`retired_at`, canonical `receipt_json` BLOB 1..1048576,
`integrity_key_id`, `integrity_hmac`. Receipt includes all before/after member
projections and run-owned deltas; aggregate limit 4096; excess denies before any
write. Neither table cascades deletion or exposes update/delete methods.

Create login evidence/qualification schema now in this same migration, using the
adopted final addendum's exact columns. Their production writers are absent in this
slice. Evidence contains the fresh ordinary session proof-key hash; qualification
contains both `recovery_proof_key_sha256` and `login_proof_key_sha256`, plus
`login_proof_jti_sha256` and `login_proof_verified_at`. No prefilled rows and no
family success claim. In JSON evidence use `enrollment_closure_id` for current
canonical closure and `original_setup_request_id=None`; do not call it a setup
receipt. `installation_epoch_id` projects signed `OwnershipIntent.installation_epoch`.

- [ ] Rebuild only `webauthn_challenges` using 0013's complete current column,
  FK, unique and index inventory copied into this new migration. Preserve restore
  shape and all old rows; extend all three purpose constraints (enum,
  action-snapshot group, purpose-binding group) with `owner_recovery`.
  Rebuild before new run/login FKs exist. The explicit new branch is:

```sql
(purpose='owner_recovery' AND subject_id IS NOT NULL AND credential_id IS NOT NULL
 AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL
 AND admin_session_id IS NULL AND session_version IS NULL
 AND idempotency_key IS NOT NULL AND access_mode='loopback'
 AND capability IS NOT NULL AND capability='owner_admin' AND binding_json IS NOT NULL
 AND binding_hmac_key_id IS NOT NULL AND binding_hmac IS NOT NULL)
```

The sealed challenge's binding is only
`credential.owner_lockout.prepare`; final recovery grant binding is only
`credential.owner_lockout.replace`. Both bind the same frozen run, credential UUID,
owner, installation, proof key and reservation. Final grant additionally commits
the exact verified candidate and retirement snapshot. Do not overwrite challenge
binding after factors or insert a session/auth-grant into the challenge.

- [ ] Downgrade refuses any run, snapshot, retirement receipt, login evidence,
  qualification, recovery-purpose challenge, non-null retirement marker or epoch
  greater than one. For genuinely empty evidence, remove new tables in reverse FK
  order, rebuild old 0013 challenge shape and remove additive markers. An initial
  epoch of one is harmless metadata only. Never drop 0024 ownership state or 0025 search state.

- [ ] Propagate strict marker fields through the actual readers, using this
  shared implementation in `services/auth/persistence.py`:

```python
def retirement_time_from_row(row: Mapping[str, object], key: str) -> datetime | None:
    if key not in row:
        raise PermissionError("owner_authority_retirement_schema_required")
    value = row[key]
    if value is None:
        return None
    if type(value) is not str or len(value) != 27 or len(value.encode("utf-8")) != 27:
        raise PermissionError("owner_authority_retirement_invalid")
    try:
        result = parse_utc_storage(value)
    except (TypeError, ValueError) as error:
        raise PermissionError("owner_authority_retirement_invalid") from error
    if utc_storage(result) != value:
        raise PermissionError("owner_authority_retirement_invalid")
    return result
```

Add imports `Mapping`, `parse_utc_storage`, `utc_storage`. New dataclass fields
are appended with `=None` for existing source constructors; SQL readers never use
that default. `_GrantState` and `_CredentialStepUpGrant` get `revoked_at`;
their two SELECT families explicitly select it. `_grant_from_row` and
`_credential_step_up_grant_from_row` pass
`revoked_at=retirement_time_from_row(row,"revoked_at")`.
`_require_open_challenge`'s already-verified grant SELECT must include the new
column too. It remains challenge replay reporting, not a fresh grant issuer.

Prepared/proposal parsers pass
`authority_retired_at=retirement_time_from_row(row,"authority_retired_at")`.
`_to_staged` copies `row.authority_retired_at` exactly. Add strict UTC validation
to proposal `__post_init__`; raw `_lock` and `_open_persisted` retain readable
historical records. Packed scalar action-row handoff already handles TEXT/NULL;
round-trip tests prove this field survives `lock()`.

- [ ] Add `owner_recovery` to the purpose Literal and repository purpose set.
  Preserve existing `_challenge_snapshot_hmac` serialization; it already commits
  purpose, candidate UUID, all bindings and full challenge scope. Before consuming
  a recovery challenge, the new repository additionally checks the explicit
  sessionless shape above, key IDs, binding HMAC, snapshot HMAC and exact run
  reservation. No generic `purpose in set` alone grants recovery authority.
- [ ] `tests/identity_support.py`: load the new migration module using the existing
  `importlib.import_module` pattern, assign its `op=Operations(context)`, and call
  only `upgrade_identity_retirement_columns()` after 0016. In the runner's reverse
  path call `downgrade_identity_retirement_columns()` before 0016. Do not apply full
  0026 or its full search 0025 predecessor to this partial plain-SQLite fixture;
  historical schema fixtures keep their declared shapes. Import
  `apps.core.migrations.versions.0026_owner_lockout_transaction` for the additive marker
  helper only: it touches existing grant/proposal columns, not search schema,
  epochs or evidence. Full-head SQLCipher fixtures require search 0025 normally.
- [ ] Package the migration with exactly this TOML entry:

```toml
"migrations/versions/0026_owner_lockout_transaction.py" = "tuntun_core/_migration_assets/migrations/versions/0026_owner_lockout_transaction.py"
```

Add the new migration asset existence assertion to the existing wheel smoke
command in `Makefile` and change only that command's expected current head to
0026. Keep search 0025's separately added package entry and smoke assertions.
Do not run its environment-building target under the installation hold.
Update current-head expectations only: `tests/unit/test_package_smoke.py`,
`tests/integration/timers/test_timer_migration.py`,
`tests/integration/search/test_search_status_schema.py` (`_CURRENT_HEAD` only),
`tests/integration/deploy/test_core_macos_lifecycle.py`, and head assertions in
`tests/integration/storage/test_migrations.py`. Keep explicit historical revision,
old release, restore and 0024 downgrade scenarios at their declared revision;
add `0026.down_revision==0025_search_operation_subject_binding`, preserving
`0025_search_operation_subject_binding.down_revision==0024_installation_ownership`
and 0024's historical parent assertion.
- [ ] ROOT reruns the focused new migration/record targets GREEN. Record exact
  counts/outputs; no commit while Git-write hold remains.

## Task 2: Retired authority denies every new effect

**Files:** `services/auth/local.py`, `owner_passkeys.py`, SQL
`owner_auth_repositories.py`, `action_repositories.py`,
`action_claim_repositories.py`, `memory_repository.py`,
`services/actions/proposals.py`, `claims.py`, `executor.py`.

**Interfaces consumed:** Task 1's strict lifecycle fields and existing real
`require_claim_authority_in_uow` and `require_durable_acceptance_in_uow`.

**Interfaces produced:** existing live APIs now raise `auth_grant_revoked` or
`owner_authority_retired`; no `allow_retired` flag or replacement AuthContext.
Completed same-grant receipt lookup follows authenticated history only.

- [ ] Add RED tests to the existing lower-consumer suites listed under acceptance.
  Test old unused and consumed grants separately. Test real direct `mark_sent`,
  direct child-memory write proof, independent passkey step-up and pending claim
  retry. Provider fake call count must stay zero.
- [ ] Add this exact liveness check to `_load_grant` after grant integrity checks
  and before return, covering ordinary/recovery/consumed/self-delete consumers:

```python
if grant.revoked_at is not None:
    raise PermissionError("auth_grant_revoked")
```

Add the identical check after integrity validation in
`_require_credential_step_up_grant`. Both `_consume_current_grant` and
`_consume_credential_step_up_grant` CAS SQL become:

```sql
WHERE id=? AND consumed_at IS NULL AND subject_authority_generation=?
AND revoked_at IS NULL
```

Do not include revoked time in old grant binding HMAC or change `consumed_at`.
Ordinary recovery remains `RECOVERY_VERIFIED`/`recovery` and fails passkey guards.

- [ ] Change `_require_prepared_active` to:

```python
def _require_prepared_active(record: PreparedMutationRecord, now: datetime) -> None:
    _require_prepared_started(record, now)
    if record.authority_retired_at is not None:
        raise PermissionError("owner_authority_retired")
    if record.expires_at <= now:
        raise PermissionError("prepared_mutation_expired")
```

This covers staging/idempotency/session lookup/new external transition. Add
`AND authority_retired_at IS NULL` to open-to-external-pending UPDATE.
`lock_for_execution_by_scope` retains raw executed/external-pending rows; open
retired records reach the new guard. `mark_executed_in_uow` preserves the exact
receipt-bound external-pending branch and retirement marker; add to its UPDATE:

```sql
AND (state='external_pending' OR authority_retired_at IS NULL)
```

An executed exact receipt replay remains allowed with `_require_receipt_bound`.
An open retired preparation never becomes executed. No DEK erasure or fake expiry.

- [ ] In `ActionProposalService.stage_in_uow`, after authenticating the existing
  idempotency row and before returning it, reject pending retired authority. In
  `require_pending_current_in_uow`, reject after `_open_persisted` and exact binding
  verification and before subject liveness:

```python
if proposal.authority_retired_at is not None:
    raise PermissionError("owner_authority_retired")
```

For the existing staging variable use `loaded.authority_retired_at` and require
`loaded.status == "pending"` before rejecting; completed history retains its
old receipt behavior. Raw `lock` remains historical. Proposal `mark_executed`
may reconcile only an already durable receipt; keep the marker and require the
real authenticated receipt/claim/history chain at the calling coordinator.

- [ ] `_consumed_grant_temporal_boundary_matches` adds
  `AND revoked_at IS NULL` to its exact-grant query. Child memory's actual direct
  SQL adds both `AND grants.revoked_at IS NULL` and
  `AND actions.authority_retired_at IS NULL`. These are mutation-boundary checks,
  not route-only assertions.
- [ ] Strengthen `SqlActionExecutionClaimRepository.mark_sent` before its
  pending transition. Preserve idempotent `sent` return as historical state:

```python
authority = await self._authority.require_claim_authority_in_uow(
    self._uow,
    proposal_id=current.proposal_id,
    grant_id=current.grant_id,
    now=now,
)
if (
    type(authority) is not ActionExecutionClaimAuthority
    or authority.proposal_id != current.proposal_id
    or authority.grant_id != current.grant_id
):
    raise PermissionError("action_execution_claim_authority_mismatch")
```

This check shares the caller's writer with `_replace_exact`, so recovery and
pending-to-sent remain serialized even for lower-level callers. Do not call a
provider or open nested UoW here.

- [ ] In `execute_in_uow`'s existing unreceipted claim branch, before returning
  `PreparedExternalExecution`, add the real consumed-context and pending checks:

```python
_require_exact_auth_context(
    await self._authentication.require_consumed_context_in_uow(
        uow, grant_id, proposal.validated.binding
    ),
    grant_id=grant_id,
    binding=proposal.validated.binding,
)
await self._proposals.require_pending_current_in_uow(
    uow, proposal_id, proposal.validated.binding
)
```

`complete_post_commit` already authenticates both immediately before marking sent.
Preserve its exception dispatch: only exact `current_subject_authority_required`
may call subject-revocation disposal; the new distinct retirement reasons propagate.

- [ ] In `execute_in_uow`'s completed exact-claim/same-grant branch, replace live
  consumed-context reconstruction with the existing historical acceptance method:

```python
await self.require_durable_acceptance_in_uow(
    uow,
    proposal_id=proposal_id,
    grant_id=grant_id,
    claim_id=exact_claim.claim_id,
    provider_name=exact_claim.provider_name,
    receipt=exact,
)
```

For the completed no-claim branch, call that method with `claim_id=None`,
`provider_name=None` and exact original grant only if the historical accepted-action
chain validates that grant. Do not consume a retired grant merely to read history.
A different supplied grant keeps its ordinary live consumption requirements.
Preserve `api.mutations.MutationCoordinator`'s exact historical receipt and
metadata-reconciliation branches. Do not add blanket liveness checks to Qwen
completed configuration validation or approval-history reads.

- [ ] ROOT runs the focused lower-consumer gates GREEN. Verify original
  subject-deletion behaviors still use their actual causes, old consumed timestamps
  are unchanged, and exact completed external-pending reconciliation retains marker.

## Task 3: Closed-enrollment provenance, exact retirement and internal finish

**Files:** new scope/record/proof/repository/committer modules from file map;
`adapters/sqlcipher/owner_auth_repositories.py` facade registration;
canonical credential admission's narrow epoch initialization;
`tests/owner_lockout_support.py` and focused transaction tests.

**Interfaces consumed:** neutral `OwnerLockoutUnitOfWorkFactory`, real
`LocalAuthenticationService.consume_in_uow(uow, grant_id, binding) -> AuthContext`,
canonical challenge/credential bound repositories, real `AsyncAuditLedger`,
`PrivateCommitmentService`, actual target check
`_require_restore_database_in_tx(tx, database=path)`, strict
`ownership_row_in_tx(tx)`, signed-record `verify_record` and `require_intent_binding`.

**Interfaces produced:**

```python
class OwnerLockoutReplacementCommitter:
    def require_uow_factory(self, factory: OwnerLockoutUnitOfWorkFactory) -> None: ...
    async def finish(self, run_id: UUID, proof: RecoveryRequestProof) -> OwnerLockoutRunView: ...

class SqlOwnerLockoutRepository:
    async def load_in_uow(self, run_id: UUID) -> OwnerLockoutRun: ...
    async def require_current_scope_in_uow(self, run: OwnerLockoutRun,
                                           *, committed: bool) -> None: ...
    async def require_factors_and_challenge_in_uow(self, run: OwnerLockoutRun,
                                                  *, now: datetime) -> WebAuthnChallengeRecord: ...
    async def snapshot_prior_owner_authority_in_uow(
        self, scope: OwnerLockoutScope, *, run_id: UUID, recovery_generation: int,
    ) -> RetirementSnapshot: ...
    async def require_exact_prior_authority_in_uow(self, run: OwnerLockoutRun,
                                                  *, now: datetime) -> RetirementSelection: ...
    async def require_no_inflight_owner_claims_in_uow(self, scope: OwnerLockoutScope) -> None: ...
    async def retire_prior_owner_authority_in_uow(self, run: OwnerLockoutRun,
                                                 selection: RetirementSelection,
                                                 *, now: datetime,
                                                 recovery_consumed_at: datetime) -> RetirementReceipt: ...
    async def advance_recovery_generation_in_uow(self, scope: OwnerLockoutScope,
                                                *, expected: int) -> None: ...
    async def record_replacement_in_uow(self, run: OwnerLockoutRun,
                                       receipt: RetirementReceipt,
                                       audit_event_id: UUID, *, now: datetime
                                       ) -> OwnerLockoutRunView: ...
    async def require_committed_effects_in_uow(self, run: OwnerLockoutRun
                                              ) -> OwnerLockoutRunView: ...
```

All methods are bound to caller UoW, never commit and never open nested UoWs.
All scalar worker handoffs use immutable primitive tuples/bytes or frozen records,
never SQLAlchemy rows/cursors, mutable callbacks or native connections. Required
collaborators are constructor dependencies; no None/allow-all production fallback.
Do not register a production route/container entry for this committer yet.

- [ ] Add source-only closed-enrollment scope consumer. The file reader uses
  signed records directly because public ready intentionally calls `require_open`:

```python
def read_closed_enrollment_records_locked(
    store: LockedOwnershipStore, context: InstalledOwnershipContext
) -> tuple[OwnershipIntent, OwnershipFence]:
    raw_intent = store.read("intent.json")
    raw_ready = store.read("ready.json")
    if raw_intent is None or raw_ready is None:
        raise PermissionError("owner_lockout_installation_records_required")
    intent_payload = verify_record(raw_intent, INTENT_DOMAIN, context.public_der)
    intent = OwnershipIntent.model_validate_json(intent_payload)
    if intent.canonical() != intent_payload:
        raise PermissionError("ownership_intent_invalid")
    require_intent_binding(intent, context)
    ready_payload = verify_record(raw_ready, READY_DOMAIN, context.public_der)
    ready = OwnershipReady.model_validate_json(ready_payload)
    expected = OwnershipReady(
        schema_version="tuntun.installation-ownership.ready.v1",
        intent_sha256=intent.digest(),
        installation_epoch=intent.installation_epoch,
        database_genesis_id=intent.database_genesis_id,
    )
    if ready != expected or ready.canonical() != ready_payload:
        raise PermissionError("ownership_ready_invalid")
    fence = store.require_fenced()
    if fence.reason != "enrolled":
        raise PermissionError("owner_lockout_intact_installation_required")
    return intent, fence
```

The lease acquires existing ownership store lock before SQL and retains it through
original terminal release/reconciliation. Resolve installed context outside SQL;
tests use the actual producer's isolated synthetic target/key context. Never invoke
native prompts/signers in SQL. Before each writer use the same locked records and
current context binding; revalidate exact DB target on the actual original UoW:

```python
_require_restore_database_in_tx(tx, database=lease.database)
row = ownership_row_in_tx(tx)
if (
    row["state"] != "closed_enrolled"
    or row["scope_json"] != lease.intent.canonical().decode("utf-8")
    or row["scope_sha256"] != lease.intent.digest()
    or row["closure_id"] != lease.fence.first_operation_id
    or row["household_id"] != str(run.scope.household_id)
    or row["subject_id"] != str(run.scope.owner_subject_id)
):
    raise PermissionError("owner_lockout_closed_scope_mismatch")
```

Read exactly one matching current owner and active nonrevoked owner subject in
this same transaction. Strictly compare owner_generation, subject version and
authority_generation to run, all positive exact ints; no string/int coercion.
Require epoch equals `before` for pending finish or `after` for committed replay.
Require no restore reconciliation/quarantine outstanding. No scope comes solely
from a mutable path, row count, file existence or unsigned client flags.

- [ ] Define strict `OwnerLockoutReservationV1`, `OwnerLockoutCandidateV1`,
  `OwnerLockoutFactorEvidenceV1`, `OwnerLockoutReplacementEvidenceV1` using the
  adopted exact field inventories and current closure-name reconciliation. Each
  is frozen, strict and extra-forbid. UUIDs nonnil, counts bounded, base64 canonical,
  public JWK canonical and public-only, candidate credential hash/COSE hash/user
  handle recomputed, no extra or missing fields. All timestamps round-trip through
  `utc_storage`; no booleans accepted as ints. Row HMAC covers every SQL projection,
  state/revision, null and canonical phase blob under
  `auth.owner-lockout.run.v1`; snapshot and receipt use separate domains
  `auth.owner-lockout.retirement-snapshot.v1` and
  `auth.owner-lockout.retirement-receipt.v1`. Verify old MAC before every CAS.

Pending-state transitions are reserved → candidate_verified → factors_consumed
→ replacement_committed. The internal writer can only perform the final edge;
test-only support may seed authenticated earlier evidence. No production
`verified=True` constructor or unsigned row imports. Qualification edge belongs to
Task 4. CAS always matches `id`, previous revision and previous state; exactly one
row must change, and new MAC is derived only from authenticated old state plus
authorized output. Freeze reservation/candidate/binding/factors once.

- [ ] Implement exact retirement selectors and bounded stable member snapshots.
  Each member includes kind, canonical locator, stable authority version/scope,
  original lifecycle state and immutable binding/key commitment. Exclude changing
  nonauthority nonce/sign-count only deliberately; conservative mismatch is safe.
  Read 4097 members maximum per total snapshot and reject count >4096, never page
  away surplus. Validate UUIDs, field types, timestamps, cross-links and overflow
  before updates. Use these exact scope predicates (`H,S` are bound values):

| Kind | Predicate | Update |
| --- | --- | --- |
| canonical passkey | `household_id=H AND subject_id=S AND capability='owner_admin' AND revoked_at IS NULL` | `revoked_at=now, credential_version=credential_version+1` |
| legacy passkey | same H/S, `factor='passkey' AND capability='owner_admin' AND (active=1 OR revoked_at IS NULL)` | `active=0, revoked_at=COALESCE(revoked_at,now)` |
| admin session | all H/S, `revoked_at IS NULL` | revoke, increment session_version |
| loopback proof | joined to every H/S admin session, including already revoked session | revoke only currently unrevoked proof; retain replay rows |
| LAN session | joined to every H/S admin session | revoke only currently unrevoked LAN row, reason `owner_lockout_recovery` |
| canonical challenge | unconsumed household H, owner_admin subject S or subject-null login, OR linked H/S owner admin session | consume at now; dedicated run challenge consumed by exact method first |
| local challenge | H/S and `state='open'` | `state='denied', verified_at=now`; retain existing verified history (0004 requires terminal verified_at) |
| grant | all H/S and `revoked_at IS NULL`, unused or consumed | set revoked_at only |
| presence | H/S and `consumed_at IS NULL` | set consumed_at; separate retirement audit cause |
| prepared | open/external_pending joined to any H/S session | set authority_retired_at only |
| proposal | pending H/S owner subject OR referenced by owner grant/preparation/session | set authority_retired_at only; validate exact H/S before touching referenced row |

Snapshot reads join all relationships before filtering; mismatched referenced
household/subject must deny instead of silently falling outside a WHERE filter.
Owner-null login challenge ownership is household owner_admin login only, not all
subject-null challenges. All-RP/all-generation scope is mandatory. Preserve
non-admin credentials even on owner subject, PIN/recovery verifiers, unrelated
subjects, guardian generations, `webauthn_session_authorities`, DPoP replay rows,
LAN commissioning and completed provider outcomes.

Run-owned delta normalization is exact: own canonical recovery challenge, own PIN
grant and its authentication challenge, actual presence receipt, consumed code,
RecoveryService's verified recovery challenge and new recovery grant are identified
by authenticated evidence. Validate exact binding/scope/versions/times for each.
Only those rows are allowed to differ from frozen reservation's prior set. Do not
exclude arbitrary owner rows merely because a JSON field names them. Any unrelated
addition, deletion, revocation, binding/version change denies with
`owner_lockout_retirement_set_changed`. Factors stay consumed; no snapshot widening.

- [ ] Authenticate every owner-bound execution claim via existing
  `uow.action_execution_claims.get_by_proposal` before inspecting state. Discover
  by union of proposal owner and grant owner, then validate both scope projections
  agree, including missing/corrupt joins. Valid pending/succeeded/
  cancelled_subject_revoked/settled_subject_revoked are retained; sent/ambiguous
  raise `owner_lockout_external_effect_unresolved`; unknown state/MAC mismatch denies.
  No `dispose_subject_revoked`, provider cancellation, replay or timeout settlement.

- [ ] Finish verifies signature under frozen original recovery proof public key,
  exact run ID, action `finish`, reservation/candidate/factor/retirement commitments
  and unchanged before generation. It receives only `(run_id, proof)`, never caller
  candidate, binding, grant ID or retirement list. Proof's authenticated body is
  canonical and purpose-separated; replay may only return the same exact committed
  receipt. An uncommitted replay never refreshes time or creates new factors.

- [ ] Under one existing `BEGIN IMMEDIATE`, final writer performs:

```python
now = self._clock.now()  # after async UoW entry
run = await uow.owner_lockout.load_in_uow(run_id)
self._proofs.require_finish(run.finish_proof_scope(), proof, now=now)
await lease.require_scope_in_uow(uow, run.scope)
committed = run.state in {"replacement_committed", "replacement_login_verified"}
await uow.owner_lockout.require_current_scope_in_uow(run, committed=committed)
if committed:
    return await uow.owner_lockout.require_committed_effects_in_uow(run)
if run.state != "factors_consumed":
    raise PermissionError("owner_lockout_factors_required")
now = self._clock.now()  # resample after awaited scope checks, before pending effects
challenge = await uow.owner_lockout.require_factors_and_challenge_in_uow(run, now=now)
snapshot = await uow.owner_lockout.require_exact_prior_authority_in_uow(run, now=now)
await uow.owner_lockout.require_no_inflight_owner_claims_in_uow(run.scope)
auth = await self._authentication.consume_in_uow(uow, run.recovery_grant_id, run.binding)
if auth.assurance is not AssuranceLevel.RECOVERY_VERIFIED or auth.assurance_source != "recovery":
    raise PermissionError("owner_lockout_recovery_authority_required")
now = self._clock.now()
require_pending_finish_time(run, now, consumed_at=auth.consumed_at)
await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
    "owner_recovery", challenge.challenge_sha256, now=now
)
receipt = await uow.owner_lockout.retire_prior_owner_authority_in_uow(
    run, snapshot, now=now, recovery_consumed_at=auth.consumed_at,
)
await uow.webauthn_credentials.insert_in_uow(run.candidate.canonical_record(run.reservation, now))
await uow.owner_lockout.advance_recovery_generation_in_uow(
    run.scope, expected=run.recovery_generation_before
)
audit = self._replacement_audit(run, receipt, now)
view = await uow.owner_lockout.record_replacement_in_uow(run, receipt, audit.event_id, now=now)
await self._audit.append(uow, audit)
await uow.owner_lockout.require_immediate_postconditions_in_uow(
    await uow.owner_lockout.load_in_uow(run_id)
)
await uow.commit()
```

Retirement updates each exact frozen member by locator and original version/state;
rowcount must match. Consume own recovery grant first, revoke it in retirement too.
Candidate construction uses exact frozen verifier output and canonical
`WebAuthnCredentialRecord`, `credential_version=1`, `last_used_at=None`,
`revoked_at=None`, required owner_admin and unchanged user handle/generations.
Reserved UUID, credential ID/hash and exact public-key-byte reuse checks occur before retirement.
Byte inequality does not establish cryptographic key novelty across alternate
encodings. Semantic key validation remains the Task4 actual attestation producer's
obligation; this slice does not add legacy COSE canonicalization policy. No broad subject
revocation helper. Postconditions require exactly one unrevoked owner-admin
canonical credential, namely candidate, plus no old live authority in every
selector; original ownership closure unchanged; PIN/unused code/identity retention
commitments unchanged. Receipt/MAC/member counts match actual effects.

Epoch CAS is exact:

```sql
UPDATE owner_admin_recovery_epochs
SET owner_admin_recovery_generation=owner_admin_recovery_generation+1
WHERE household_id=? AND owner_subject_id=?
AND owner_admin_recovery_generation=?
AND owner_admin_recovery_generation<9223372036854775807
```

New-owner metadata initialization is canonical-admission-writer-only: after its
canonical owner-admin insert and ownership closure, insert an absent
`(household,subject,1)` epoch after exact active current-owner recheck. If a row
already exists preserve it; never reset it. Do not change ordinary
`CurrentOwnerAuthorityRepository.install_in_uow` in this slice: that writer is
used in deliberate partial-schema identity fixtures and does not itself admit a
passkey. Future first-owner admission must call the same metadata helper in its
writer. Missing epoch during finish always denies; finish never initializes one.

- [ ] Unknown commit handling retains exact original AsyncUnitOfWork before
  entering it. On any exception/cancellation, attempt original `aclose` at most
  three times, preserve original primary exception and diagnostics. If terminal
  release is incomplete, retain original+lease+factory, quarantine factory using
  existing exact-original mechanism, and return/raise unresolved without opening
  another UoW or releasing scope lease. No polling or cleanup task steals custody.
  Only after `terminal_release_complete` and outcome `exit_complete` may same
  factory readback begin. A matching authenticated committed run/receipt and all
  canonical effects returns that exact result. Affirmative `rolled_back` plus
  unchanged pending run permits a caller retry while original deadlines hold.
  Unknown, absent, conflicting, unavailable or wrong-target readback remains
  unresolved. Never persist a second `commit_unknown` row or synthesize rollback.

- [ ] Register the bound repository in `owner_auth_repository_facades()` before
  first factory use. Integrity collaborator is explicit in factory construction;
  do not modify existing call sites to inject empty/default production keys. The
  committer, scope consumer, proof verifier, auth and audit share exact factory
  identity. A repository facade never receives an engine/path as substitute UoW.

## Finite acceptance cases and lower-consumer evidence

New transaction fixture uses actual isolated installation producer
`issued_install`, `_prepare`, `_dispatch` from
`tests/integration/deploy/test_installation_ownership_lifecycle.py`; assert real
signed ready before canonical owner insertion. Use canonical credential repository
to close enrollment, then accepted reconciliation to persist its enrolled fence.
Do not call `fixture_intent()` to manufacture accepted installation scope or seed
`installation_ownership` with an unsigned positive JSON. Synthetic candidate/factor
records are permitted only for this internal transaction target and explicitly do
not claim real producer integration/qualification.

Use real temporary SQLCipher `AsyncUnitOfWorkFactory`, synthetic keys/fake clock,
actual lower consumers and fake provider only. Full acceptance requires two owner RPs,
old generation rows, legacy sessions without canonical credential link, LAN and
loopback proof, subject-null owner login challenge, pending registration, unused
and consumed grants, open and external-pending preparations, pending claim,
completed authenticated receipt, owner PIN plus two unused codes, owner non-admin
credential, unrelated adult and child/guardian records.

| Focused case | Required evidence |
| --- | --- |
| All prior authority | One new canonical passkey; all-RP old passkeys and every lower live consumer deny. Identity/PIN/unused codes/non-admin/adult/child byte preservation. |
| Row/MAC tampering | Shape-valid changed candidate/binding/scope/state/revision/member/count/MAC/key/expiry fails before writes. |
| Scope failure | Wrong factory/actual DB target, missing ready, malformed signed records, mismatched home/target/closure/current owner; restore/rollback/inconsistent fence all deny. |
| Set drift | Unrelated authority inserted or changed between reservation and finish denies; exact run-owned factor deltas permitted only with real evidence linkage. |
| Limits | 4097 members, generation/version max and invalid UTC deny; no truncation and no overflow. |
| Deadlines | now before creation, exact expiry, late grant/challenge/factor checks deny; no deadline refresh. |
| Rollback | Inject failure after each retirement family, candidate insert, epoch CAS, receipt insertion, audit append and commit-before-effect. No partial candidate/retirement/epoch; earlier committed factor use remains consumed. |
| Unknown commit | Commit succeeded then raises; original terminal withheld; no readback until release; exact same-run readback returns one receipt/candidate; unavailable/conflicting readback unresolved. |
| Two finishers | Existing nonblocking ownership lease may deny contender with `ownership_busy`; after first releases, same proof/run retry converges to its exact receipt. Different run/epoch fails; no second credential or factor grant. No new lock wait/polling. |
| Sent wins | Pause fake provider after sent commit and before execute; finish refuses, original factors/run unchanged. Repeat ambiguous. |
| Retirement wins | Pause before pending-to-sent; finish succeeds; subsequent lower mark_sent/coordinator denies, zero provider calls, no fake subject-revocation disposition. |
| History | Retired completed same-grant receipt retrieval and exact external-pending metadata reconciliation succeed; wrong/no receipt denies, marker preserved. |
| Ordinary boundaries | Recovery remains non-passkey; ordinary last-key guard unchanged; no new session/qualification/family row from finish. |

The following complete test appendices are part of this plan, not optional
replacement acceptance: `.superpowers/sdd/owner-lockout-migration-test-plan.md`
owns the new migration test module and exact package/schema gates;
`.superpowers/sdd/owner-lockout-local-grant-test-plan.md` owns the five real local
grant consumer cases and four exact ordinary compatibility nodes. Read each whole
appendix during ROOT preflight. Do not duplicate those test bodies here or weaken
their declared behavioral RED prerequisites. They confer no runtime authority.

Other exact named additions belong in these existing source-audited suites:

- `tests/integration/storage/test_owner_auth_persistence.py`: prepared raw/live
  split and exact receipt reconciliation.
- `tests/integration/actions/test_action_repository.py`: proposal marker scalar
  handoff, pending idempotency denial and direct claim boundary.
- `tests/integration/identity/test_local_authentication.py`: ordinary/consumed/
  self-delete retired grants and CAS.
- `tests/integration/storage/test_production_owner_passkeys.py`: independent
  step-up and old credential/session/proof denial, ordinary last-key regression.
- `tests/integration/actions/test_external_execution.py`: actual serialized
  SQL pending-to-sent race with `_SqlObservingReachyProvider` fake.
- `tests/unit/actions/test_external_coordinator.py`: distinct errors and history.
- `tests/unit/api/test_owner_mutation_coordinator.py`: exact completed replay and
  metadata-only reconciliation versus unreceipted live effect.
- `tests/integration/memory/test_child_memory_decisions.py`: direct child-write
  proof denial without changing child/guardian authority.
- `tests/integration/storage/test_owner_recovery_runtime.py`: existing ordinary
  recovery atomic one-use/non-passkey contract and native tripwires.

No broad complete suite run is implied. Divide new tests into finite groups under
the 180-second process bound, with in-process `asyncio.wait_for(..., timeout=5)`
and `threading.Event.wait(5)` / `join(5)` barriers; always release/join in finally.
No actual provider or native authentication. Reuse accepted startup81,
targetbinding42 and canonical142 regression artifacts as baseline evidence;
rerun only affected exact targets ROOT preflights.

## Exact internal finish proof implementation

This internal finish proof is signed intent for a single idempotent terminal
transition, not a new session/DPoP transport. It is deliberately unusable for
reserve/candidate/factors/status/cancel. Task 4 supplies normal transport token,
nonce and replay state before exposure. Replaying identical finish can only
observe or attempt this exact one-time run transition; it cannot change any
scope or execute another action. Freshness is independent of immutable ceremony
deadlines, which finalization still enforces.

The full new `services/auth/owner_lockout_proof.py` body is:

```python
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from tuntun_contracts.base import canonical_mapping_bytes, parse_bounded_json_value
from tuntun_core.services.auth.dpop import (
    _decode_b64url_text,
    canonicalize_p256_jwk_json,
)

_DOMAIN = b"tuntun.owner-lockout.finish-proof.v1\x00"


@dataclass(frozen=True, slots=True)
class OwnerLockoutProofScope:
    run_id: UUID
    immutable_finish_commitment: bytes
    recovery_public_jwk: bytes

    def __post_init__(self) -> None:
        if type(self.run_id) is not UUID or self.run_id.int == 0:
            raise ValueError("owner_lockout_run_id_invalid")
        if (
            type(self.immutable_finish_commitment) is not bytes
            or len(self.immutable_finish_commitment) != 32
        ):
            raise ValueError("owner_lockout_finish_commitment_invalid")
        if canonicalize_p256_jwk_json(self.recovery_public_jwk) != self.recovery_public_jwk:
            raise ValueError("owner_lockout_proof_key_noncanonical")


@dataclass(frozen=True, slots=True)
class RecoveryRequestProof:
    payload: bytes
    signature: bytes

    def __post_init__(self) -> None:
        if type(self.payload) is not bytes or not 1 <= len(self.payload) <= 2048:
            raise ValueError("owner_lockout_proof_payload_invalid")
        if type(self.signature) is not bytes or len(self.signature) != 64:
            raise ValueError("owner_lockout_proof_signature_invalid")


def finish_proof_payload(scope: OwnerLockoutProofScope, issued_at: int) -> bytes:
    if type(scope) is not OwnerLockoutProofScope or type(issued_at) is not int:
        raise TypeError("owner_lockout_exact_proof_scope_required")
    if not 0 <= issued_at <= 253402300799:
        raise ValueError("owner_lockout_proof_time_invalid")
    return canonical_mapping_bytes({
        "schema_version": "tuntun.owner-lockout.finish-proof.v1",
        "action": "finish",
        "run_id": str(scope.run_id),
        "finish_commitment_sha256": scope.immutable_finish_commitment.hex(),
        "recovery_key_sha256": hashlib.sha256(scope.recovery_public_jwk).hexdigest(),
        "issued_at": issued_at,
    })


class OwnerLockoutFinishProofVerifier:
    def require_finish(
        self, scope: OwnerLockoutProofScope, proof: RecoveryRequestProof, *, now: datetime
    ) -> None:
        if type(scope) is not OwnerLockoutProofScope or type(proof) is not RecoveryRequestProof:
            raise TypeError("owner_lockout_exact_proof_required")
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() != UTC.utcoffset(now):
            raise ValueError("owner_lockout_utc_time_required")
        body = parse_bounded_json_value(
            proof.payload, max_bytes=2048, max_depth=2,
            max_containers=2, max_structure_tokens=64,
        )
        if type(body) is not dict or type(body.get("issued_at")) is not int:
            raise PermissionError("owner_lockout_proof_invalid")
        issued_at = body["issued_at"]
        if abs(int(now.timestamp()) - issued_at) > 120:
            raise PermissionError("owner_lockout_proof_expired")
        if proof.payload != finish_proof_payload(scope, issued_at):
            raise PermissionError("owner_lockout_proof_scope_mismatch")
        public = json.loads(scope.recovery_public_jwk)
        key = ec.EllipticCurvePublicNumbers(
            int.from_bytes(_decode_b64url_text(public["x"], "x"), "big"),
            int.from_bytes(_decode_b64url_text(public["y"], "y"), "big"),
            ec.SECP256R1(),
        ).public_key()
        r = int.from_bytes(proof.signature[:32], "big")
        s = int.from_bytes(proof.signature[32:], "big")
        try:
            key.verify(
                encode_dss_signature(r, s), _DOMAIN + proof.payload,
                ec.ECDSA(hashes.SHA256()),
            )
        except InvalidSignature as error:
            raise PermissionError("owner_lockout_proof_signature_invalid") from error
```

The earlier finish orchestration calls
`self._proofs.require_finish(run.finish_proof_scope(), proof, now=now)`.
`run.finish_proof_scope()` requires candidate/factor evidence present and hashes
canonical JSON containing the *authenticated immutable* reservation, candidate,
binding, factors and retirement snapshot commitment. Do not include mutable
run state/revision/replacement receipt in that digest, because committed same-run
readback must authenticate the same original intent. Never accept a digest from
the proof as authoritative input.

The following complete unit test bodies go in
`tests/unit/auth/test_owner_lockout_records.py` for this proof seam:

```python
import base64
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier, OwnerLockoutProofScope,
    RecoveryRequestProof, finish_proof_payload,
)


def _finish_proof_case():
    key = ec.derive_private_key(73, ec.SECP256R1())
    numbers = key.public_key().public_numbers()
    def encoded(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")
    scope = OwnerLockoutProofScope(
        UUID(int=37), bytes(range(32)), canonical_mapping_bytes({
            "crv": "P-256", "kty": "EC", "x": encoded(numbers.x), "y": encoded(numbers.y),
        }),
    )
    now = datetime(2026, 9, 24, tzinfo=UTC)
    payload = finish_proof_payload(scope, int(now.timestamp()))
    r, s = decode_dss_signature(key.sign(
        b"tuntun.owner-lockout.finish-proof.v1\x00" + payload,
        ec.ECDSA(hashes.SHA256()),
    ))
    proof = RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))
    return scope, proof, now


def test_exact_internal_finish_proof_is_idempotent_signed_intent():
    scope, proof, now = _finish_proof_case()
    verifier = OwnerLockoutFinishProofVerifier()
    verifier.require_finish(scope, proof, now=now)
    verifier.require_finish(scope, proof, now=now)


@pytest.mark.parametrize("changed", ["run", "commitment", "signature", "time"])
def test_finish_proof_cannot_cross_scope_or_deadline(changed):
    scope, proof, now = _finish_proof_case()
    if changed == "run":
        scope = replace(scope, run_id=UUID(int=38))
    elif changed == "commitment":
        scope = replace(scope, immutable_finish_commitment=bytes(reversed(range(32))))
    elif changed == "signature":
        proof = replace(proof, signature=bytes(64))
    else:
        now += timedelta(seconds=121)
    with pytest.raises(PermissionError):
        OwnerLockoutFinishProofVerifier().require_finish(scope, proof, now=now)


def test_finish_proof_rejects_extra_fields_and_noncanonical_payload():
    scope, proof, now = _finish_proof_case()
    malformed = replace(proof, payload=proof.payload + b" ")
    with pytest.raises(PermissionError):
        OwnerLockoutFinishProofVerifier().require_finish(scope, malformed, now=now)
```

## Neutral record code and dependency direction

Service code consumes neutral protocols/frozen records. Only the SQL adapter
imports `AsyncUnitOfWorkFactory`; only the deploy adapter imports ownership store,
installed context and release layout. The service constructor receives a callable
factory satisfying the dedicated `OwnerLockoutUnitOfWorkFactory` protocol and verifies
identity via collaborators' `require_uow_factory`. Do not add service imports of
`deploy.*` or `adapters.sqlcipher.*` to implement the orchestration snippets.

The strict payload portion of `services/auth/owner_lockout_records.py` is:

```python
from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Annotated, Literal, Protocol, TypeVar
from uuid import UUID

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment, canonical_mapping_bytes, parse_bounded_json_value
from tuntun_core.services.auth.dpop import canonicalize_p256_jwk_json
from tuntun_core.services.auth.dpop import _public_key_from_canonical_jwk
from tuntun_core.services.auth.owner_lockout_proof import OwnerLockoutProofScope
from tuntun_core.services.auth.persistence import WebAuthnCredentialRecord
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

MAX_GENERATION = 9007199254740991  # existing canonical JSON's RFC 8785 safe integer ceiling


def _identifier(value: str) -> str:
    parsed = UUID(value)
    if parsed.int == 0 or str(parsed) != value:
        raise ValueError("owner_lockout_identifier_invalid")
    return value


def _utc(value: str) -> str:
    parsed = parse_utc_storage(value)
    if len(value) != 27 or len(value.encode("utf-8")) != 27 or utc_storage(parsed) != value:
        raise ValueError("owner_lockout_timestamp_invalid")
    return value


def _base64(value: str) -> str:
    raw = base64.b64decode(value, validate=True)
    if base64.b64encode(raw).decode("ascii") != value:
        raise ValueError("owner_lockout_base64_invalid")
    return value


def _version_one(value: object) -> int:
    if type(value) is not int or value != 1:
        raise ValueError("owner_lockout_credential_version_invalid")
    return value


Identifier = Annotated[str, Field(min_length=36, max_length=36), AfterValidator(_identifier)]
UtcText = Annotated[str, Field(min_length=27, max_length=27), AfterValidator(_utc)]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Positive = Annotated[int, Field(ge=1, le=MAX_GENERATION)]
PublicBlob = Annotated[str, Field(min_length=4, max_length=16384), AfterValidator(_base64)]
VersionOne = Annotated[Literal[1], BeforeValidator(_version_one)]
Count = Annotated[int, Field(ge=0, le=4096)]


class StrictRecord(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="json"))


class OwnerLockoutScope(StrictRecord):
    installation_epoch_id: Identifier
    installation_identity_commitment: Digest
    database_genesis_id: Identifier
    enrollment_closure_id: Identifier
    original_setup_request_id: None
    qualified_source_identity_commitment: Digest
    execution_provenance: Literal["installed_intact", "offline_fixture"]
    household_id: Identifier
    owner_subject_id: Identifier
    owner_generation: Positive
    profile_version: Positive
    subject_authority_generation: Positive


class RetirementCounts(StrictRecord):
    webauthn_credentials: Count
    auth_credentials: Count
    admin_sessions: Count
    loopback_session_proofs: Count
    lan_admin_sessions: Count
    webauthn_challenges: Count
    authentication_challenges: Count
    authentication_grants: Count
    local_presence_receipts: Count
    prepared_mutations: Count
    action_proposals: Count

    @model_validator(mode="after")
    def aggregate_bound(self):
        if sum(self.model_dump().values()) > 4096:
            raise ValueError("owner_lockout_member_limit_exceeded")
        return self

    @classmethod
    def from_members(cls, members):
        counts = dict.fromkeys(cls.model_fields, 0)
        for member in members:
            if member.kind not in counts:
                raise ValueError("owner_lockout_member_kind_invalid")
            counts[member.kind] += 1
        return cls.model_validate(counts, strict=True)


class RetirementIntent(StrictRecord):
    snapshot_run_id: Identifier
    snapshot_commitment: Digest
    counts: RetirementCounts


class OwnerLockoutReservationV1(OwnerLockoutScope):
    schema_version: Literal["tuntun.owner-lockout.reservation.v1"]
    run_id: Identifier
    idempotency_key: Identifier
    recovery_generation_before: Positive
    recovery_generation_after: Positive
    browser_proof_public_key_p256_jwk_json: str
    browser_proof_key_sha256: Digest
    reserved_credential_id: Identifier
    registration_challenge_id: Identifier
    rp_id: Annotated[str, Field(min_length=1, max_length=253)]
    origin: Annotated[str, Field(min_length=1, max_length=512)]
    capability: Literal["owner_admin"]
    user_handle_b64: PublicBlob
    retirement_intent: RetirementIntent
    created_at: UtcText
    expires_at: UtcText

    @model_validator(mode="after")
    def exact_reservation(self):
        key = self.browser_proof_public_key_p256_jwk_json.encode("utf-8")
        if canonicalize_p256_jwk_json(key) != key:
            raise ValueError("owner_lockout_key_noncanonical")
        _public_key_from_canonical_jwk(key)
        if hashlib.sha256(key).hexdigest() != self.browser_proof_key_sha256:
            raise ValueError("owner_lockout_key_hash_mismatch")
        if self.recovery_generation_after != self.recovery_generation_before + 1:
            raise ValueError("owner_lockout_epoch_invalid")
        created, expires = parse_utc_storage(self.created_at), parse_utc_storage(self.expires_at)
        if not created < expires <= created + timedelta(seconds=120):
            raise ValueError("owner_lockout_deadline_invalid")
        if self.retirement_intent.snapshot_run_id != self.run_id:
            raise ValueError("owner_lockout_snapshot_run_mismatch")
        if len(base64.b64decode(self.user_handle_b64)) > 64:
            raise ValueError("owner_lockout_user_handle_invalid")
        return self


class OwnerLockoutCandidateV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.candidate.v1"]
    run_id: Identifier
    reservation_commitment: Digest
    credential_id_bytes_b64: PublicBlob
    credential_id_sha256: Digest
    public_key_cose_b64: PublicBlob
    public_key_sha256: Digest
    user_handle_b64: PublicBlob
    initial_sign_count: Annotated[int, Field(ge=0, le=4294967295)]
    transports: tuple[Literal["ble", "hybrid", "internal", "nfc", "usb"], ...]
    aaguid: Annotated[str, Field(min_length=36, max_length=36)]
    attestation_format: Annotated[str, Field(min_length=1, max_length=32)]
    device_type: Literal["single_device", "multi_device"]
    backed_up: bool
    rp_id: Annotated[str, Field(min_length=1, max_length=253)]
    origin: Annotated[str, Field(min_length=1, max_length=512)]
    capability: Literal["owner_admin"]
    credential_version: VersionOne
    registration_challenge_id: Identifier
    registration_challenge_sha256: Digest
    attestation_request_commitment: Digest
    verified_at: UtcText
    expires_at: UtcText

    @model_validator(mode="after")
    def exact_public_material(self):
        credential = base64.b64decode(self.credential_id_bytes_b64)
        public = base64.b64decode(self.public_key_cose_b64)
        if not 1 <= len(credential) <= 1024 or not 1 <= len(public) <= 4096:
            raise ValueError("owner_lockout_candidate_size_invalid")
        if hashlib.sha256(credential).hexdigest() != self.credential_id_sha256:
            raise ValueError("owner_lockout_credential_hash_mismatch")
        if hashlib.sha256(public).hexdigest() != self.public_key_sha256:
            raise ValueError("owner_lockout_public_key_hash_mismatch")
        if not 1 <= len(base64.b64decode(self.user_handle_b64)) <= 64:
            raise ValueError("owner_lockout_user_handle_invalid")
        if len(self.transports) > 5 or len(set(self.transports)) != len(self.transports):
            raise ValueError("owner_lockout_transports_invalid")
        if str(UUID(self.aaguid)) != self.aaguid:
            raise ValueError("owner_lockout_aaguid_invalid")
        if self.verified_at >= self.expires_at:
            raise ValueError("owner_lockout_candidate_time_invalid")
        return self

    def canonical_record(
        self, reservation: OwnerLockoutReservationV1, now: datetime
    ) -> WebAuthnCredentialRecord:
        return WebAuthnCredentialRecord(
            id=UUID(reservation.reserved_credential_id),
            household_id=UUID(reservation.household_id),
            subject_id=UUID(reservation.owner_subject_id),
            capability="owner_admin",
            credential_id_bytes=base64.b64decode(self.credential_id_bytes_b64),
            credential_id_sha256=bytes.fromhex(self.credential_id_sha256),
            public_key_cose=base64.b64decode(self.public_key_cose_b64),
            user_handle=base64.b64decode(self.user_handle_b64),
            sign_count=self.initial_sign_count, transports=self.transports,
            rp_id=self.rp_id, origin=self.origin,
            owner_generation=reservation.owner_generation,
            profile_version=reservation.profile_version, credential_version=1,
            aaguid=self.aaguid, attestation_format=self.attestation_format,
            device_type=self.device_type, backed_up=self.backed_up,
            created_at=now, last_used_at=None, revoked_at=None,
        )


class OwnerLockoutFactorEvidenceV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.factors.v1"]
    run_id: Identifier
    binding_commitment: Digest
    pin_grant_id: Identifier
    pin_credential_id: Identifier
    pin_credential_version: Positive
    presence_receipt_id: Identifier
    recovery_code_credential_id: Identifier
    recovery_code_credential_version: Positive
    recovery_challenge_id: Identifier
    recovery_grant_id: Identifier
    code_consumed_audit_event_id: Identifier
    grant_issued_audit_event_id: Identifier
    consumed_at: UtcText
    recovery_grant_expires_at: UtcText

    @model_validator(mode="after")
    def factor_time(self):
        if self.consumed_at >= self.recovery_grant_expires_at:
            raise ValueError("owner_lockout_factor_time_invalid")
        if self.pin_grant_id == self.recovery_grant_id:
            raise ValueError("owner_lockout_factor_identity_invalid")
        return self


class OwnerLockoutReplacementEvidenceV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.replacement.v1"]
    run_id: Identifier
    binding_commitment: Digest
    replacement_credential_id: Identifier
    replacement_credential_id_sha256: Digest
    replacement_public_key_sha256: Digest
    replacement_credential_version: VersionOne
    recovery_generation_after: Positive
    retirement_receipt_id: Identifier
    retirement_receipt_commitment: Digest
    replacement_audit_event_id: Identifier
    enrollment_closure_id: Identifier
    committed_at: UtcText


class OwnerLockoutLoginEvidenceV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.login-evidence.v1"]
    run_id: Identifier
    admin_session_id: Identifier
    login_challenge_id: Identifier
    replacement_credential_id: Identifier
    replacement_credential_id_sha256: Digest
    replacement_credential_version: VersionOne
    recovery_generation: Positive
    session_proof_key_sha256: Digest
    run_replacement_evidence_commitment: Digest
    authenticated_at: UtcText


class OwnerLockoutQualificationV1(OwnerLockoutScope):
    schema_version: Literal["tuntun.owner-lockout.qualification.v1"]
    receipt_id: Identifier
    run_id: Identifier
    recovery_generation: Positive
    replacement_credential_id: Identifier
    replacement_credential_id_sha256: Digest
    replacement_public_key_sha256: Digest
    replacement_credential_version: VersionOne
    rp_id: Annotated[str, Field(min_length=1, max_length=253)]
    origin: Annotated[str, Field(min_length=1, max_length=512)]
    recovery_proof_key_sha256: Digest
    login_proof_key_sha256: Digest
    login_proof_jti_sha256: Digest
    login_proof_verified_at: UtcText
    binding_commitment: Digest
    factor_evidence_commitment: Digest
    replacement_evidence_commitment: Digest
    retirement_receipt_id: Identifier
    retirement_receipt_commitment: Digest
    login_challenge_id: Identifier
    login_admin_session_id: Identifier
    login_audit_event_id: Identifier
    qualified_at: UtcText

    @model_validator(mode="after")
    def exact_proof_time(self):
        if self.qualified_at != self.login_proof_verified_at:
            raise ValueError("owner_lockout_qualification_proof_time_mismatch")
        return self


RetirementKind = Literal[
    "webauthn_credentials", "auth_credentials", "admin_sessions",
    "loopback_session_proofs", "lan_admin_sessions", "webauthn_challenges",
    "authentication_challenges", "authentication_grants", "local_presence_receipts",
    "prepared_mutations", "action_proposals",
]


class RetirementMember(StrictRecord):
    kind: RetirementKind
    locator: Annotated[str, Field(min_length=36, max_length=64)]
    authority_version: Positive | None
    projection_commitment: Digest
    immutable_projection_commitment: Digest
    lifecycle: Annotated[str, Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def exact_locator_and_version(self):
        if self.kind == "loopback_session_proofs":
            if len(self.locator) != 64 or any(c not in "0123456789abcdef" for c in self.locator):
                raise ValueError("owner_lockout_member_locator_invalid")
        else:
            _identifier(self.locator)
        versioned = self.kind in {
            "webauthn_credentials", "auth_credentials", "admin_sessions",
            "prepared_mutations", "action_proposals",
        }
        if versioned != (self.authority_version is not None):
            raise ValueError("owner_lockout_member_version_invalid")
        allowed = {
            "webauthn_credentials": {"live", "retired"},
            "auth_credentials": {"live", "retired"},
            "admin_sessions": {"live", "retired"},
            "loopback_session_proofs": {"live", "retired"},
            "lan_admin_sessions": {"live", "retired"},
            "webauthn_challenges": {"open", "consumed"},
            "authentication_challenges": {"open", "verified", "denied", "expired"},
            "authentication_grants": {"live", "retired"},
            "local_presence_receipts": {"open", "consumed"},
            "prepared_mutations": {"open", "external_pending", "executed", "expired"},
            "action_proposals": {"pending", "executed", "expired"},
        }
        if self.lifecycle not in allowed[self.kind]:
            raise ValueError("owner_lockout_member_lifecycle_invalid")
        return self


class RetirementSnapshot(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.retirement-snapshot.v1"]
    run_id: Identifier
    scope: OwnerLockoutScope
    recovery_generation: Positive
    members: tuple[RetirementMember, ...]
    preserved_owner_state_commitment: Digest

    @model_validator(mode="after")
    def bounded_unique_sorted_members(self):
        keys = [(item.kind, item.locator) for item in self.members]
        if len(keys) > 4096 or keys != sorted(keys) or len(set(keys)) != len(keys):
            raise ValueError("owner_lockout_members_invalid")
        return self


class RetirementReceipt(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.retirement-receipt.v1"]
    receipt_id: Identifier
    run_id: Identifier
    snapshot_commitment: Digest
    recovery_generation_before: Positive
    recovery_generation_after: Positive
    retired_at: UtcText
    before: tuple[RetirementMember, ...]
    after: tuple[RetirementMember, ...]
    consumed_recovery_grant_id: Identifier
    consumed_recovery_challenge_id: Identifier
    preserved_owner_state_commitment: Digest

    @model_validator(mode="after")
    def exact_member_pair(self):
        before = [(member.kind, member.locator) for member in self.before]
        after = [(member.kind, member.locator) for member in self.after]
        if before != after or before != sorted(before) or len(set(before)) != len(before):
            raise ValueError("owner_lockout_receipt_members_invalid")
        if len(before) > 4096 or self.recovery_generation_after != self.recovery_generation_before + 1:
            raise ValueError("owner_lockout_receipt_epoch_invalid")
        return self


class RetirementSelection(StrictRecord):
    """Ephemeral exact selection, never a replacement for the frozen snapshot."""

    snapshot: RetirementSnapshot
    before: tuple[RetirementMember, ...]

    @model_validator(mode="after")
    def exact_sorted_superset(self):
        keys = [(member.kind, member.locator) for member in self.before]
        frozen = {(member.kind, member.locator): member for member in self.snapshot.members}
        if len(keys) > 4096 or keys != sorted(keys) or len(set(keys)) != len(keys):
            raise ValueError("owner_lockout_selection_members_invalid")
        observed = {(member.kind, member.locator): member for member in self.before}
        if not frozen.keys() <= observed.keys() or any(observed[key] != value for key, value in frozen.items()):
            raise ValueError("owner_lockout_selection_snapshot_changed")
        if len(observed) != len(frozen) + 6:
            raise ValueError("owner_lockout_selection_run_artifacts_invalid")
        return self


RecordT = TypeVar("RecordT", bound=StrictRecord)


def parse_record(kind: type[RecordT], raw: bytes, maximum: int) -> RecordT:
    if type(raw) is not bytes or not 1 <= len(raw) <= maximum:
        raise PermissionError("owner_lockout_record_size_invalid")
    # Bounded parse precedes Pydantic. JSON mode intentionally accepts arrays as
    # immutable tuple fields, but strict scalar parsing still rejects coercion.
    parse_bounded_json_value(
        raw, max_bytes=maximum, max_depth=12,
        max_containers=16384, max_structure_tokens=65536,
    )
    record = kind.model_validate_json(raw, strict=True)
    if record.canonical() != raw:
        raise PermissionError("owner_lockout_record_noncanonical")
    return record


def require_retirement_capacity(snapshot: RetirementSnapshot) -> None:
    """Pre-factor capacity only; synthetic placeholders grant no authority."""
    # Six distinct run-owned artifact slots are reserved even when an actual
    # factor producer later reuses a row already in the frozen prior set.
    additions = (
        "webauthn_challenges", "authentication_challenges", "authentication_grants",
        "local_presence_receipts", "authentication_challenges", "authentication_grants",
    )
    if len(snapshot.members) + len(additions) > 4096:
        raise PermissionError("owner_lockout_retirement_capacity_exceeded")
    longest_lifecycle = {
        "webauthn_credentials": "retired", "auth_credentials": "retired",
        "admin_sessions": "retired", "loopback_session_proofs": "retired",
        "lan_admin_sessions": "retired", "webauthn_challenges": "consumed",
        "authentication_challenges": "verified", "authentication_grants": "retired",
        "local_presence_receipts": "consumed", "prepared_mutations": "external_pending",
        "action_proposals": "executed",
    }
    def upper_member(kind: str, locator: str, version: int | None) -> dict[str, object]:
        return {
            "kind": kind, "locator": locator,
            "authority_version": None if version is None else MAX_GENERATION,
            "projection_commitment": "f" * 64,
            "immutable_projection_commitment": "f" * 64,
            "lifecycle": longest_lifecycle[kind],
        }
    upper = [upper_member(item.kind, item.locator, item.authority_version) for item in snapshot.members]
    upper.extend(upper_member(kind, str(UUID(int=index + 1)), None)
                 for index, kind in enumerate(additions))
    # IDs/hash/time widths are fixed by strict records. Maximum canonical
    # version widths and longest per-kind lifecycle strings bound both sides.
    upper_receipt = {
        "schema_version": "tuntun.owner-lockout.retirement-receipt.v1",
        "receipt_id": str(UUID(int=1)), "run_id": snapshot.run_id,
        "snapshot_commitment": "f" * 64,
        "recovery_generation_before": MAX_GENERATION,
        "recovery_generation_after": MAX_GENERATION,
        "retired_at": "2026-09-24T00:00:00.000000Z",
        "before": upper, "after": upper,
        "consumed_recovery_grant_id": str(UUID(int=1)),
        "consumed_recovery_challenge_id": str(UUID(int=1)),
        "preserved_owner_state_commitment": "f" * 64,
    }
    try:
        for raw in (snapshot.canonical(), canonical_mapping_bytes(upper_receipt)):
            parse_bounded_json_value(
                raw, max_bytes=1048576, max_depth=12,
                max_containers=16384, max_structure_tokens=65536,
            )
    except ValueError as error:
        raise PermissionError("owner_lockout_retirement_capacity_exceeded") from error


def authenticated_projection(values: Mapping[str, object]) -> bytes:
    result: dict[str, object] = {}
    for key, value in values.items():
        if type(key) is not str:
            raise TypeError("owner_lockout_projection_key_invalid")
        if type(value) is bytes:
            result[key] = {"blob_b64": base64.b64encode(value).decode("ascii")}
        elif value is None or type(value) in {str, int}:
            result[key] = value
        else:
            raise TypeError("owner_lockout_projection_scalar_invalid")
    return canonical_mapping_bytes(result)


class PrivateCommitmentsPort(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class OwnerLockoutRecordAuthenticator:
    def __init__(self, commitments: PrivateCommitmentsPort) -> None:
        if not callable(getattr(commitments, "commit_private", None)):
            raise TypeError("owner_lockout_commitments_required")
        self._commitments = commitments

    def seal(self, purpose: str, values: Mapping[str, object]) -> tuple[str, bytes]:
        commitment = self._commitments.commit_private(purpose, authenticated_projection(values))
        return commitment.key_id, base64.b64decode(commitment.value_b64, validate=True)

    def require(self, purpose: str, row: Mapping[str, object]) -> None:
        values = dict(row)
        key_id = values.pop("integrity_key_id")
        digest = values.pop("integrity_hmac")
        expected_key, expected = self.seal(purpose, values)
        if (
            type(key_id) is not str or key_id != expected_key
            or type(digest) is not bytes or len(digest) != 32
            or not hmac.compare_digest(digest, expected)
        ):
            raise PermissionError("owner_lockout_record_authentication_failed")

    def commitment(self, purpose: str, raw: bytes) -> str:
        value = self._commitments.commit_private(purpose, raw)
        return base64.b64decode(value.value_b64, validate=True).hex()

    def parameter_commitment(self, raw: bytes) -> Commitment:
        return self._commitments.commit_private("action.parameters", raw)
```

The candidate call in final-writer orchestration therefore passes
`run.reservation`, not the narrower identity-only `run.scope`, to
`canonical_record`. `scope` identifiers are canonical strings in these storage
models; existing repository methods take exact UUIDs and must receive explicit
`UUID(scope.household_id)` / `UUID(scope.owner_subject_id)`. This conversion is
after strict canonical parsing, never tolerant caller input coercion.

The complete service-neutral lease protocol is in `owner_lockout_ports.py` below,
not in the records module. Deploy scope adapter owns original target checks through SQL adapter composition;
it must not pass native connections to the service. Repository accepts neutral
expected scope after lease check and independently validates current owner/epoch.
Protocol implementation imports run in the adapter direction only.

Facade registration remains backward compatible without a default signing key:

```python
def owner_auth_repository_facades(
    *, owner_lockout_authenticator: OwnerLockoutRecordAuthenticator | None = None,
    owner_lockout_challenges: OwnerLockoutChallengeVerifier | None = None,
    owner_lockout_factors: OwnerLockoutFactorVerifier | None = None,
) -> Mapping[str, _FacadeFactory]:
    facades = {
        "admin_sessions": _FacadeFactory(SqlAdminSessionRepository),
        "prepared_mutations": _FacadeFactory(SqlPreparedMutationRepository),
        "lan_admin_sessions": _FacadeFactory(SqlLanAdminSessionRepository),
        "webauthn_challenges": _FacadeFactory(SqlWebAuthnChallengeRepository),
        "webauthn_credentials": _FacadeFactory(SqlWebAuthnCredentialRepository),
    }
    supplied = (owner_lockout_authenticator, owner_lockout_challenges, owner_lockout_factors)
    if any(value is not None for value in supplied) and any(value is None for value in supplied):
        raise TypeError("owner_lockout_integrity_dependencies_must_be_supplied_together")
    if owner_lockout_authenticator is not None:
        if type(owner_lockout_authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_authenticator_required")
        if type(owner_lockout_challenges) is not OwnerLockoutChallengeVerifier:
            raise TypeError("owner_lockout_challenge_verifier_required")
        if type(owner_lockout_factors) is not OwnerLockoutFactorVerifier:
            raise TypeError("owner_lockout_factor_verifier_required")
        facades["owner_lockout"] = _FacadeFactory(
            lambda uow: SqlOwnerLockoutRepository(
                uow, owner_lockout_authenticator, owner_lockout_challenges, owner_lockout_factors,
            )
        )
    return facades
```

Import the new repository/authenticator only in the adapter module. Existing
ordinary callers get their existing facades and cannot call lockout. The isolated
lockout composition explicitly constructs
`OwnerLockoutRecordAuthenticator(PrivateCommitmentService(keys.action_parameters))`
before factory first use and passes it to this function. The service rejects
missing repository dependency; it never manufactures an authenticator.
The same composition explicitly supplies `OwnerLockoutChallengeVerifier` with
the existing canonical WebAuthn service's exact `binding_root` and `binding_key_id`.
Do not infer that configuration from the record authenticator: domains differ,
and tests may use distinct roots. Current task1 local-auth composition explicitly
uses `keys.action_parameters.root_key`/key ID as its binding material; isolated
composition must pass that same configured material to both actual local auth and
the canonical challenge verifier. No root is read from a run. All three optional
facade arguments absent preserves ordinary composition; a partial set is an error,
not a permissive fallback. The factor verifier explicitly receives actual local
authentication, configured pure presence authority, audit-chain verifier and
recovery audit-payload material, as defined below; it opens no key provider.

`PrivateCommitmentService` is imported by the adapter/composition, not the neutral
records module: identity runtime already imports RecoveryService, which will
eventually import the lockout recorder, so a records → identity runtime import
would create a future circular dependency.

The exact additional Makefile smoke assertions, inside its existing private
wheel smoke command, are:

```python
assert (config_path.parent / "migrations" / "versions" / "0025_search_operation_subject_binding.py").is_file()
assert (config_path.parent / "migrations" / "versions" / "0026_owner_lockout_transaction.py").is_file()
assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0026_owner_lockout_transaction",)]
assert {"owner_admin_recovery_epochs", "owner_lockout_runs", "owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts", "owner_lockout_login_evidence", "owner_lockout_qualifications"} <= lifecycle_tables
assert "revoked_at" in {row[1] for row in db.execute("PRAGMA table_info(authentication_grants)")}
assert "authority_retired_at" in {row[1] for row in db.execute("PRAGMA table_info(action_proposals)")}
assert "authority_retired_at" in prepared_columns
assert db.execute("SELECT COUNT(*) FROM owner_lockout_runs").fetchone() == (0,)
assert db.execute("SELECT COUNT(*) FROM owner_lockout_qualifications").fetchone() == (0,)
```

Keep the 0024 packaged-file assertion and all search 0025 schema assertions. These source strings are checked by
`test_package_smoke`; no Make/build/install execution is part of this plan.

## Aggregate run and strict authenticated row loader

Append this implementation to `owner_lockout_records.py`. It supplies the actual
`OwnerLockoutRun`/view imported by ports; phase authentication is not treated as
cross-phase linkage. The new authenticator method returns the existing configured
private commitment type and uses the same fixed parameter domain as action
bindings. No production key material is defaulted.

```python
from dataclasses import dataclass
from tuntun_contracts.base import canonical_bytes

RunState = Literal[
    "reserved", "candidate_verified", "factors_consumed", "replacement_committed",
    "replacement_login_verified", "cancelled", "expired", "invalidated",
]
_RUN_COLUMNS = tuple((
    "id,idempotency_key,installation_epoch_id,household_id,owner_subject_id,"
    "owner_generation,profile_version,subject_authority_generation,"
    "recovery_generation_before,recovery_generation_after,browser_proof_key_sha256,"
    "reserved_credential_id,registration_challenge_id,reservation_json,candidate_json,"
    "binding_json,recovery_grant_id,factor_evidence_json,replacement_evidence_json,"
    "state,revision,created_at,expires_at,updated_at,closed_at,close_reason,"
    "integrity_key_id,integrity_hmac"
).split(","))


def replacement_parameters(
    reservation: OwnerLockoutReservationV1, candidate: OwnerLockoutCandidateV1
) -> bytes:
    return canonical_mapping_bytes({
        "schema_version": "tuntun.owner-lockout.replace-parameters.v1",
        "reservation": reservation.model_dump(mode="json"),
        "candidate": candidate.model_dump(mode="json"),
    })


class OwnerLockoutRun(StrictRecord):
    reservation: OwnerLockoutReservationV1
    candidate: OwnerLockoutCandidateV1 | None
    binding: ActionBinding | None
    factors: OwnerLockoutFactorEvidenceV1 | None
    replacement: OwnerLockoutReplacementEvidenceV1 | None
    state: RunState
    revision: Positive
    updated_at: UtcText
    closed_at: UtcText | None
    close_reason: Literal["user_cancelled", "deadline_elapsed", "authority_changed", "superseded"] | None

    @property
    def scope(self) -> OwnerLockoutScope:
        values = self.reservation.model_dump(mode="python")
        return OwnerLockoutScope.model_validate(
            {name: values[name] for name in OwnerLockoutScope.model_fields}, strict=True,
        )

    @property
    def run_id(self) -> UUID:
        return UUID(self.reservation.run_id)

    @property
    def recovery_generation_before(self) -> int:
        return self.reservation.recovery_generation_before

    @property
    def recovery_grant_id(self) -> UUID:
        if self.factors is None:
            raise PermissionError("owner_lockout_factors_required")
        return UUID(self.factors.recovery_grant_id)

    @model_validator(mode="after")
    def phase_shape(self):
        candidate, binding, factors, replacement = self.candidate, self.binding, self.factors, self.replacement
        if (candidate is None) != (binding is None) or (factors is not None and candidate is None):
            raise ValueError("owner_lockout_phase_shape_invalid")
        if replacement is not None and factors is None:
            raise ValueError("owner_lockout_phase_shape_invalid")
        closed = self.state in {"cancelled", "expired", "invalidated"}
        if closed != (self.closed_at is not None) or closed != (self.close_reason is not None):
            raise ValueError("owner_lockout_close_shape_invalid")
        if self.updated_at < self.reservation.created_at:
            raise ValueError("owner_lockout_updated_time_invalid")
        if closed:
            reached = 1 + int(candidate is not None) + int(factors is not None)
            if replacement is not None or self.revision != reached + 1 or self.closed_at != self.updated_at:
                raise ValueError("owner_lockout_closed_phase_invalid")
        else:
            expected = {
                "reserved": (1, False, False, False),
                "candidate_verified": (2, True, False, False),
                "factors_consumed": (3, True, True, False),
                "replacement_committed": (4, True, True, True),
                "replacement_login_verified": (5, True, True, True),
            }[self.state]
            actual = (self.revision, candidate is not None, factors is not None, replacement is not None)
            if actual != expected:
                raise ValueError("owner_lockout_state_revision_invalid")
        return self

    def finish_proof_scope(self) -> OwnerLockoutProofScope:
        if self.candidate is None or self.binding is None or self.factors is None:
            raise PermissionError("owner_lockout_factors_required")
        immutable = canonical_mapping_bytes({
            "reservation": self.reservation.model_dump(mode="json"),
            "candidate": self.candidate.model_dump(mode="json"),
            "binding": self.binding.model_dump(mode="json"),
            "factors": self.factors.model_dump(mode="json"),
        })
        return OwnerLockoutProofScope(
            self.run_id,
            hashlib.sha256(b"tuntun.owner-lockout.finish-intent.v1\x00" + immutable).digest(),
            self.reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8"),
        )


def require_pending_finish_time(
    run: OwnerLockoutRun, now: datetime, *, consumed_at: datetime | None = None,
) -> None:
    if run.state != "factors_consumed" or run.candidate is None or run.factors is None:
        raise PermissionError("owner_lockout_factors_required")
    timestamp = utc_storage(now)
    if (
        not run.reservation.created_at <= timestamp < run.reservation.expires_at
        or not run.candidate.verified_at <= timestamp < run.candidate.expires_at
        or not run.factors.consumed_at <= timestamp < run.factors.recovery_grant_expires_at
        or (consumed_at is not None and now < consumed_at)
    ):
        raise PermissionError("owner_lockout_original_deadline_elapsed")


@dataclass(frozen=True, slots=True)
class OwnerLockoutRunView:
    run_id: UUID
    state: RunState
    revision: int
    replacement_credential_id: UUID | None
    retirement_receipt_id: UUID | None


def run_view(run: OwnerLockoutRun) -> OwnerLockoutRunView:
    replacement = run.replacement
    return OwnerLockoutRunView(
        run.run_id, run.state, run.revision,
        None if replacement is None else UUID(replacement.replacement_credential_id),
        None if replacement is None else UUID(replacement.retirement_receipt_id),
    )


def run_columns(run: OwnerLockoutRun) -> dict[str, object]:
    reservation = run.reservation
    return {
        "id": reservation.run_id, "idempotency_key": reservation.idempotency_key,
        "installation_epoch_id": reservation.installation_epoch_id,
        "household_id": reservation.household_id, "owner_subject_id": reservation.owner_subject_id,
        "owner_generation": reservation.owner_generation, "profile_version": reservation.profile_version,
        "subject_authority_generation": reservation.subject_authority_generation,
        "recovery_generation_before": reservation.recovery_generation_before,
        "recovery_generation_after": reservation.recovery_generation_after,
        "browser_proof_key_sha256": bytes.fromhex(reservation.browser_proof_key_sha256),
        "reserved_credential_id": reservation.reserved_credential_id,
        "registration_challenge_id": reservation.registration_challenge_id,
        "reservation_json": reservation.canonical(),
        "candidate_json": None if run.candidate is None else run.candidate.canonical(),
        "binding_json": None if run.binding is None else canonical_bytes(run.binding),
        "recovery_grant_id": None if run.factors is None else run.factors.recovery_grant_id,
        "factor_evidence_json": None if run.factors is None else run.factors.canonical(),
        "replacement_evidence_json": None if run.replacement is None else run.replacement.canonical(),
        "state": run.state, "revision": run.revision,
        "created_at": reservation.created_at, "expires_at": reservation.expires_at,
        "updated_at": run.updated_at, "closed_at": run.closed_at, "close_reason": run.close_reason,
    }


def _require_phase_links(run: OwnerLockoutRun, authenticator: OwnerLockoutRecordAuthenticator) -> None:
    reservation, candidate, binding = run.reservation, run.candidate, run.binding
    if candidate is None:
        return
    if (
        candidate.run_id != reservation.run_id
        or candidate.reservation_commitment != authenticator.commitment(
            "auth.owner-lockout.reservation.v1", reservation.canonical()
        )
        or candidate.rp_id != reservation.rp_id or candidate.origin != reservation.origin
        or candidate.user_handle_b64 != reservation.user_handle_b64
        or candidate.registration_challenge_id != reservation.registration_challenge_id
        or not reservation.created_at <= candidate.verified_at <= run.updated_at
        or not candidate.verified_at < candidate.expires_at <= reservation.expires_at
    ):
        raise PermissionError("owner_lockout_candidate_link_mismatch")
    expected_handle = hashlib.sha256((
        f"{reservation.household_id}:{reservation.owner_subject_id}:"
        f"{reservation.owner_generation}:{reservation.profile_version}"
    ).encode("ascii")).digest()
    if base64.b64decode(reservation.user_handle_b64) != expected_handle:
        raise PermissionError("owner_lockout_user_handle_mismatch")
    if (
        binding is None or binding.action_name != "credential.owner_lockout.replace"
        or binding.resource_type != "credential"
        or binding.resource_id != UUID(reservation.reserved_credential_id)
        or binding.household_id != UUID(reservation.household_id)
        or binding.subject_id != UUID(reservation.owner_subject_id)
        or binding.idempotency_key != UUID(reservation.idempotency_key)
    ):
        raise PermissionError("owner_lockout_binding_link_mismatch")
    expected = authenticator.parameter_commitment(replacement_parameters(reservation, candidate))
    if binding.parameter_commitment != expected:
        raise PermissionError("owner_lockout_candidate_parameter_mismatch")
    commitment = authenticator.commitment("auth.owner-lockout.binding.v1", canonical_bytes(binding))
    factors = run.factors
    if factors is None:
        return
    if (
        factors.run_id != reservation.run_id or factors.binding_commitment != commitment
        or not candidate.verified_at <= factors.consumed_at <= run.updated_at
        or factors.consumed_at >= candidate.expires_at
        or parse_utc_storage(factors.recovery_grant_expires_at)
           > parse_utc_storage(factors.consumed_at) + timedelta(seconds=120)
    ):
        raise PermissionError("owner_lockout_factor_link_mismatch")
    replacement = run.replacement
    if replacement is None:
        return
    if (
        replacement.run_id != reservation.run_id or replacement.binding_commitment != commitment
        or replacement.replacement_credential_id != reservation.reserved_credential_id
        or replacement.replacement_credential_id_sha256 != candidate.credential_id_sha256
        or replacement.replacement_public_key_sha256 != candidate.public_key_sha256
        or replacement.recovery_generation_after != reservation.recovery_generation_after
        or replacement.enrollment_closure_id != reservation.enrollment_closure_id
        or not factors.consumed_at <= replacement.committed_at <= run.updated_at
        or replacement.committed_at >= min(candidate.expires_at, factors.recovery_grant_expires_at)
        or (run.state == "replacement_committed" and replacement.committed_at != run.updated_at)
    ):
        raise PermissionError("owner_lockout_replacement_link_mismatch")


def parse_run_columns(
    row: Mapping[str, object], authenticator: OwnerLockoutRecordAuthenticator
) -> OwnerLockoutRun:
    if set(row) != set(_RUN_COLUMNS):
        raise PermissionError("owner_lockout_run_columns_invalid")
    authenticator.require("auth.owner-lockout.run.v1", row)
    def optional(kind, name, limit):
        return None if row[name] is None else parse_record(kind, row[name], limit)
    binding = None
    if row["binding_json"] is not None:
        raw = row["binding_json"]
        if type(raw) is not bytes or not 1 <= len(raw) <= 8192:
            raise PermissionError("owner_lockout_binding_invalid")
        parse_bounded_json_value(raw, max_bytes=8192, max_depth=4, max_containers=8, max_structure_tokens=128)
        binding = ActionBinding.model_validate_json(raw, strict=True)
        if canonical_bytes(binding) != raw:
            raise PermissionError("owner_lockout_binding_noncanonical")
    run = OwnerLockoutRun(
        reservation=parse_record(OwnerLockoutReservationV1, row["reservation_json"], 32768),
        candidate=optional(OwnerLockoutCandidateV1, "candidate_json", 32768),
        binding=binding,
        factors=optional(OwnerLockoutFactorEvidenceV1, "factor_evidence_json", 16384),
        replacement=optional(OwnerLockoutReplacementEvidenceV1, "replacement_evidence_json", 16384),
        state=row["state"], revision=row["revision"], updated_at=row["updated_at"],
        closed_at=row["closed_at"], close_reason=row["close_reason"],
    )
    expected = run_columns(run)
    for name, value in expected.items():
        observed = row[name]
        if type(observed) is not type(value) or observed != value:
            raise PermissionError("owner_lockout_run_projection_mismatch")
    _require_phase_links(run, authenticator)
    return run
```

`parse_run_columns` does not read the referenced snapshot or receipt; the bound
repository's `load_in_uow` must do both before returning the parsed run, authenticating
their entire SQL projections and matching run/scope/generation/counts/commitments.
For `replacement_login_verified`, it must also authenticate the actual linked
qualification row; parsing that state never manufactures successful qualification.

## Exact admitted provenance projection

Add this pure projection function to the neutral records module. It neither
verifies nor produces installation authority: the deploy adapter calls it only
after authenticating actual signed intent/ready/context and checking actual
original target, enrolled fence, strict SQL closure and active current owner.
The two digest fields summarize authenticated existing source facts; neither
digest substitutes for signed-record verification. No comparison to a new
current-release approval/policy is introduced.

```python
from tuntun_core.services.identity.installation_ownership import OwnershipIntent


def scope_from_authenticated_installation(
    intent: OwnershipIntent,
    *,
    enrollment_closure_id: str,
    household_id: str,
    owner_subject_id: str,
    owner_generation: int,
    profile_version: int,
    subject_authority_generation: int,
    execution_provenance: Literal["installed_intact", "offline_fixture"],
) -> OwnerLockoutScope:
    if type(intent) is not OwnershipIntent:
        raise TypeError("owner_lockout_exact_intent_required")
    source = canonical_mapping_bytes({
        "install_record_id": intent.install_record_id,
        "approval_commitment_sha256": intent.approval_commitment_sha256,
        "source_policy_sha256": intent.source_policy_sha256,
        "consumed_claim_sha256": intent.consumed_claim_sha256,
        "preflight_report_sha256": intent.preflight_report_sha256,
        "candidate_manifest_sha256": intent.candidate_manifest_sha256,
    })
    return OwnerLockoutScope(
        installation_epoch_id=intent.installation_epoch,
        installation_identity_commitment=hashlib.sha256(
            b"tuntun.owner-lockout.installation-identity.v1\x00" + intent.canonical()
        ).hexdigest(),
        database_genesis_id=intent.database_genesis_id,
        enrollment_closure_id=enrollment_closure_id,
        original_setup_request_id=None,
        qualified_source_identity_commitment=hashlib.sha256(
            b"tuntun.owner-lockout.source-identity.v1\x00" + source
        ).hexdigest(),
        execution_provenance=execution_provenance,
        household_id=household_id,
        owner_subject_id=owner_subject_id,
        owner_generation=owner_generation,
        profile_version=profile_version,
        subject_authority_generation=subject_authority_generation,
    )
```

Installed composition assigns `installed_intact`; isolated fixture composition
assigns `offline_fixture` using its separate synthetic target/trust root. This is
a trusted constructor dependency, never a run/browser/CLI field used to choose
trust. Lease validation reconstructs the complete scope and compares object
equality to `run.scope`, including both commitments and provenance. Signed intent
target/key/account/home matching remains the existing `require_intent_binding`
contract. `original_setup_request_id` is exact None in this slice, enforced by
the strict type; real future onboarding request evidence needs its own producer.

Per-kind member projections are canonical HMAC commitments over actual SQL
scalars, using `auth.owner-lockout.member.<kind>.v1` and the row's stable fields.
Locators are UUIDs (`id`, or LAN `admin_session_id`) except loopback proof's
32-byte `token_sha256`, represented as exact lowercase 64-digit hex. Versions
are `credential_version` for canonical credential, `version` for legacy
credential, `session_version` for admin/prepared and
`subject_authority_generation` for an owner proposal; every other kind has NULL
version. Never serialize a bearer token, verifier secret or plaintext factor.
The HMAC commits all selected row values, including private blobs, without storing
their plaintext projection in membership JSON. Routine sign_count/last_used and
DPoP nonce/replay movement are explicitly excluded from stable membership; all
authority key/ID/binding/scope/lifecycle fields remain committed.

Snapshot load compares its complete scope/run/generation to reservation,
`RetirementCounts.from_members(snapshot.members)` to exact frozen intent counts,
and total to SQL `member_count`. Receipt load compares before/after locators and
the authenticated exact snapshot commitment. Aggregate >4096 always denies.

The 4096 member, 1MiB blob, and 65,536 structural-token limits are independent
ceilings, not a promise that every 4096-member receipt is representable. Call
`require_retirement_capacity(snapshot)` before admitting a reservation or consuming
any factor. It reserves six explicit possible run-owned artifact slots (dedicated
challenge, PIN challenge/grant, presence, recovery challenge/grant) and validates
a conservative maximum-width before+after receipt through the actual bounded
parser. It grants no authority to those placeholders. This internal slice's
synthetic run support must call it before recording any synthetic factor evidence;
Task4's real reservation producer must call it before its reservation writer and
before factor consumption is possible. Final load calls it again, then checks the
actual effective set; an improperly issued oversized run cannot complete.
Do not discover known capacity exhaustion only after consuming a real one-use code,
widen the global parser, truncate/paginate retirement, or silently reduce membership.

## Dedicated neutral UoW protocol and expiry-safe reconciliation

Add these imports and protocols to new
`apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py` and add this file
to Task 3's owned files. `IdentityUnitOfWork` alone does not declare WebAuthn or
lockout facades; this explicit extension is the internal committer's actual type.
The protocol intentionally carries its inherited identity repositories because
the existing real local authentication method accepts that source interface.

```python
from __future__ import annotations

from datetime import datetime
from typing import Literal, Protocol, Self
from types import TracebackType
from uuid import UUID

from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_contracts.actions import ActionReceipt
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRun, OwnerLockoutRunView, OwnerLockoutScope,
    RetirementReceipt, RetirementSnapshot, RetirementSelection,
)
from tuntun_core.services.auth.persistence import (
    WebAuthnChallengeRecord, WebAuthnChallengeRepositoryPort, WebAuthnCredentialRepositoryPort,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import TransactionOutcome


class OwnerLockoutClaimsPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None: ...


class OwnerLockoutReceiptsPort(Protocol):
    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt: ...


class OwnerLockoutRepositoryPort(Protocol):
    async def load_in_uow(self, run_id: UUID) -> OwnerLockoutRun: ...
    async def require_current_scope_in_uow(
        self, run: OwnerLockoutRun, *, committed: bool
    ) -> None: ...
    async def require_factors_and_challenge_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> WebAuthnChallengeRecord: ...
    async def snapshot_prior_owner_authority_in_uow(
        self, scope: OwnerLockoutScope, *, run_id: UUID, recovery_generation: int,
    ) -> RetirementSnapshot: ...
    async def require_exact_prior_authority_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> RetirementSelection: ...
    async def require_no_inflight_owner_claims_in_uow(self, scope: OwnerLockoutScope) -> None: ...
    async def retire_prior_owner_authority_in_uow(
        self, run: OwnerLockoutRun, selection: RetirementSelection, *, now: datetime,
        recovery_consumed_at: datetime,
    ) -> RetirementReceipt: ...
    async def advance_recovery_generation_in_uow(
        self, scope: OwnerLockoutScope, *, expected: int
    ) -> None: ...
    async def record_replacement_in_uow(
        self, run: OwnerLockoutRun, receipt: RetirementReceipt,
        audit_event_id: UUID, *, now: datetime
    ) -> OwnerLockoutRunView: ...
    async def require_immediate_postconditions_in_uow(self, run: OwnerLockoutRun) -> None: ...
    async def require_committed_effects_in_uow(self, run: OwnerLockoutRun) -> OwnerLockoutRunView: ...


class OwnerLockoutUnitOfWork(IdentityUnitOfWork, Protocol):
    webauthn_challenges: WebAuthnChallengeRepositoryPort
    webauthn_credentials: WebAuthnCredentialRepositoryPort
    owner_lockout: OwnerLockoutRepositoryPort
    action_execution_claims: OwnerLockoutClaimsPort
    action_receipts: OwnerLockoutReceiptsPort

    @property
    def transaction_outcome(self) -> TransactionOutcome | None: ...

    @property
    def terminal_release_complete(self) -> bool: ...

    async def aclose(self) -> None: ...


class OwnerLockoutUnitOfWorkFactory(Protocol):
    def __call__(self) -> OwnerLockoutUnitOfWork: ...


class ClosedEnrollmentLease(Protocol):
    def __enter__(self) -> Self: ...
    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]: ...
    def bind_original(self, original: OwnerLockoutUnitOfWork) -> None: ...
    async def require_scope_in_uow(
        self, uow: OwnerLockoutUnitOfWork, expected: OwnerLockoutScope,
    ) -> None: ...
    async def close_original(
        self, original: OwnerLockoutUnitOfWork, primary: BaseException | None,
    ) -> BaseException | None: ...


class ClosedEnrollmentAuthority(Protocol):
    def require_uow_factory(self, factory: object) -> None: ...
    def acquire(self) -> ClosedEnrollmentLease: ...
```

Scope validation is `lease.require_scope_in_uow(uow, run.scope)` followed by
`uow.owner_lockout.require_current_scope_in_uow(run, committed=...)`. The neutral
service never inspects lease filesystem fields. Deploy checks signed files and
actual original target; repository checks exact owner/narrow epoch. Both use the
same original writer, and the complete protocol above carries their required
dependencies without `cast` to nonexistent fields.

Add the following complete identity assertion to `LocalAuthenticationService`:

```python
def require_uow_factory(self, factory: object) -> None:
    if factory is not self._uow_factory:
        raise TypeError("owner_lockout_authentication_factory_mismatch")
```

Do not alter `consume_in_uow`'s ordinary assurance contract. The committer calls
the exact assertion at construction; the bound SQL facade is registered on that
same object before any use. Audit append already consumes the caller UoW and
does not start an independent writer.

Separate postcondition methods, because a receipt replay is not a fresh ceremony:

- `require_immediate_postconditions_in_uow`: inside the original final writer,
  validate global selectors have zero old live authority and the new candidate
  is the sole live canonical owner-admin credential, then validate exact retained
  PIN/codes/identity and closure. This is the only method that asserts no new
  sessions/grants exist anywhere in owner scope.
- `require_committed_effects_in_uow`: authenticate run and immutable receipt,
  verify exact membership and row tombstones/versions, candidate public material
  and original insertion time, ownership/source continuity and narrow generation.
  Do not compare now to reservation/candidate/challenge/factor expiry, or require
  a consumed recovery grant to be live. Do not reject truthful new normal-login
  sessions created after replacement; they are absent from the receipt's retired
  membership. Never re-run insertion or retirement from this method.

Retired members' monotonic terminal fields may only remain or advance through
ordinary lifecycle/history completion. Prepared/proposal rows may truthfully move
from external_pending/pending to executed with the same linked exact durable
receipt while retaining retirement marker. That is not a missing retirement
effect. Candidate sign_count/last_used may advance on normal login; those fields
are not frozen canonical public-key identity. Any field needed to prove creation,
original ownership, candidate key/hash, retirement timestamp or authority version
must still match immutable authenticated evidence. Missing/conflicting rows deny;
never repair them or claim rollback.

Unknown-commit service test must cover expiry crossing explicitly. The exact
fixture contract for `lockout_case` is a real temporary SQLCipher installation,
canonical old authority plus authenticated synthetic pending run, mutable fake
clock, `committer`, `run_id`, `proof`, `factory`, and async `canonical_counts()`
returning `(replacement_count,retirement_receipt_count,recovery_generation)`:

```python
async def test_successful_commit_with_lost_response_reconciles_after_ceremony_expiry(
    lockout_case, monkeypatch,
):
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

    original_commit = UnitOfWork.commit
    crossed = False
    def commit_then_lose_response(tx):
        nonlocal crossed
        original_commit(tx)
        if not crossed:
            crossed = True
            lockout_case.clock.advance(121)
            raise RuntimeError("synthetic_lost_commit_response")
    monkeypatch.setattr(UnitOfWork, "commit", commit_then_lose_response)
    result = await asyncio.wait_for(
        lockout_case.committer.finish(lockout_case.run_id, lockout_case.proof), timeout=10,
    )
    assert crossed
    assert result.state == "replacement_committed"
    assert await lockout_case.canonical_counts() == (1, 1, 2)
    # Readback accepts authenticated committed effects, despite expired original
    # factors/challenge. It must not call the pending-factor validator again.
    assert lockout_case.factor_validation_calls == 2  # initial check and exact-selection recheck; never readback
    assert lockout_case.replacement_insert_calls == 1
```

The test monkeypatch wraps a real commit and changes only fake time. Its fixture
installs call counters on actual repository methods without replacing their
behavior. Pending rollback crossing expiry must still deny a second replacement;
the committed branch is not an expiry exception on live factor consumers.
Within original finish, retain the already authenticated proof scope before commit;
same-attempt reconciliation must not reapply current-time proof freshness either.
A separate new caller invocation still supplies a currently valid signed proof to
read the same committed run.

## Complete strict-record and capacity unit regressions

Append to `tests/unit/auth/test_owner_lockout_records.py`, following its complete
proof tests above. These synthetic public bytes test strict records, not actual
attestation success or qualification. No native/runtime service is constructed.

```python
import hashlib
import json

from pydantic import ValidationError
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION, OwnerLockoutScope, OwnerLockoutReservationV1,
    OwnerLockoutCandidateV1, OwnerLockoutReplacementEvidenceV1,
    RetirementCounts, RetirementIntent, RetirementMember, RetirementSnapshot,
    parse_record, require_retirement_capacity,
)
from tuntun_core.services.storage_time import utc_storage


def _strict_scope():
    return OwnerLockoutScope(
        installation_epoch_id=str(UUID(int=100)), installation_identity_commitment="1" * 64,
        database_genesis_id=str(UUID(int=101)), enrollment_closure_id=str(UUID(int=102)),
        original_setup_request_id=None, qualified_source_identity_commitment="2" * 64,
        execution_provenance="offline_fixture", household_id=str(UUID(int=103)),
        owner_subject_id=str(UUID(int=104)), owner_generation=1, profile_version=1,
        subject_authority_generation=1,
    )


def _strict_reservation():
    proof_scope, _, now = _finish_proof_case()
    scope = _strict_scope()
    handle = hashlib.sha256(
        f"{scope.household_id}:{scope.owner_subject_id}:1:1".encode("ascii"),
    ).digest()
    return OwnerLockoutReservationV1(
        **scope.model_dump(), schema_version="tuntun.owner-lockout.reservation.v1",
        run_id=str(proof_scope.run_id), idempotency_key=str(UUID(int=105)),
        recovery_generation_before=1, recovery_generation_after=2,
        browser_proof_public_key_p256_jwk_json=proof_scope.recovery_public_jwk.decode(),
        browser_proof_key_sha256=hashlib.sha256(proof_scope.recovery_public_jwk).hexdigest(),
        reserved_credential_id=str(UUID(int=106)), registration_challenge_id=str(UUID(int=107)),
        rp_id="localhost", origin="http://localhost", capability="owner_admin",
        user_handle_b64=base64.b64encode(handle).decode(),
        retirement_intent=RetirementIntent(
            snapshot_run_id=str(proof_scope.run_id), snapshot_commitment="3" * 64,
            counts=RetirementCounts.from_members(()),
        ), created_at=utc_storage(now), expires_at=utc_storage(now + timedelta(seconds=120)),
    )


def _strict_candidate():
    reservation = _strict_reservation()
    return OwnerLockoutCandidateV1(
        schema_version="tuntun.owner-lockout.candidate.v1", run_id=reservation.run_id,
        reservation_commitment="4" * 64,
        credential_id_bytes_b64=base64.b64encode(b"synthetic-public-id").decode(),
        credential_id_sha256=hashlib.sha256(b"synthetic-public-id").hexdigest(),
        public_key_cose_b64=base64.b64encode(b"shape-only-cose").decode(),
        public_key_sha256=hashlib.sha256(b"shape-only-cose").hexdigest(),
        user_handle_b64=reservation.user_handle_b64, initial_sign_count=0,
        transports=("internal",), aaguid=str(UUID(int=0)), attestation_format="none",
        device_type="single_device", backed_up=False, rp_id=reservation.rp_id,
        origin=reservation.origin, capability="owner_admin", credential_version=1,
        registration_challenge_id=reservation.registration_challenge_id,
        registration_challenge_sha256="5" * 64, attestation_request_commitment="6" * 64,
        verified_at=reservation.created_at, expires_at=reservation.expires_at,
    )


def _strict_replacement():
    reservation, candidate = _strict_reservation(), _strict_candidate()
    return OwnerLockoutReplacementEvidenceV1(
        schema_version="tuntun.owner-lockout.replacement.v1", run_id=reservation.run_id,
        binding_commitment="7" * 64, replacement_credential_id=reservation.reserved_credential_id,
        replacement_credential_id_sha256=candidate.credential_id_sha256,
        replacement_public_key_sha256=candidate.public_key_sha256,
        replacement_credential_version=1, recovery_generation_after=2,
        retirement_receipt_id=str(UUID(int=108)), retirement_receipt_commitment="8" * 64,
        replacement_audit_event_id=str(UUID(int=109)),
        enrollment_closure_id=reservation.enrollment_closure_id, committed_at=reservation.created_at,
    )


@pytest.mark.parametrize("value", [True, 1.0, "1"])
@pytest.mark.parametrize("replacement", [False, True])
def test_exact_credential_version_rejects_equal_but_noninteger_values(value, replacement):
    record = _strict_replacement() if replacement else _strict_candidate()
    field = "replacement_credential_version" if replacement else "credential_version"
    direct = record.model_dump(mode="python")
    direct[field] = value
    with pytest.raises(ValidationError):
        type(record).model_validate(direct, strict=True)
    ingress = record.model_dump(mode="json")
    ingress[field] = value
    with pytest.raises((ValidationError, PermissionError, ValueError)):
        parse_record(type(record), json.dumps(ingress, separators=(",", ":"), sort_keys=True).encode(), 32768)


def test_reservation_rejects_curve_invalid_key_even_with_matching_digest():
    record = _strict_reservation().model_dump()
    zero = base64.urlsafe_b64encode(bytes(32)).rstrip(b"=").decode()
    invalid = canonical_mapping_bytes({"crv": "P-256", "kty": "EC", "x": zero, "y": zero})
    record["browser_proof_public_key_p256_jwk_json"] = invalid.decode()
    record["browser_proof_key_sha256"] = hashlib.sha256(invalid).hexdigest()
    with pytest.raises((ValidationError, ValueError, PermissionError)):
        OwnerLockoutReservationV1.model_validate(record, strict=True)


def test_canonical_generation_limit_is_explicit_without_rewriting_sql_range():
    values = _strict_reservation().model_dump()
    values.update(recovery_generation_before=MAX_GENERATION - 1,
                  recovery_generation_after=MAX_GENERATION)
    supported = OwnerLockoutReservationV1.model_validate(values, strict=True)
    assert parse_record(OwnerLockoutReservationV1, supported.canonical(), 32768) == supported
    values.update(recovery_generation_before=MAX_GENERATION,
                  recovery_generation_after=MAX_GENERATION + 1)
    with pytest.raises(ValidationError):
        OwnerLockoutReservationV1.model_validate(values, strict=True)


def test_frozen_counts_have_exact_keys_aggregate_and_no_nested_mutation():
    counts = RetirementCounts.from_members(())
    with pytest.raises(ValidationError):
        counts.authentication_grants = 1
    values = counts.model_dump()
    with pytest.raises(ValidationError):
        RetirementCounts.model_validate(dict(values, invented=0), strict=True)
    values.pop("authentication_grants")
    with pytest.raises(ValidationError):
        RetirementCounts.model_validate(values, strict=True)
    values = dict(counts.model_dump(), authentication_grants=4096, admin_sessions=1)
    with pytest.raises(ValidationError):
        RetirementCounts.model_validate(values, strict=True)
    values = _strict_scope().model_dump()
    values["original_setup_request_id"] = str(UUID(int=900))
    with pytest.raises(ValidationError):
        OwnerLockoutScope.model_validate(values, strict=True)


def _capacity_snapshot(count):
    return RetirementSnapshot(
        schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
        run_id=str(UUID(int=37)), scope=_strict_scope(), recovery_generation=1,
        members=tuple(RetirementMember(
            kind="webauthn_credentials", locator=str(UUID(int=1000 + index)),
            authority_version=1, projection_commitment="a" * 64,
            immutable_projection_commitment="b" * 64, lifecycle="live",
        ) for index in range(count)), preserved_owner_state_commitment="c" * 64,
    )


def test_largest_supported_receipt_capacity_and_next_set_deny_before_factor_callback():
    # Binary search is finite (at most13 probes), not a retry/polling loop.
    low, high = 0, 4091
    for _ in range(13):
        if high - low <= 1:
            break
        probe = (low + high) // 2
        try:
            require_retirement_capacity(_capacity_snapshot(probe))
        except PermissionError:
            high = probe
        else:
            low = probe
    assert high == low + 1 and 0 < low < 4090
    require_retirement_capacity(_capacity_snapshot(low))
    factors = []
    def reserve_then_consume(snapshot):
        require_retirement_capacity(snapshot)
        factors.append("synthetic-consumed")
    with pytest.raises(PermissionError, match="owner_lockout_retirement_capacity_exceeded"):
        reserve_then_consume(_capacity_snapshot(high))
    assert factors == []
```

Run this exact pure unit module with the already defined bounded wrapper after
ROOT source preflight. The capacity test proves its parser/byte boundary and
ordering only; the full SQL transaction fixture must separately assert no run,
grant, challenge or factor changes when reservation capacity is rejected.

## Exact original replacement-challenge consumer

Create `services/auth/owner_lockout_challenge.py`. The original sealed challenge
binds only the reservation, while the distinct final binding authenticates actual
candidate material. The final consumer checks both; it never rewrites prepare
binding JSON after attestation. Existing private challenge/HMAC helpers are pure
service functions with no SQL/deploy import; reuse their exact domains, rather
than introducing a second incompatible canonical WebAuthn snapshot algorithm.

```python
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, parse_bounded_json_value
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRun, OwnerLockoutRecordAuthenticator
from tuntun_core.services.auth.owner_passkeys import _binding_hmac, _challenge_snapshot_hmac
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage


class OwnerLockoutChallengeVerifier:
    def __init__(self, *, binding_root: bytes, binding_key_id: str) -> None:
        if type(binding_root) is not bytes or len(binding_root) != 32:
            raise ValueError("owner_lockout_challenge_root_required")
        if type(binding_key_id) is not str or not 1 <= len(binding_key_id) <= 128:
            raise ValueError("owner_lockout_challenge_key_id_required")
        self._root, self._key_id = binding_root, binding_key_id

    def require_binding(self, raw: bytes, key_id: str, digest: bytes) -> ActionBinding:
        if type(raw) is not bytes or not 1 <= len(raw) <= 8192:
            raise PermissionError("owner_lockout_challenge_binding_invalid")
        parse_bounded_json_value(raw, max_bytes=8192, max_depth=4, max_containers=8, max_structure_tokens=128)
        binding = ActionBinding.model_validate_json(raw, strict=True)
        if (
            canonical_bytes(binding) != raw or key_id != self._key_id
            or type(digest) is not bytes or len(digest) != 32
            or not hmac.compare_digest(_binding_hmac(self._root, binding), digest)
        ):
            raise PermissionError("owner_lockout_challenge_binding_invalid")
        return binding

    def require_pending(
        self, challenge: WebAuthnChallengeRecord, run: OwnerLockoutRun,
        authenticator: OwnerLockoutRecordAuthenticator, *, now: datetime,
    ) -> None:
        reservation, candidate = run.reservation, run.candidate
        if type(challenge) is not WebAuthnChallengeRecord or candidate is None or run.binding is None:
            raise PermissionError("owner_lockout_exact_challenge_required")
        if (
            challenge.snapshot_hmac_key_id != self._key_id
            or not hmac.compare_digest(_challenge_snapshot_hmac(self._root, challenge), challenge.snapshot_hmac)
        ):
            raise PermissionError("owner_lockout_challenge_snapshot_invalid")
        if (
            challenge.purpose != "owner_recovery"
            or challenge.id != UUID(reservation.registration_challenge_id)
            or challenge.credential_id != UUID(reservation.reserved_credential_id)
            or challenge.household_id != UUID(reservation.household_id)
            or challenge.subject_id != UUID(reservation.owner_subject_id)
            or challenge.idempotency_key != UUID(reservation.idempotency_key)
            or challenge.rp_id != reservation.rp_id or challenge.origin != reservation.origin
            or challenge.capability != "owner_admin" or challenge.access_mode != "loopback"
            or challenge.owner_generation != reservation.owner_generation
            or challenge.profile_version != reservation.profile_version
            or any(value is not None for value in (
                challenge.prepared_mutation_id, challenge.auth_grant_id,
                challenge.admin_session_id, challenge.session_version, challenge.consumed_at,
            ))
            or hashlib.sha256(challenge.challenge_bytes).digest() != challenge.challenge_sha256
            or challenge.challenge_sha256.hex() != candidate.registration_challenge_sha256
            or utc_storage(challenge.issued_at) != reservation.created_at
            or utc_storage(challenge.expires_at) != reservation.expires_at
            or not challenge.issued_at <= now < challenge.expires_at
            or not parse_utc_storage(candidate.verified_at) <= now < parse_utc_storage(candidate.expires_at)
        ):
            raise PermissionError("owner_lockout_challenge_link_mismatch")
        prepare = self.require_binding(
            challenge.binding_json, challenge.binding_hmac_key_id, challenge.binding_hmac,
        )
        expected = run.binding.model_copy(update={
            "action_name": "credential.owner_lockout.prepare",
            "parameter_commitment": authenticator.parameter_commitment(reservation.canonical()),
        })
        if prepare != expected:
            raise PermissionError("owner_lockout_prepare_binding_mismatch")
```

`proposal_id`, `turn_id`, `session_id` and policy version remain exactly the same
canonical reservation-intent context in prepare and final bindings; only action
name and parameter commitment change. These identifiers are not an authenticated
admin session and do not grant one. No action draft, policy approval, route or
public producer is added. Synthetic tests must seal prepare this way; Task4's
real options/attestation producer has the same obligation.

## Authenticated snapshot and receipt row-linkage helpers

Add these pure helpers to `owner_lockout_records.py`. They are part of every
repository load, before a proof scope or effect view is returned. Passing a valid
MAC never bypasses cross-row projection/count checks.

```python
def _require_projection(row: Mapping[str, object], values: Mapping[str, object]) -> None:
    if set(row) != set(values) | {"integrity_key_id", "integrity_hmac"}:
        raise PermissionError("owner_lockout_evidence_columns_invalid")
    for key, expected in values.items():
        actual = row[key]
        if type(actual) is not type(expected) or actual != expected:
            raise PermissionError("owner_lockout_evidence_projection_mismatch")


def parse_snapshot_columns(
    row: Mapping[str, object], run: OwnerLockoutRun, authenticator: OwnerLockoutRecordAuthenticator,
) -> RetirementSnapshot:
    authenticator.require("auth.owner-lockout.retirement-snapshot.v1", row)
    snapshot = parse_record(RetirementSnapshot, row["members_json"], 1048576)
    _require_projection(row, {
        "run_id": snapshot.run_id, "members_json": snapshot.canonical(),
        "member_count": len(snapshot.members),
    })
    intent = run.reservation.retirement_intent
    if (
        snapshot.run_id != str(run.run_id) or snapshot.scope != run.scope
        or snapshot.recovery_generation != run.reservation.recovery_generation_before
        or intent.snapshot_run_id != snapshot.run_id
        or intent.counts != RetirementCounts.from_members(snapshot.members)
        or intent.snapshot_commitment != authenticator.commitment(
            "auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical(),
        )
    ):
        raise PermissionError("owner_lockout_snapshot_link_mismatch")
    require_retirement_capacity(snapshot)
    return snapshot


def parse_receipt_columns(
    row: Mapping[str, object], run: OwnerLockoutRun, snapshot: RetirementSnapshot,
    authenticator: OwnerLockoutRecordAuthenticator,
    *, allowed_run_owned_locators: frozenset[tuple[str, str]],
) -> RetirementReceipt:
    authenticator.require("auth.owner-lockout.retirement-receipt.v1", row)
    receipt = parse_record(RetirementReceipt, row["receipt_json"], 1048576)
    _require_projection(row, {
        "id": receipt.receipt_id, "run_id": receipt.run_id,
        "retired_at": receipt.retired_at, "receipt_json": receipt.canonical(),
    })
    replacement, factors = run.replacement, run.factors
    if replacement is None or factors is None:
        raise PermissionError("owner_lockout_receipt_without_replacement")
    if (
        receipt.run_id != str(run.run_id)
        or receipt.receipt_id != replacement.retirement_receipt_id
        or receipt.retired_at != replacement.committed_at
        or receipt.recovery_generation_before != run.reservation.recovery_generation_before
        or receipt.recovery_generation_after != run.reservation.recovery_generation_after
        or receipt.snapshot_commitment != run.reservation.retirement_intent.snapshot_commitment
        or receipt.consumed_recovery_grant_id != factors.recovery_grant_id
        or receipt.consumed_recovery_challenge_id != run.reservation.registration_challenge_id
        or receipt.preserved_owner_state_commitment != snapshot.preserved_owner_state_commitment
        or replacement.retirement_receipt_commitment != authenticator.commitment(
            "auth.owner-lockout.retirement-receipt.v1", receipt.canonical(),
        )
    ):
        raise PermissionError("owner_lockout_receipt_link_mismatch")
    frozen = {(member.kind, member.locator): member for member in snapshot.members}
    before = {(member.kind, member.locator): member for member in receipt.before}
    if (
        len(allowed_run_owned_locators) != 6
        or frozen.keys() & allowed_run_owned_locators
        or before.keys() != frozen.keys() | allowed_run_owned_locators
    ):
        raise PermissionError("owner_lockout_receipt_membership_mismatch")
    for locator, member in frozen.items():
        if before[locator] != member:
            raise PermissionError("owner_lockout_receipt_prior_member_changed")
    for prior, after in zip(receipt.before, receipt.after, strict=True):
        if prior.immutable_projection_commitment != after.immutable_projection_commitment:
            raise PermissionError("owner_lockout_retirement_changed_immutable_authority")
        expected_version = prior.authority_version
        if prior.kind in {"webauthn_credentials", "admin_sessions"}:
            if expected_version is None or expected_version >= MAX_GENERATION:
                raise PermissionError("owner_lockout_authority_version_overflow")
            expected_version += 1
        if after.authority_version != expected_version:
            raise PermissionError("owner_lockout_retirement_version_mismatch")
        expected_state = {
            "webauthn_credentials": "retired", "auth_credentials": "retired",
            "admin_sessions": "retired", "loopback_session_proofs": "retired",
            "lan_admin_sessions": "retired", "webauthn_challenges": "consumed",
            "authentication_grants": "retired", "local_presence_receipts": "consumed",
            "authentication_challenges": "denied" if prior.lifecycle == "open" else prior.lifecycle,
            "prepared_mutations": prior.lifecycle, "action_proposals": prior.lifecycle,
        }[prior.kind]
        if after.lifecycle != expected_state:
            raise PermissionError("owner_lockout_retirement_lifecycle_mismatch")
    return receipt
```

The allowed delta set is not taken from caller JSON. The bound repository derives
it from the exact authenticated run factor IDs plus the actual PIN-grant row's
challenge ID after verifying that grant's stored binding HMAC and exact final
binding; it requires actual matching challenge/credential/presence/audit rows.
Its six possible keys are the reservation's canonical challenge, PIN challenge,
PIN grant, factor presence receipt, recovery authentication challenge and recovery
grant. Before signing a receipt, pending validation proves each allowed changed
member's exact pre-factor→post-factor transition. The helpers above recheck graph
integrity on later readback; they do not authorize an otherwise unsupported delta.

The terminal-state loader uses these additional pure helpers in the records
module. They authenticate historical evidence only; they do not create login
evidence or a qualification, and do not require a historical session to remain
live. The future DPoP writer remains the only permitted positive producer.

```python
def parse_qualification_columns(
    row: Mapping[str, object], login_row: Mapping[str, object], run: OwnerLockoutRun,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutQualificationV1:
    if run.state != "replacement_login_verified" or run.replacement is None or run.factors is None:
        raise PermissionError("owner_lockout_qualification_state_mismatch")
    authenticator.require("auth.owner-lockout.qualification.v1", row)
    qualification = parse_record(OwnerLockoutQualificationV1, row["receipt_json"], 32768)
    _require_projection(row, {
        "id": qualification.receipt_id, "run_id": qualification.run_id,
        "installation_epoch_id": qualification.installation_epoch_id,
        "household_id": qualification.household_id, "owner_subject_id": qualification.owner_subject_id,
        "recovery_generation": qualification.recovery_generation,
        "replacement_credential_id": qualification.replacement_credential_id,
        "login_challenge_id": qualification.login_challenge_id,
        "login_admin_session_id": qualification.login_admin_session_id,
        "qualified_at": qualification.qualified_at, "receipt_json": qualification.canonical(),
    })
    actual_scope = OwnerLockoutScope.model_validate({
        key: getattr(qualification, key) for key in OwnerLockoutScope.model_fields
    }, strict=True)
    replacement = run.replacement
    if (
        actual_scope != run.scope or qualification.run_id != str(run.run_id)
        or qualification.recovery_generation != replacement.recovery_generation_after
        or qualification.replacement_credential_id != replacement.replacement_credential_id
        or qualification.replacement_credential_id_sha256 != replacement.replacement_credential_id_sha256
        or qualification.replacement_public_key_sha256 != replacement.replacement_public_key_sha256
        or qualification.recovery_proof_key_sha256 != run.reservation.browser_proof_key_sha256
        or qualification.rp_id != run.reservation.rp_id or qualification.origin != run.reservation.origin
        or qualification.binding_commitment != replacement.binding_commitment
        or qualification.retirement_receipt_id != replacement.retirement_receipt_id
        or qualification.retirement_receipt_commitment != replacement.retirement_receipt_commitment
        or qualification.factor_evidence_commitment != authenticator.commitment("auth.owner-lockout.factors.v1", run.factors.canonical())
        or qualification.replacement_evidence_commitment != authenticator.commitment("auth.owner-lockout.replacement.v1", replacement.canonical())
        or qualification.qualified_at != run.updated_at
        or qualification.qualified_at < replacement.committed_at
    ):
        raise PermissionError("owner_lockout_qualification_link_mismatch")
    authenticator.require("auth.owner-lockout.login-evidence.v1", login_row)
    login = parse_record(OwnerLockoutLoginEvidenceV1, login_row["evidence_json"], 16384)
    _require_projection(login_row, {
        "admin_session_id": login.admin_session_id, "run_id": login.run_id,
        "login_challenge_id": login.login_challenge_id,
        "session_proof_key_sha256": bytes.fromhex(login.session_proof_key_sha256),
        "authenticated_at": login.authenticated_at, "evidence_json": login.canonical(),
    })
    if (
        login.run_id != qualification.run_id or login.admin_session_id != qualification.login_admin_session_id
        or login.login_challenge_id != qualification.login_challenge_id
        or login.replacement_credential_id != qualification.replacement_credential_id
        or login.replacement_credential_id_sha256 != qualification.replacement_credential_id_sha256
        or login.replacement_credential_version != qualification.replacement_credential_version
        or login.recovery_generation != qualification.recovery_generation
        or login.session_proof_key_sha256 != qualification.login_proof_key_sha256
        or login.run_replacement_evidence_commitment != qualification.replacement_evidence_commitment
        or not replacement.committed_at <= login.authenticated_at <= qualification.qualified_at
    ):
        raise PermissionError("owner_lockout_login_evidence_link_mismatch")
    return qualification
```

## Concrete closed-enrollment lease and canonical epoch initialization

Add this complete SQL-side owner observation and initialization code to
`owner_lockout_repositories.py`. Return only an immutable scalar tuple across the
worker boundary. The exact target/closure check is separate from current epoch,
so a committed readback never tries to reinitialize it.

```python
from pathlib import Path
from uuid import UUID

from tuntun_core.adapters.sqlcipher.installation_ownership import ownership_row_in_tx
from tuntun_core.adapters.sqlcipher.restore_ownership import _require_restore_database_in_tx
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutScope
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


def current_owner_projection_in_tx(
    tx: UnitOfWorkProtocol, household_id: str, subject_id: str,
) -> tuple[int, int, int]:
    rows = tx.exec_driver_sql(
        "SELECT owner.owner_generation,subject.version,subject.authority_generation,"
        "subject.active,subject.revoked_at,subject.profile_class "
        "FROM current_owner_authority AS owner JOIN subjects AS subject "
        "ON subject.id=owner.subject_id AND subject.household_id=owner.household_id "
        "WHERE owner.household_id=? AND owner.subject_id=? LIMIT 2",
        (household_id, subject_id),
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_current_owner_required")
    generation, version, authority, active, revoked, profile_class = tuple(rows[0])
    if (
        any(type(value) is not int or not 1 <= value <= 9223372036854775807
            for value in (generation, version, authority))
        or type(active) is not int or active != 1 or revoked is not None
        or type(profile_class) is not str or profile_class != "owner"
    ):
        raise PermissionError("owner_lockout_current_owner_required")
    return generation, version, authority


def initialize_owner_recovery_epoch_in_tx(
    tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID,
) -> None:
    if type(household_id) is not UUID or type(subject_id) is not UUID:
        raise TypeError("owner_lockout_exact_identity_required")
    current_owner_projection_in_tx(tx, str(household_id), str(subject_id))
    tx.exec_driver_sql(
        "INSERT INTO owner_admin_recovery_epochs "
        "(household_id,owner_subject_id,owner_admin_recovery_generation) VALUES (?,?,1) "
        "ON CONFLICT(household_id,owner_subject_id) DO NOTHING",
        (str(household_id), str(subject_id)),
    )
    row = tx.exec_driver_sql(
        "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
        "WHERE household_id=? AND owner_subject_id=?",
        (str(household_id), str(subject_id)),
    ).fetchone()
    if row is None or type(row[0]) is not int or not 1 <= row[0] <= 9223372036854775807:
        raise PermissionError("owner_lockout_epoch_invalid")


def closed_owner_projection_in_tx(
    tx: UnitOfWorkProtocol, database: Path, intent_json: bytes,
    intent_digest: str, closure_id: str, expected: OwnerLockoutScope,
) -> tuple[int, int, int]:
    _require_restore_database_in_tx(tx, database=database)
    row = ownership_row_in_tx(tx)
    if (
        row["state"] != "closed_enrolled"
        or row["scope_json"] != intent_json.decode("utf-8")
        or row["scope_sha256"] != intent_digest or row["closure_id"] != closure_id
        or row["household_id"] != expected.household_id
        or row["subject_id"] != expected.owner_subject_id
    ):
        raise PermissionError("owner_lockout_closed_scope_mismatch")
    return current_owner_projection_in_tx(tx, expected.household_id, expected.owner_subject_id)
```

In existing `_insert_webauthn_credential`, immediately after its owner-admin
`close_ownership_in_tx(...)` result has been required true, add:

```python
initialize_owner_recovery_epoch_in_tx(tx, record.household_id, record.subject_id)
```

Import that helper from the new adapter module. That module must not import
`owner_auth_repositories`; use the existing bound challenge/credential ports for
those reads. This prevents a facade-registration cycle. Non-owner-admin insert
paths do not initialize an epoch. The initialization remains in the same original
writer as canonical admission and closure.

The remainder of `deploy/owner_lockout_scope.py`, following the signed reader
already specified in Task3, is:

```python
from __future__ import annotations

from types import TracebackType
from typing import Literal

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.native_terminal import preserve
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import closed_owner_projection_in_tx
from tuntun_core.deploy.installation_ownership import _PositiveLease, installed_ownership_context
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import LockedOwnershipStore
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutScope, scope_from_authenticated_installation,
)


class _ClosedEnrollmentLease(_PositiveLease):
    def __init__(
        self, layout: ReleaseLayout, factory: AsyncUnitOfWorkFactory,
        provenance: Literal["installed_intact", "offline_fixture"],
    ) -> None:
        super().__init__(layout.database)
        self._layout = layout
        self._factory = factory
        self._provenance = provenance
        self._store: LockedOwnershipStore | None = None
        self._original: AsyncUnitOfWork | None = None

    def __enter__(self):
        self._store = super().__enter__()
        return self

    def __exit__(self, kind, error, traceback):
        try:
            return super().__exit__(kind, error, traceback)
        except BaseException as cleanup:
            if error is None:
                raise
            preserve(error, cleanup)
            raise error.with_traceback(error.__traceback__)

    def bind_original(self, original: AsyncUnitOfWork) -> None:
        if type(original) is not AsyncUnitOfWork:
            raise TypeError("owner_lockout_exact_original_required")
        if self._original is not None and not self._original.terminal_release_complete:
            raise RuntimeError("owner_lockout_original_cleanup_incomplete")
        if self._denied or self._store is None or self._factory.terminal_cleanup_quarantined:
            raise RuntimeError("owner_lockout_lease_unavailable")
        self._original = original

    async def require_scope_in_uow(
        self, uow: AsyncUnitOfWork, expected: OwnerLockoutScope,
    ) -> None:
        if uow is not self._original or self._store is None or self._denied:
            raise PermissionError("owner_lockout_original_scope_required")
        # Native account/key context is resolved on caller side, never inside SQL.
        context = installed_ownership_context(self._layout)
        intent, fence = read_closed_enrollment_records_locked(self._store, context)
        generations = await uow.run_sync(lambda tx: closed_owner_projection_in_tx(
            tx, self._layout.database, intent.canonical(), intent.digest(),
            fence.first_operation_id, expected,
        ))
        actual = scope_from_authenticated_installation(
            intent, enrollment_closure_id=fence.first_operation_id,
            household_id=expected.household_id, owner_subject_id=expected.owner_subject_id,
            owner_generation=generations[0], profile_version=generations[1],
            subject_authority_generation=generations[2], execution_provenance=self._provenance,
        )
        if actual != expected:
            raise PermissionError("owner_lockout_complete_scope_mismatch")

    async def close_original(
        self, original: AsyncUnitOfWork, primary: BaseException | None,
    ) -> BaseException | None:
        if original is not self._original:
            raise RuntimeError("owner_lockout_original_custody_mismatch")
        for _ in range(3):
            if original.terminal_release_complete:
                break
            try:
                await original.aclose()
            except BaseException as error:
                primary = preserve(primary, error)
        if not original.terminal_release_complete:
            # Strong ownership precedes validators/diagnostics and never releases
            # the registered _PositiveLease's filesystem lock on failure.
            self._denied = True
            self._factory._terminal_quarantine_original = original
            if primary is None:
                primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
            try:
                self._factory.quarantine_original_uow(original)
            except BaseException as error:
                primary = preserve(primary, error)
        return primary


class ClosedEnrollmentAuthority:
    def __init__(
        self, layout: ReleaseLayout, factory: AsyncUnitOfWorkFactory, *,
        execution_provenance: Literal["installed_intact", "offline_fixture"],
    ) -> None:
        if type(factory) is not AsyncUnitOfWorkFactory or type(layout) is not ReleaseLayout:
            raise TypeError("owner_lockout_exact_composition_required")
        if execution_provenance not in {"installed_intact", "offline_fixture"}:
            raise ValueError("owner_lockout_provenance_invalid")
        self._layout, self._factory, self._provenance = layout, factory, execution_provenance

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_scope_factory_mismatch")

    def acquire(self) -> _ClosedEnrollmentLease:
        if self._factory.terminal_cleanup_quarantined:
            raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
        return _ClosedEnrollmentLease(self._layout, self._factory, self._provenance)
```

Delegate lease release to the existing `_PositiveLease.__exit__`; the thin wrapper
only preserves a preexisting primary if lock cleanup raises. Do not add a positive
publication or a fence-reconciliation call. Original native release must complete
before this lease releases its lock. `offline_fixture` is a trusted test
composition choice, not accepted from a persisted run or proof payload.

## Concrete retirement selectors and member commitments

Add this code to `owner_lockout_repositories.py`. Table/column fragments are a
closed source-owned inventory; values are always bound parameters. Selecting by
owner subject before household comparison intentionally exposes corrupt cross-
household references instead of silently omitting them from retirement.

```python
from collections.abc import Mapping

from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.auth.local import _recovery_grant_binding_from_blob
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION, OwnerLockoutRecordAuthenticator, RetirementMember,
    authenticated_projection,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage


_MEMBER_SPEC = {
    "webauthn_credentials": ("id", "credential_version", frozenset({"sign_count", "last_used_at"}),
                              frozenset({"revoked_at", "credential_version"})),
    "auth_credentials": ("id", "version", frozenset({"failed_attempts", "throttle_until", "last_failed_at"}),
                         frozenset({"active", "revoked_at"})),
    "admin_sessions": ("id", "session_version", frozenset(), frozenset({"revoked_at", "session_version"})),
    "loopback_session_proofs": ("token_sha256", None, frozenset({"current_nonce_sha256", "nonce_issued_at"}),
                                frozenset({"revoked_at"})),
    "lan_admin_sessions": ("admin_session_id", None, frozenset(), frozenset({"revoked_at", "revocation_reason"})),
    "webauthn_challenges": ("id", None, frozenset(), frozenset({"consumed_at"})),
    "authentication_challenges": ("id", None, frozenset(), frozenset({"state", "verified_at"})),
    "authentication_grants": ("id", None, frozenset(), frozenset({"consumed_at", "revoked_at"})),
    "local_presence_receipts": ("id", None, frozenset(), frozenset({"consumed_at"})),
    "prepared_mutations": ("id", "session_version", frozenset(),
                           frozenset({"state", "receipt_id", "executed_at", "authority_retired_at"})),
    "action_proposals": ("id", "subject_authority_generation", frozenset(),
                         frozenset({"status", "execution_receipt_id", "authority_retired_at"})),
}

_SELECT_PRIOR = {
    "webauthn_credentials": "SELECT r.* FROM webauthn_credentials r WHERE r.subject_id=:S AND r.capability='owner_admin' AND r.revoked_at IS NULL",
    "auth_credentials": "SELECT r.* FROM auth_credentials r WHERE r.subject_id=:S AND r.factor='passkey' AND r.capability='owner_admin' AND (r.active=1 OR r.revoked_at IS NULL)",
    "admin_sessions": "SELECT r.* FROM admin_sessions r WHERE r.subject_id=:S AND r.revoked_at IS NULL",
    "loopback_session_proofs": "SELECT r.* FROM loopback_session_proofs r JOIN admin_sessions a ON a.id=r.admin_session_id WHERE a.subject_id=:S AND r.revoked_at IS NULL",
    "lan_admin_sessions": "SELECT r.* FROM lan_admin_sessions r JOIN admin_sessions a ON a.id=r.admin_session_id WHERE a.subject_id=:S AND r.revoked_at IS NULL",
    "webauthn_challenges": "SELECT r.* FROM webauthn_challenges r LEFT JOIN admin_sessions a ON a.id=r.admin_session_id WHERE r.consumed_at IS NULL AND ((r.capability='owner_admin' AND (r.subject_id=:S OR (r.household_id=:H AND r.subject_id IS NULL AND r.purpose='login'))) OR a.subject_id=:S)",
    "authentication_challenges": "SELECT r.* FROM authentication_challenges r WHERE r.subject_id=:S AND r.state='open'",
    "authentication_grants": "SELECT r.* FROM authentication_grants r WHERE r.subject_id=:S AND r.revoked_at IS NULL",
    "local_presence_receipts": "SELECT r.* FROM local_presence_receipts r WHERE r.subject_id=:S AND r.consumed_at IS NULL",
    "prepared_mutations": "SELECT r.* FROM prepared_mutations r JOIN admin_sessions a ON a.id=r.admin_session_id WHERE a.subject_id=:S AND r.state IN ('open','external_pending') AND r.authority_retired_at IS NULL",
    "action_proposals": "SELECT r.* FROM action_proposals r WHERE r.status='pending' AND r.authority_retired_at IS NULL AND (r.subject_id=:S OR EXISTS (SELECT 1 FROM admin_sessions a WHERE a.id=r.admin_session_id AND a.subject_id=:S) OR EXISTS (SELECT 1 FROM prepared_mutations p JOIN admin_sessions a ON a.id=p.admin_session_id WHERE p.proposal_id=r.id AND a.subject_id=:S) OR EXISTS (SELECT 1 FROM authentication_grants g WHERE g.subject_id=:S AND COALESCE(json_extract(g.binding_json,'$.proposal_id'),json_extract(g.binding_json,'$.action_binding.proposal_id'))=r.id))",
}


def _scalar_row(row) -> dict[str, object]:
    values = dict(row._mapping)
    for value in values.values():
        if value is not None and type(value) not in {str, int, bytes}:
            raise PermissionError("owner_lockout_sql_scalar_invalid")
    return values


def _pack_row(row: Mapping[str, object]) -> tuple[tuple[str, object], ...]:
    return tuple(sorted(row.items()))


def _canonical_uuid(value: object) -> str:
    if type(value) is not str or len(value) != 36:
        raise PermissionError("owner_lockout_row_uuid_invalid")
    try:
        result = UUID(value)
    except ValueError as error:
        raise PermissionError("owner_lockout_row_uuid_invalid") from error
    if result.int == 0 or str(result) != value:
        raise PermissionError("owner_lockout_row_uuid_invalid")
    return value


def _exact_scope(row: Mapping[str, object], scope: OwnerLockoutScope) -> None:
    if row.get("household_id") != scope.household_id or row.get("subject_id") != scope.owner_subject_id:
        raise PermissionError("owner_lockout_authority_cross_scope")


def _row_by_id_in_tx(tx, table: str, locator: object) -> dict[str, object]:
    if table not in _MEMBER_SPEC:
        raise TypeError("owner_lockout_member_table_invalid")
    column = _MEMBER_SPEC[table][0]
    rows = tx.exec_driver_sql(f"SELECT * FROM {table} WHERE {column}=? LIMIT 2", (locator,)).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_member_missing")
    return _scalar_row(rows[0])


def _require_member_links_in_tx(tx, kind: str, row: Mapping[str, object], scope: OwnerLockoutScope) -> None:
    if "household_id" in row:
        if row["household_id"] != scope.household_id:
            raise PermissionError("owner_lockout_authority_cross_scope")
        subject = row.get("subject_id")
        household_login = (
            kind == "webauthn_challenges" and subject is None
            and row.get("purpose") == "login" and row.get("capability") == "owner_admin"
        )
        if not household_login and subject != scope.owner_subject_id:
            raise PermissionError("owner_lockout_authority_cross_scope")
    session_id = row.get("admin_session_id")
    if session_id is not None:
        _canonical_uuid(session_id)
        _exact_scope(_row_by_id_in_tx(tx, "admin_sessions", session_id), scope)
    if kind == "admin_sessions" and row["auth_grant_id"] is not None:
        _exact_scope(_row_by_id_in_tx(tx, "authentication_grants", row["auth_grant_id"]), scope)
    if kind == "prepared_mutations":
        _exact_scope(_row_by_id_in_tx(tx, "action_proposals", row["proposal_id"]), scope)
        if row["grant_id"] is not None:
            _exact_scope(_row_by_id_in_tx(tx, "authentication_grants", row["grant_id"]), scope)
    if kind == "authentication_grants":
        challenge = _row_by_id_in_tx(tx, "authentication_challenges", row["challenge_id"])
        _exact_scope(challenge, scope)
        if row["assurance_source"] == "recovery":
            binding, _, _, generation = _recovery_grant_binding_from_blob(row["binding_json"])
            matching = canonical_bytes(binding) == challenge["binding_json"] and generation == row["subject_authority_generation"]
        else:
            matching = all(row[name] == challenge[name] for name in ("binding_json", "binding_hmac_key_id", "binding_hmac"))
        if not matching:
            raise PermissionError("owner_lockout_grant_challenge_binding_mismatch")
    if kind in {"loopback_session_proofs", "lan_admin_sessions", "prepared_mutations"} and session_id is None:
        raise PermissionError("owner_lockout_session_link_required")


def _member_lifecycle(kind: str, row: Mapping[str, object]) -> str:
    if kind in {"prepared_mutations", "authentication_challenges"}:
        return row["state"]
    if kind == "action_proposals":
        return row["status"]
    if kind in {"webauthn_challenges", "local_presence_receipts"}:
        return "open" if row["consumed_at"] is None else "consumed"
    if kind == "auth_credentials":
        return "retired" if row["active"] == 0 and row["revoked_at"] is not None else "live"
    return "live" if row["revoked_at"] is None else "retired"


def _member_from_row(
    kind: str, row: Mapping[str, object], authenticator: OwnerLockoutRecordAuthenticator,
) -> RetirementMember:
    locator_column, version_column, volatile, lifecycle_fields = _MEMBER_SPEC[kind]
    value = row[locator_column]
    if kind == "loopback_session_proofs":
        if type(value) is not bytes or len(value) != 32:
            raise PermissionError("owner_lockout_proof_locator_invalid")
        locator = value.hex()
    else:
        locator = _canonical_uuid(value)
    for name, value in row.items():
        if value is not None and name.endswith("_at"):
            if type(value) is not str or len(value) != 27 or utc_storage(parse_utc_storage(value)) != value:
                raise PermissionError("owner_lockout_authority_timestamp_invalid")
    version = None if version_column is None else row[version_column]
    if version is not None and (type(version) is not int or not 1 <= version <= MAX_GENERATION):
        raise PermissionError("owner_lockout_authority_version_invalid")
    stable = {name: value for name, value in row.items() if name not in volatile}
    immutable = {name: value for name, value in stable.items() if name not in lifecycle_fields}
    return RetirementMember(
        kind=kind, locator=locator, authority_version=version,
        projection_commitment=authenticator.commitment(
            f"auth.owner-lockout.member.{kind}.v1", authenticated_projection(stable),
        ), immutable_projection_commitment=authenticator.commitment(
            f"auth.owner-lockout.immutable.{kind}.v1", authenticated_projection(immutable),
        ), lifecycle=_member_lifecycle(kind, row),
    )


def _select_prior_in_tx(tx, scope: OwnerLockoutScope) -> tuple[tuple[str, tuple[tuple[str, object], ...]], ...]:
    packed = []
    for kind in sorted(_SELECT_PRIOR):
        remaining = 4097 - len(packed)
        locator_column = _MEMBER_SPEC[kind][0]
        rows = tx.exec_driver_sql(
            _SELECT_PRIOR[kind] + f" ORDER BY r.{locator_column} LIMIT :N",
            {"H": scope.household_id, "S": scope.owner_subject_id, "N": remaining},
        ).fetchall()
        for raw in rows:
            row = _scalar_row(raw)
            _require_member_links_in_tx(tx, kind, row, scope)
            packed.append((kind, _pack_row(row)))
        if len(packed) > 4096:
            raise PermissionError("owner_lockout_member_limit_exceeded")
    return tuple(packed)


def _preserved_rows_in_tx(tx, scope: OwnerLockoutScope):
    queries = {
        "households": ("SELECT * FROM households WHERE id=? ORDER BY id LIMIT 4097", scope.household_id),
        "subjects": ("SELECT * FROM subjects WHERE household_id=? ORDER BY id LIMIT 4097", scope.household_id),
        "current_owner_authority": ("SELECT * FROM current_owner_authority WHERE household_id=? ORDER BY household_id LIMIT 4097", scope.household_id),
        "auth_credentials": ("SELECT * FROM auth_credentials WHERE subject_id=? AND NOT (factor='passkey' AND capability='owner_admin') ORDER BY id LIMIT 4097", scope.owner_subject_id),
        "webauthn_credentials": ("SELECT * FROM webauthn_credentials WHERE subject_id=? AND capability<>'owner_admin' ORDER BY id LIMIT 4097", scope.owner_subject_id),
    }
    result = []
    for kind, (sql, value) in queries.items():
        rows = tx.exec_driver_sql(sql, (value,)).fetchall()
        if len(rows) > 4096:
            raise PermissionError("owner_lockout_preserved_state_limit_exceeded")
        for raw in rows:
            row = _scalar_row(raw)
            if kind in {"auth_credentials", "webauthn_credentials"}:
                _exact_scope(row, scope)
            result.append((kind, _pack_row(row)))
    return tuple(result)


def _preserved_commitment(packed, authenticator, *, consumed_code=None) -> str:
    # Only invoke consumed_code normalization after actual factor verification.
    # No other retained row may drift between reservation and the final writer.
    values = {}
    normalized = 0
    for index, (kind, items) in enumerate(packed):
        row = dict(items)
        if kind == "auth_credentials":
            for name in ("failed_attempts", "throttle_until", "last_failed_at"):
                row.pop(name, None)  # normal failed PIN/code attempts are not authority changes
            if consumed_code is not None and row["id"] == consumed_code.recovery_code_credential_id:
                if row["active"] != 0 or row["revoked_at"] != consumed_code.consumed_at:
                    raise PermissionError("owner_lockout_consumed_code_transition_invalid")
                row["active"], row["revoked_at"] = 1, None
                normalized += 1
        if kind == "webauthn_credentials":
            row.pop("sign_count")
            row.pop("last_used_at")
        values[f"{index:05d}:{kind}"] = authenticated_projection(row)
    if consumed_code is not None and normalized != 1:
        raise PermissionError("owner_lockout_consumed_code_history_missing")
    return authenticator.commitment(
        "auth.owner-lockout.preserved-state.v1", authenticated_projection(values),
    )


def _retirement_updates(kind: str, row: Mapping[str, object], timestamp: str) -> dict[str, object]:
    if kind == "webauthn_credentials":
        if type(row["credential_version"]) is not int or row["credential_version"] >= MAX_GENERATION:
            raise PermissionError("owner_lockout_authority_version_overflow")
        return {"revoked_at": timestamp, "credential_version": row["credential_version"] + 1}
    if kind == "auth_credentials":
        return {"active": 0, "revoked_at": timestamp}
    if kind == "admin_sessions":
        if type(row["session_version"]) is not int or row["session_version"] >= MAX_GENERATION:
            raise PermissionError("owner_lockout_authority_version_overflow")
        return {"revoked_at": timestamp, "session_version": row["session_version"] + 1}
    if kind == "lan_admin_sessions":
        return {"revoked_at": timestamp, "revocation_reason": "owner_lockout_recovery"}
    if kind in {"loopback_session_proofs", "authentication_grants"}:
        return {"revoked_at": timestamp}
    if kind in {"webauthn_challenges", "local_presence_receipts"}:
        return {} if row["consumed_at"] is not None else {"consumed_at": timestamp}
    if kind == "authentication_challenges":
        # 0004 requires verified_at for every terminal state; do not rewrite
        # the time of a challenge already verified by an actual factor producer.
        return {"state": "denied", "verified_at": timestamp} if row["state"] == "open" else {}
    if kind in {"prepared_mutations", "action_proposals"}:
        return {"authority_retired_at": timestamp}
    raise TypeError("owner_lockout_retirement_kind_invalid")


def _replace_member_in_tx(tx, kind: str, original: Mapping[str, object], updates: Mapping[str, object]):
    if kind not in _MEMBER_SPEC or not set(updates) <= _MEMBER_SPEC[kind][3]:
        raise TypeError("owner_lockout_retirement_columns_invalid")
    if not updates:
        return _pack_row(original)
    columns, compared = tuple(sorted(updates)), tuple(sorted(original))
    # All columns, including blobs and NULLs, take part in the exact row CAS.
    # Identifiers originate only from the closed table inventory and SQL row.
    changed = tx.exec_driver_sql(
        f"UPDATE {kind} SET " + ",".join(f"{name}=?" for name in columns)
        + " WHERE " + " AND ".join(f"{name} IS ?" for name in compared),
        tuple(updates[name] for name in columns) + tuple(original[name] for name in compared),
    ).rowcount
    if changed != 1:
        raise PermissionError("owner_lockout_retirement_member_changed")
    locator = original[_MEMBER_SPEC[kind][0]]
    return _pack_row(_row_by_id_in_tx(tx, kind, locator))
```

`_member_from_row` is called on the caller side after the packed scalar result is
returned. Raw private verifier/ciphertext values enter only existing keyed
commitment computation, not the persisted member JSON or UI/run view. The
immutable hash never alone authorizes drift: exact snapshot comparison remains
the precommit rule, and only the explicit per-kind completed-history checks may
use the second hash after commit.

## Concrete existing-factor evidence verifier

Add this verifier to `owner_lockout_repositories.py`; it is an adapter-side
consumer of existing pure service verification primitives, not a factor producer.
All key-bearing collaborators are explicit. The presence authority is already
constructed from configured test/production key material; this verifier must never
call `from_secret_provider`, console inspection, a signer prompt or human KDF.

```python
import hmac

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.audit.ledger import AuditLedger, compute_chain_values
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.local_presence import (
    LocalPresenceKeychainAuthority, LocalPresenceReceipt, _payload_for_receipt,
)
from tuntun_core.services.auth.recovery import _recovery_audit_draft


def _audit_row_in_tx(tx, event_id: str):
    rows = tx.exec_driver_sql(
        "SELECT * FROM audit_receipts WHERE json_extract(canonical_body_json,'$.event_id')=? LIMIT 2",
        (event_id,),
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_exact_audit_event_required")
    return _pack_row(_scalar_row(rows[0]))


class OwnerLockoutFactorVerifier:
    def __init__(
        self, authentication: LocalAuthenticationService, presence: LocalPresenceKeychainAuthority,
        audit_chain: AuditLedger, *, audit_root: bytes, audit_key_id: str,
    ) -> None:
        if type(authentication) is not LocalAuthenticationService or type(presence) is not LocalPresenceKeychainAuthority:
            raise TypeError("owner_lockout_exact_factor_verifiers_required")
        if type(audit_chain) is not AuditLedger:
            raise TypeError("owner_lockout_exact_audit_verifier_required")
        commit_private(audit_root, audit_key_id, "auth.recovery.audit.payload", b"constructor-validation")
        self.authentication, self.presence, self.audit_chain = authentication, presence, audit_chain
        self.audit_root, self.audit_key_id = audit_root, audit_key_id

    def require_uow_factory(self, factory: object) -> None:
        self.authentication.require_uow_factory(factory)

    def require_audit(self, row: Mapping[str, object], expected: AuditDraft) -> None:
        if type(row["canonical_body_json"]) is not str:
            raise PermissionError("owner_lockout_audit_shape_invalid")
        raw = row["canonical_body_json"].encode("utf-8")
        if not 1 <= len(raw) <= 16384:
            raise PermissionError("owner_lockout_audit_shape_invalid")
        draft = AuditDraft.model_validate_json(raw, strict=True)
        if canonical_bytes(draft) != raw or draft != expected:
            raise PermissionError("owner_lockout_audit_link_mismatch")
        chain = compute_chain_values(
            row["previous_public_hash_hex"], draft, self.audit_chain.key_id, self.audit_chain.key,
        )
        if (
            row["hmac_key_id"] != self.audit_chain.key_id
            or row["public_hash_hex"] != chain.public_hash_hex
            or row["canonical_body_json"] != chain.canonical_body_json
            or type(row["hmac_b64"]) is not str
            or not hmac.compare_digest(row["hmac_b64"], chain.hmac_b64)
            or row["occurred_at"] != utc_storage(draft.occurred_at)
        ):
            raise PermissionError("owner_lockout_audit_authentication_failed")

    def require_rows(self, run: OwnerLockoutRun, rows: Mapping[str, Mapping[str, object]]) -> None:
        factors, binding = run.factors, run.binding
        if factors is None or binding is None:
            raise PermissionError("owner_lockout_factors_required")
        pin, pin_challenge, pin_credential = rows["pin"], rows["pin_challenge"], rows["pin_credential"]
        code, presence = rows["code"], rows["presence"]
        recovery, recovery_challenge = rows["recovery"], rows["recovery_challenge"]
        for row in (pin, pin_challenge, pin_credential, code, presence, recovery, recovery_challenge):
            _exact_scope(row, run.scope)
        normal_key, normal_digest = self.authentication.binding_hmac_material(binding)
        normal_json = canonical_bytes(binding)
        for row in (pin, pin_challenge, recovery_challenge):
            if (row["binding_json"], row["binding_hmac_key_id"], row["binding_hmac"]) != (normal_json, normal_key, normal_digest):
                raise PermissionError("owner_lockout_factor_binding_mismatch")
        recovery_material = self.authentication.recovery_grant_binding_material(
            binding, owner_generation=run.scope.owner_generation, profile_version=run.scope.profile_version,
            subject_authority_generation=run.scope.subject_authority_generation,
        )
        if (recovery["binding_hmac_key_id"], recovery["binding_json"], recovery["binding_hmac"]) != recovery_material:
            raise PermissionError("owner_lockout_recovery_binding_mismatch")
        if (
            pin["id"] != factors.pin_grant_id or pin["challenge_id"] != pin_challenge["id"]
            or pin["assurance"] != "pin_verified" or pin["assurance_source"] != "pin"
            or pin["consumed_at"] != factors.consumed_at
            or pin["subject_authority_generation"] != run.scope.subject_authority_generation
            or pin_challenge["credential_id"] != factors.pin_credential_id
            or pin_challenge["state"] != "verified" or pin_challenge["factor"] != "pin"
            or pin_challenge["requested_assurance"] != "pin_verified"
            or not run.reservation.created_at <= pin_challenge["verified_at"] <= factors.consumed_at
            or not pin["issued_at"] <= factors.consumed_at < pin["expires_at"]
            or pin_credential["id"] != factors.pin_credential_id
            or pin_credential["factor"] != "pin" or pin_credential["capability"] != "owner_admin"
            or pin_credential["active"] != 1 or pin_credential["revoked_at"] is not None
            or pin_credential["version"] != factors.pin_credential_version
            or pin_credential["authority_generation"] != run.scope.subject_authority_generation
            or code["id"] != factors.recovery_code_credential_id
            or code["factor"] != "recovery" or code["capability"] != "owner_admin"
            or code["active"] != 0 or code["revoked_at"] != factors.consumed_at
            or code["version"] != factors.recovery_code_credential_version
            or code["authority_generation"] != run.scope.subject_authority_generation
            or recovery["id"] != factors.recovery_grant_id
            or recovery["challenge_id"] != factors.recovery_challenge_id
            or recovery["assurance"] != "recovery_verified" or recovery["assurance_source"] != "recovery"
            or recovery["issued_at"] != factors.consumed_at
            or recovery["expires_at"] != factors.recovery_grant_expires_at
            or recovery["subject_authority_generation"] != run.scope.subject_authority_generation
            or recovery_challenge["id"] != factors.recovery_challenge_id
            or recovery_challenge["credential_id"] != factors.recovery_code_credential_id
            or recovery_challenge["factor"] != "recovery" or recovery_challenge["state"] != "verified"
            or recovery_challenge["requested_assurance"] != "recovery_verified"
            or recovery_challenge["issued_at"] != factors.consumed_at
            or recovery_challenge["verified_at"] != factors.consumed_at
            or recovery_challenge["expires_at"] != factors.recovery_grant_expires_at
            or presence["id"] != factors.presence_receipt_id
            or presence["binding_json"] != normal_json or presence["consumed_at"] != factors.consumed_at
            or not presence["issued_at"] <= factors.consumed_at < presence["expires_at"]
        ):
            raise PermissionError("owner_lockout_factor_producer_link_mismatch")
        receipt = LocalPresenceReceipt(
            receipt_id=UUID(factors.presence_receipt_id), household_id=binding.household_id,
            subject_id=binding.subject_id, binding=binding, purpose_id=presence["purpose_id"],
            key_id=presence["key_id"], nonce=presence["nonce"], signature=presence["signature"],
            issued_at=parse_utc_storage(presence["issued_at"]), expires_at=parse_utc_storage(presence["expires_at"]),
        )
        payload = _payload_for_receipt(receipt)
        if payload != presence["payload_json"] or not self.presence.verify(
            key_id=receipt.key_id, purpose_id=receipt.purpose_id, payload_json=payload, signature=receipt.signature,
        ):
            raise PermissionError("owner_lockout_presence_authentication_failed")
        for name, action, reason, correlation, event_id, payload in (
            ("code_audit", "auth.recovery.code_consumed", "recovery_code_consumed", factors.recovery_code_credential_id,
             factors.code_consumed_audit_event_id, {"credential_id": factors.recovery_code_credential_id,
             "credential_version": factors.recovery_code_credential_version, "owner_generation": run.scope.owner_generation,
             "profile_version": run.scope.profile_version}),
            ("grant_audit", "auth.recovery.grant_issued", "recovery_grant_issued", factors.recovery_grant_id,
             factors.grant_issued_audit_event_id, {"challenge_id": factors.recovery_challenge_id,
             "expires_at": factors.recovery_grant_expires_at, "grant_id": factors.recovery_grant_id}),
        ):
            expected = _recovery_audit_draft(
                action, reason, binding, parse_utc_storage(factors.consumed_at),
                audit_root=self.audit_root, audit_key_id=self.audit_key_id, correlation_id=UUID(correlation),
                binding_hmac_key_id=normal_key, binding_hmac=normal_digest, payload=payload,
            ).model_copy(update={"event_id": UUID(event_id)})
            self.require_audit(rows[name], expected)
```

Canonical factor IDs and versions are re-read from actual rows. The immutable run
factor record ties these specific consumption events to the replacement; no time
window or caller-supplied artifact list supplies an exemption. A later implementation
must use `keys.audit_chain`, `keys.audit_payload` and the same configured receipt/
binding material used by the actual recovery services, never synthesize empty keys.

## Concrete authenticated SQL phase operations

The following bound methods belong to the single `SqlOwnerLockoutRepository`
class in `owner_lockout_repositories.py`. The frozen snapshot is read separately
from the exact effective retirement set: a reservation cannot commit its own
sealed challenge into itself. No raw ORM row crosses `run_sync`.

```python
from datetime import datetime
from uuid import uuid4
import base64
import json

from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.identity.installation_ownership import OwnershipIntent
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRun, OwnerLockoutRunView, OwnerLockoutReplacementEvidenceV1,
    OwnerLockoutQualificationV1, parse_record, parse_qualification_columns,
    RetirementReceipt, RetirementSnapshot, RetirementSelection, parse_run_columns, parse_snapshot_columns,
    parse_receipt_columns, run_columns, run_view,
    require_retirement_capacity, require_pending_finish_time,
    scope_from_authenticated_installation,
)


_EVIDENCE_LOOKUPS = frozenset({
    ("owner_lockout_runs", "id"), ("owner_lockout_retirement_snapshots", "run_id"),
    ("owner_lockout_retirement_receipts", "run_id"),
    ("owner_lockout_qualifications", "run_id"),
    ("owner_lockout_login_evidence", "admin_session_id"),
})


def _evidence_row_in_tx(tx, table: str, key: str, value: str):
    if (table, key) not in _EVIDENCE_LOOKUPS:
        raise TypeError("owner_lockout_evidence_lookup_invalid")
    rows = tx.exec_driver_sql(f"SELECT * FROM {table} WHERE {key}=? LIMIT 2", (value,)).fetchall()
    if len(rows) > 1:
        raise PermissionError("owner_lockout_duplicate_evidence")
    return None if not rows else _pack_row(_scalar_row(rows[0]))


def _insert_evidence_in_tx(tx, table: str, values: Mapping[str, object]) -> None:
    allowed = {
        "owner_lockout_retirement_receipts": {
            "id", "run_id", "retired_at", "receipt_json", "integrity_key_id", "integrity_hmac",
        },
    }
    if table not in allowed or set(values) != allowed[table]:
        raise TypeError("owner_lockout_evidence_write_invalid")
    columns = tuple(sorted(values))
    changed = tx.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
        tuple(values[column] for column in columns),
    ).rowcount
    if changed != 1:
        raise RuntimeError("owner_lockout_evidence_write_lost")


class SqlOwnerLockoutRepository:
    def __init__(self, uow, authenticator, challenges, factors) -> None:
        if type(authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_exact_authenticator_required")
        if type(challenges) is not OwnerLockoutChallengeVerifier:
            raise TypeError("owner_lockout_exact_challenge_verifier_required")
        if type(factors) is not OwnerLockoutFactorVerifier:
            raise TypeError("owner_lockout_exact_factor_verifier_required")
        self._uow, self._authenticator, self._challenges = uow, authenticator, challenges
        self._factors = factors

    async def _row(self, table: str, key: str, value: str, *, required: bool = True):
        packed = await self._uow.run_sync(lambda tx: _evidence_row_in_tx(tx, table, key, value))
        if packed is None:
            if required:
                raise PermissionError("owner_lockout_evidence_missing")
            return None
        return dict(packed)

    async def _authority_row(self, kind: str, locator: str):
        value = bytes.fromhex(locator) if kind == "loopback_session_proofs" else locator
        packed = await self._uow.run_sync(lambda tx: _pack_row(_row_by_id_in_tx(tx, kind, value)))
        return dict(packed)

    async def _snapshot(self, run: OwnerLockoutRun) -> RetirementSnapshot:
        row = await self._row("owner_lockout_retirement_snapshots", "run_id", str(run.run_id))
        return parse_snapshot_columns(row, run, self._authenticator)

    async def load_in_uow(self, run_id: UUID) -> OwnerLockoutRun:
        if type(run_id) is not UUID or run_id.int == 0:
            raise TypeError("owner_lockout_exact_run_id_required")
        row = await self._row("owner_lockout_runs", "id", str(run_id))
        run = parse_run_columns(row, self._authenticator)
        snapshot = await self._snapshot(run)
        receipt_row = await self._row("owner_lockout_retirement_receipts", "run_id", str(run_id), required=False)
        if run.replacement is None:
            if receipt_row is not None:
                raise PermissionError("owner_lockout_receipt_without_replacement")
        else:
            if receipt_row is None:
                raise PermissionError("owner_lockout_retirement_receipt_missing")
            parse_receipt_columns(
                receipt_row, run, snapshot, self._authenticator,
                allowed_run_owned_locators=await self._run_owned_locators(run),
            )
        qualified_row = await self._row("owner_lockout_qualifications", "run_id", str(run_id), required=False)
        if run.state == "replacement_login_verified":
            if qualified_row is None:
                raise PermissionError("owner_lockout_qualification_missing")
            self._authenticator.require("auth.owner-lockout.qualification.v1", qualified_row)
            qualified = parse_record(OwnerLockoutQualificationV1, qualified_row["receipt_json"], 32768)
            login_row = await self._row("owner_lockout_login_evidence", "admin_session_id", qualified.login_admin_session_id)
            parse_qualification_columns(qualified_row, login_row, run, self._authenticator)
        elif qualified_row is not None:
            raise PermissionError("owner_lockout_qualification_state_mismatch")
        return run

    async def _run_owned_locators(self, run: OwnerLockoutRun) -> frozenset[tuple[str, str]]:
        factors = run.factors
        if factors is None or run.binding is None:
            return frozenset({("webauthn_challenges", run.reservation.registration_challenge_id)})
        pin = await self._authority_row("authentication_grants", factors.pin_grant_id)
        binding = self._challenges.require_binding(
            pin["binding_json"], pin["binding_hmac_key_id"], pin["binding_hmac"],
        )
        if binding != run.binding or pin["assurance"] != "pin_verified" or pin["assurance_source"] != "pin":
            raise PermissionError("owner_lockout_pin_artifact_binding_mismatch")
        _exact_scope(pin, run.scope)
        pin_challenge = _canonical_uuid(pin["challenge_id"])
        return frozenset({
            ("webauthn_challenges", run.reservation.registration_challenge_id),
            ("authentication_grants", factors.pin_grant_id),
            ("authentication_challenges", pin_challenge),
            ("local_presence_receipts", factors.presence_receipt_id),
            ("authentication_challenges", factors.recovery_challenge_id),
            ("authentication_grants", factors.recovery_grant_id),
        })

    async def _factor_rows(self, run: OwnerLockoutRun):
        if run.factors is None or run.candidate is None:
            raise PermissionError("owner_lockout_factors_required")
        factors = run.factors
        pin = await self._authority_row("authentication_grants", factors.pin_grant_id)
        rows = {"pin": pin}
        for name, kind, locator in (
            ("pin_challenge", "authentication_challenges", _canonical_uuid(pin["challenge_id"])),
            ("pin_credential", "auth_credentials", factors.pin_credential_id),
            ("code", "auth_credentials", factors.recovery_code_credential_id),
            ("presence", "local_presence_receipts", factors.presence_receipt_id),
            ("recovery", "authentication_grants", factors.recovery_grant_id),
            ("recovery_challenge", "authentication_challenges", factors.recovery_challenge_id),
        ):
            rows[name] = await self._authority_row(kind, locator)
        for name, event in (
            ("code_audit", factors.code_consumed_audit_event_id),
            ("grant_audit", factors.grant_issued_audit_event_id),
        ):
            rows[name] = dict(await self._uow.run_sync(lambda tx: _audit_row_in_tx(tx, event)))
        self._factors.require_rows(run, rows)
        # Actual producer linkage, not merely an identifier inside run JSON.
        for name in ("pin", "pin_challenge", "presence", "recovery", "recovery_challenge"):
            issued = rows[name]["issued_at"]
            if type(issued) is not str or not run.candidate.verified_at <= issued <= factors.consumed_at:
                raise PermissionError("owner_lockout_run_artifact_time_mismatch")
        return rows

    async def require_factors_and_challenge_in_uow(self, run: OwnerLockoutRun, *, now: datetime):
        require_pending_finish_time(run, now)
        rows = await self._factor_rows(run)
        if (
            rows["pin"]["revoked_at"] is not None
            or rows["recovery"]["revoked_at"] is not None
            or rows["recovery"]["consumed_at"] is not None
        ):
            raise PermissionError("owner_lockout_factor_authority_retired")
        challenge = await self._uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
            "owner_recovery", bytes.fromhex(run.candidate.registration_challenge_sha256), now=now,
        )
        self._challenges.require_pending(challenge, run, self._authenticator, now=now)
        collisions = await self._uow.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT id FROM webauthn_credentials WHERE id=? OR credential_id_sha256=? "
            "OR credential_id_bytes=? OR public_key_cose=? LIMIT 2",
            (run.reservation.reserved_credential_id, bytes.fromhex(run.candidate.credential_id_sha256),
             base64.b64decode(run.candidate.credential_id_bytes_b64), base64.b64decode(run.candidate.public_key_cose_b64)),
        ).fetchall()))
        if collisions:
            raise PermissionError("owner_lockout_replacement_credential_collision")
        return challenge

    async def _preserved(self, scope: OwnerLockoutScope, *, factors=None) -> str:
        packed = await self._uow.run_sync(lambda tx: _preserved_rows_in_tx(tx, scope))
        return _preserved_commitment(packed, self._authenticator, consumed_code=factors)

    async def snapshot_prior_owner_authority_in_uow(
        self, scope: OwnerLockoutScope, *, run_id: UUID, recovery_generation: int,
    ) -> RetirementSnapshot:
        if type(scope) is not OwnerLockoutScope or type(run_id) is not UUID or run_id.int == 0:
            raise TypeError("owner_lockout_snapshot_scope_required")
        if type(recovery_generation) is not int or not 1 <= recovery_generation < MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")
        observed = await self._uow.run_sync(lambda tx: current_owner_projection_in_tx(
            tx, scope.household_id, scope.owner_subject_id,
        ))
        if observed != (scope.owner_generation, scope.profile_version, scope.subject_authority_generation):
            raise PermissionError("owner_lockout_current_scope_changed")
        epoch = await self._uow.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
            "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
            (scope.household_id, scope.owner_subject_id),
        ).scalars().all()))
        if len(epoch) != 1 or type(epoch[0]) is not int or epoch[0] != recovery_generation:
            raise PermissionError("owner_lockout_recovery_generation_changed")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, scope))
        members = tuple(sorted(
            (_member_from_row(kind, dict(items), self._authenticator) for kind, items in packed),
            key=lambda member: (member.kind, member.locator),
        ))
        snapshot = RetirementSnapshot(
            schema_version="tuntun.owner-lockout.retirement-snapshot.v1", run_id=str(run_id),
            scope=scope, recovery_generation=recovery_generation, members=members,
            preserved_owner_state_commitment=await self._preserved(scope),
        )
        require_retirement_capacity(snapshot)
        return snapshot

    async def require_exact_prior_authority_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime,
    ) -> RetirementSelection:
        # Repeat actual producer checks rather than trusting call order.
        await self.require_factors_and_challenge_in_uow(run, now=now)
        snapshot = await self._snapshot(run)
        owned = await self._run_owned_locators(run)
        frozen = {(member.kind, member.locator): member for member in snapshot.members}
        if len(owned) != 6 or owned & frozen.keys():
            raise PermissionError("owner_lockout_run_artifact_collision")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
        live = {}
        for kind, items in packed:
            member = _member_from_row(kind, dict(items), self._authenticator)
            live[(kind, member.locator)] = member
        observed_prior = {key: member for key, member in live.items() if key not in owned}
        if observed_prior != frozen:
            raise PermissionError("owner_lockout_prior_authority_changed")
        if await self._preserved(run.scope, factors=run.factors) != snapshot.preserved_owner_state_commitment:
            raise PermissionError("owner_lockout_preserved_authority_changed")
        effective = dict(frozen)
        for kind, locator in sorted(owned):
            row = await self._authority_row(kind, locator)
            await self._uow.run_sync(lambda tx: _require_member_links_in_tx(tx, kind, row, run.scope))
            effective[(kind, locator)] = _member_from_row(kind, row, self._authenticator)
        return RetirementSelection(snapshot=snapshot, before=tuple(effective[key] for key in sorted(effective)))

    async def retire_prior_owner_authority_in_uow(
        self, run: OwnerLockoutRun, selection: RetirementSelection, *, now: datetime,
        recovery_consumed_at: datetime,
    ) -> RetirementReceipt:
        require_pending_finish_time(run, now, consumed_at=recovery_consumed_at)
        snapshot = await self._snapshot(run)
        if type(selection) is not RetirementSelection or selection.snapshot != snapshot:
            raise PermissionError("owner_lockout_retirement_selection_mismatch")
        owned = await self._run_owned_locators(run)
        frozen = {(item.kind, item.locator) for item in snapshot.members}
        effective = {(item.kind, item.locator) for item in selection.before}
        if len(owned) != 6 or frozen & owned or effective != frozen | owned:
            raise PermissionError("owner_lockout_retirement_selection_mismatch")
        timestamp, grant_consumed = utc_storage(now), utc_storage(recovery_consumed_at)
        after = []
        for before in selection.before:
            row = await self._authority_row(before.kind, before.locator)
            compared = dict(row)
            if (before.kind, before.locator) == ("webauthn_challenges", run.reservation.registration_challenge_id):
                if row["consumed_at"] != timestamp:
                    raise PermissionError("owner_lockout_challenge_consumption_mismatch")
                compared["consumed_at"] = None
            if (before.kind, before.locator) == ("authentication_grants", run.factors.recovery_grant_id):
                if row["consumed_at"] != grant_consumed:
                    raise PermissionError("owner_lockout_grant_consumption_mismatch")
                compared["consumed_at"] = None
            if _member_from_row(before.kind, compared, self._authenticator) != before:
                raise PermissionError("owner_lockout_retirement_member_changed")
            updates = _retirement_updates(before.kind, row, timestamp)
            packed = await self._uow.run_sync(lambda tx: _replace_member_in_tx(tx, before.kind, row, updates))
            actual = dict(packed)
            if actual != {**row, **updates}:
                raise PermissionError("owner_lockout_retirement_effect_mismatch")
            after.append(_member_from_row(before.kind, actual, self._authenticator))
        if await self._preserved(run.scope, factors=run.factors) != snapshot.preserved_owner_state_commitment:
            raise PermissionError("owner_lockout_preserved_authority_changed")
        receipt = RetirementReceipt(
            schema_version="tuntun.owner-lockout.retirement-receipt.v1", receipt_id=str(uuid4()),
            run_id=str(run.run_id), snapshot_commitment=run.reservation.retirement_intent.snapshot_commitment,
            recovery_generation_before=run.reservation.recovery_generation_before,
            recovery_generation_after=run.reservation.recovery_generation_after,
            retired_at=timestamp, before=selection.before, after=tuple(after),
            consumed_recovery_grant_id=run.factors.recovery_grant_id,
            consumed_recovery_challenge_id=run.reservation.registration_challenge_id,
            preserved_owner_state_commitment=snapshot.preserved_owner_state_commitment,
        )
        parse_record(RetirementReceipt, receipt.canonical(), 1048576)
        values = {"id": receipt.receipt_id, "run_id": receipt.run_id,
                  "retired_at": receipt.retired_at, "receipt_json": receipt.canonical()}
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.retirement-receipt.v1", values,
        )
        await self._uow.run_sync(lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_retirement_receipts", values))
        return receipt

    async def require_current_scope_in_uow(self, run: OwnerLockoutRun, *, committed: bool) -> None:
        expected = (run.scope.owner_generation, run.scope.profile_version, run.scope.subject_authority_generation)
        observed = await self._uow.run_sync(lambda tx: current_owner_projection_in_tx(
            tx, run.scope.household_id, run.scope.owner_subject_id,
        ))
        if observed != expected:
            raise PermissionError("owner_lockout_current_scope_changed")
        epoch = await self._uow.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
            "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
            (run.scope.household_id, run.scope.owner_subject_id),
        ).scalars().all()))
        required = run.reservation.recovery_generation_after if committed else run.reservation.recovery_generation_before
        if len(epoch) != 1 or type(epoch[0]) is not int or epoch[0] != required:
            raise PermissionError("owner_lockout_recovery_generation_changed")
        if not committed and required >= MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")

    async def advance_recovery_generation_in_uow(self, scope: OwnerLockoutScope, *, expected: int) -> None:
        if type(expected) is not int or not 1 <= expected < MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")
        changed = await self._uow.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? "
            "WHERE household_id=? AND owner_subject_id=? AND owner_admin_recovery_generation=?",
            (expected + 1, scope.household_id, scope.owner_subject_id, expected),
        ).rowcount)
        if changed != 1:
            raise PermissionError("owner_lockout_recovery_generation_changed")

    async def require_no_inflight_owner_claims_in_uow(self, scope: OwnerLockoutScope) -> None:
        packed = await self._uow.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT c.proposal_id,p.household_id,p.subject_id,g.household_id,g.subject_id "
            "FROM action_execution_claims c LEFT JOIN action_proposals p ON p.id=c.proposal_id "
            "LEFT JOIN authentication_grants g ON g.id=c.grant_id "
            "WHERE p.subject_id=? OR g.subject_id=? ORDER BY c.id LIMIT 4097",
            (scope.owner_subject_id, scope.owner_subject_id),
        ).fetchall()))
        if len(packed) > 4096:
            raise PermissionError("owner_lockout_claim_limit_exceeded")
        for proposal_id, ph, ps, gh, gs in packed:
            if (ph, ps, gh, gs) != (scope.household_id, scope.owner_subject_id) * 2:
                raise PermissionError("owner_lockout_claim_cross_scope")
            claim = await self._uow.action_execution_claims.get_by_proposal(UUID(_canonical_uuid(proposal_id)))
            if claim is None or claim.proposal_id != UUID(proposal_id):
                raise PermissionError("owner_lockout_claim_missing")
            if claim.state in {"sent", "ambiguous"}:
                raise PermissionError("owner_lockout_external_effect_unresolved")
            if claim.state not in {"pending", "succeeded", "cancelled_subject_revoked", "settled_subject_revoked"}:
                raise PermissionError("owner_lockout_claim_state_invalid")

    async def record_replacement_in_uow(
        self, run: OwnerLockoutRun, receipt: RetirementReceipt, audit_event_id: UUID,
        *, now: datetime,
    ) -> OwnerLockoutRunView:
        if run.state != "factors_consumed" or run.candidate is None or run.binding is None:
            raise PermissionError("owner_lockout_factors_required")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        authenticated_old = parse_run_columns(old, self._authenticator)
        if authenticated_old != run:
            raise PermissionError("owner_lockout_run_changed")
        timestamp = utc_storage(now)
        evidence = OwnerLockoutReplacementEvidenceV1(
            schema_version="tuntun.owner-lockout.replacement.v1", run_id=str(run.run_id),
            binding_commitment=self._authenticator.commitment("auth.owner-lockout.binding.v1", canonical_bytes(run.binding)),
            replacement_credential_id=run.reservation.reserved_credential_id,
            replacement_credential_id_sha256=run.candidate.credential_id_sha256,
            replacement_public_key_sha256=run.candidate.public_key_sha256,
            replacement_credential_version=1, recovery_generation_after=run.reservation.recovery_generation_after,
            retirement_receipt_id=receipt.receipt_id,
            retirement_receipt_commitment=self._authenticator.commitment("auth.owner-lockout.retirement-receipt.v1", receipt.canonical()),
            replacement_audit_event_id=str(audit_event_id),
            enrollment_closure_id=run.scope.enrollment_closure_id, committed_at=timestamp,
        )
        updated = OwnerLockoutRun.model_validate({
            **run.model_dump(mode="python"), "replacement": evidence,
            "state": "replacement_committed", "revision": run.revision + 1, "updated_at": timestamp,
        }, strict=True)
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal("auth.owner-lockout.run.v1", values)
        # Validate complete new row shape/linkage before issuing its CAS.
        parse_run_columns(values, self._authenticator)
        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE owner_lockout_runs SET " + ",".join(f"{name}=?" for name in names)
            + " WHERE id=? AND revision=? AND state=? AND integrity_key_id=? AND integrity_hmac=?",
            tuple(values[name] for name in names)
            + (str(run.run_id), run.revision, run.state, old["integrity_key_id"], old["integrity_hmac"]),
        ).rowcount)
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        return run_view(updated)

    async def _require_replacement_credential(self, run: OwnerLockoutRun, *, immediate: bool) -> None:
        candidate = run.candidate.canonical_record(run.reservation, parse_utc_storage(run.replacement.committed_at))
        expected = {
            "id": str(candidate.id), "household_id": str(candidate.household_id),
            "subject_id": str(candidate.subject_id), "capability": candidate.capability,
            "credential_id_bytes": candidate.credential_id_bytes, "credential_id_sha256": candidate.credential_id_sha256,
            "public_key_cose": candidate.public_key_cose, "user_handle": candidate.user_handle,
            "sign_count": candidate.sign_count, "transports_json": json.dumps(list(candidate.transports), separators=(",", ":")),
            "rp_id": candidate.rp_id, "origin": candidate.origin, "owner_generation": candidate.owner_generation,
            "profile_version": candidate.profile_version, "credential_version": 1, "aaguid": candidate.aaguid,
            "attestation_format": candidate.attestation_format, "device_type": candidate.device_type,
            "backed_up": 1 if candidate.backed_up else 0, "created_at": utc_storage(candidate.created_at),
            "last_used_at": None, "revoked_at": None,
        }
        row = await self._authority_row("webauthn_credentials", str(candidate.id))
        _member_from_row("webauthn_credentials", row, self._authenticator)  # stored type/time checks
        if immediate:
            matching = row == expected
        else:
            # Historical success survives ordinary later login/counter movement
            # and a genuine later revocation; immutable public material cannot change.
            lifecycle = {"sign_count", "last_used_at", "revoked_at", "credential_version"}
            matching = (
                set(row) == set(expected)
                and all(row[key] == value for key, value in expected.items() if key not in lifecycle)
                and type(row["sign_count"]) is int and candidate.sign_count <= row["sign_count"] <= 4294967295
                and (row["last_used_at"] is None or row["last_used_at"] >= run.replacement.committed_at)
                and (
                    (row["revoked_at"] is None and row["credential_version"] == 1)
                    or (type(row["revoked_at"]) is str and row["revoked_at"] >= run.replacement.committed_at
                        and row["credential_version"] == 2)
                )
            )
        if not matching:
            raise PermissionError("owner_lockout_replacement_credential_effect_mismatch")

    async def _require_completed_history(
        self, run: OwnerLockoutRun, expected: RetirementMember, row: Mapping[str, object],
    ) -> None:
        if expected.kind not in {"prepared_mutations", "action_proposals"}:
            raise PermissionError("owner_lockout_retirement_effect_changed")
        normalized = dict(row)
        if row["authority_retired_at"] != run.replacement.committed_at:
            raise PermissionError("owner_lockout_retirement_marker_changed")
        if expected.kind == "prepared_mutations":
            if expected.lifecycle != "external_pending" or row["state"] != "executed":
                raise PermissionError("owner_lockout_prepared_history_transition_invalid")
            proposal = await self._authority_row("action_proposals", _canonical_uuid(row["proposal_id"]))
            receipt_id = _canonical_uuid(row["receipt_id"])
            normalized.update(state="external_pending", receipt_id=None, executed_at=None)
        else:
            if expected.lifecycle != "pending" or row["status"] != "executed":
                raise PermissionError("owner_lockout_proposal_history_transition_invalid")
            proposal, receipt_id = row, _canonical_uuid(row["execution_receipt_id"])
            normalized.update(status="pending", execution_receipt_id=None)
        if _member_from_row(expected.kind, normalized, self._authenticator) != expected:
            raise PermissionError("owner_lockout_immutable_history_changed")
        _exact_scope(proposal, run.scope)
        proposal_id = UUID(_canonical_uuid(proposal["id"]))
        receipt = await self._uow.action_receipts.get_by_proposal(proposal_id)
        receipt = ActionReceiptValidator().require_exact(
            receipt, proposal_id=proposal_id, household_id=UUID(run.scope.household_id),
            action_name=proposal["action_name"], resource_scope=proposal["resource_scope"],
            resource_id=None if proposal["resource_id"] is None else UUID(_canonical_uuid(proposal["resource_id"])),
            idempotency_key=UUID(_canonical_uuid(proposal["idempotency_key"])),
        )
        if str(receipt.receipt_id) != receipt_id or utc_storage(receipt.occurred_at) > run.replacement.committed_at:
            raise PermissionError("owner_lockout_history_receipt_mismatch")
        claim = await self._uow.action_execution_claims.get_by_proposal(proposal_id)
        if expected.kind == "prepared_mutations":
            if (
                claim is None or claim.state != "succeeded" or claim.receipt_id != receipt.receipt_id
                or str(claim.claim_id) != row["claim_id"] or str(claim.grant_id) != row["grant_id"]
                or claim.provider_name != row["provider_name"] or claim.finished_at is None
                or utc_storage(claim.finished_at) > run.replacement.committed_at
                or row["executed_at"] != utc_storage(receipt.occurred_at)
            ):
                raise PermissionError("owner_lockout_history_claim_mismatch")
        elif claim is not None and (
            claim.state != "succeeded" or claim.receipt_id != receipt.receipt_id
            or claim.finished_at is None or utc_storage(claim.finished_at) > run.replacement.committed_at
        ):
            raise PermissionError("owner_lockout_history_claim_mismatch")

    async def _require_replacement_audit(self, run: OwnerLockoutRun, receipt: RetirementReceipt) -> None:
        body = canonical_mapping_bytes({
            "schema_version": "tuntun.owner-lockout.replacement-audit.v1",
            "run_id": str(run.run_id), "receipt_id": receipt.receipt_id,
            "candidate_id": run.reservation.reserved_credential_id,
            "generation_before": run.reservation.recovery_generation_before,
            "generation_after": run.reservation.recovery_generation_after,
            "retired_member_count": len(receipt.before),
        })
        expected = AuditDraft(
            event_id=UUID(run.replacement.replacement_audit_event_id),
            occurred_at=parse_utc_storage(run.replacement.committed_at),
            actor_pseudonym=f"subject:{run.scope.owner_subject_id}",
            action_code="auth.owner_lockout.replacement_committed", outcome="allow",
            reason_code="owner_lockout_recovery", correlation_id=run.run_id,
            payload_commitment=commit_private(
                self._factors.audit_root, self._factors.audit_key_id, "auth.owner-lockout.audit.v1", body,
            ),
        )
        row = dict(await self._uow.run_sync(lambda tx: _audit_row_in_tx(tx, str(expected.event_id))))
        self._factors.require_audit(row, expected)

    async def _require_effects(self, run: OwnerLockoutRun, *, immediate: bool) -> OwnerLockoutRunView:
        if run.state not in {"replacement_committed", "replacement_login_verified"} or run.replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        await self.require_current_scope_in_uow(run, committed=True)
        snapshot = await self._snapshot(run)
        receipt = parse_receipt_columns(
            await self._row("owner_lockout_retirement_receipts", "run_id", str(run.run_id)),
            run, snapshot, self._authenticator, allowed_run_owned_locators=await self._run_owned_locators(run),
        )
        for expected in receipt.after:
            row = await self._authority_row(expected.kind, expected.locator)
            await self._uow.run_sync(lambda tx: _require_member_links_in_tx(tx, expected.kind, row, run.scope))
            observed = _member_from_row(expected.kind, row, self._authenticator)
            if observed != expected:
                if immediate:
                    raise PermissionError("owner_lockout_immediate_retirement_effect_mismatch")
                await self._require_completed_history(run, expected, row)
        await self._require_replacement_credential(run, immediate=immediate)
        ownership = dict(await self._uow.run_sync(lambda tx: _pack_row(ownership_row_in_tx(tx))))
        if (ownership["state"], ownership["closure_id"], ownership["household_id"], ownership["subject_id"]) != (
            "closed_enrolled", run.scope.enrollment_closure_id, run.scope.household_id, run.scope.owner_subject_id,
        ):
            raise PermissionError("owner_lockout_original_closure_changed")
        intent = OwnershipIntent.model_validate_json(ownership["scope_json"], strict=True)
        derived = scope_from_authenticated_installation(
            intent, enrollment_closure_id=ownership["closure_id"], household_id=run.scope.household_id,
            owner_subject_id=run.scope.owner_subject_id, owner_generation=run.scope.owner_generation,
            profile_version=run.scope.profile_version, subject_authority_generation=run.scope.subject_authority_generation,
            execution_provenance=run.scope.execution_provenance,
        )
        if derived != run.scope:
            raise PermissionError("owner_lockout_original_scope_changed")
        await self._require_replacement_audit(run, receipt)
        if immediate:
            await self._factor_rows(run)
            if await self._preserved(run.scope, factors=run.factors) != snapshot.preserved_owner_state_commitment:
                raise PermissionError("owner_lockout_preserved_authority_changed")
            remaining = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
            keys = tuple((kind, _member_from_row(kind, dict(items), self._authenticator).locator) for kind, items in remaining)
            if keys != (("webauthn_credentials", run.reservation.reserved_credential_id),):
                raise PermissionError("owner_lockout_old_authority_remains_live")
        return run_view(run)

    async def require_immediate_postconditions_in_uow(self, run: OwnerLockoutRun) -> None:
        await self._require_effects(run, immediate=True)

    async def require_committed_effects_in_uow(self, run: OwnerLockoutRun) -> OwnerLockoutRunView:
        return await self._require_effects(run, immediate=False)
```

`record_replacement_in_uow` receives a receipt already inserted in this original
writer and never manufactures a replacement result on a CAS miss. The receipt
has a unique run FK, so concurrent finishers can only observe the same durable
edge or roll back their entire attempt. Claim inspection uses the existing
MAC-authenticating facade, not the unauthenticated SQL state projection.

## Concrete internal finish service and original-outcome reconciliation

Create `services/auth/owner_lockout.py` with this code. Its complete dependencies
are neutral ports, existing services and contracts. No adapter/deploy imports,
native callbacks, implicit integrity keys, nested writer or polling is present.
`_mutate` is the sole final state edge; `_readback` is read-only with respect to
durable authority. The factory's existing UoW owns BEGIN IMMEDIATE and commit.

```python
from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority, ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork, OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier, OwnerLockoutProofScope, RecoveryRequestProof,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRun, OwnerLockoutRunView, PrivateCommitmentsPort, RetirementReceipt,
    require_pending_finish_time,
)


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class AuditPort(Protocol):
    async def append(self, uow: OwnerLockoutUnitOfWork, draft: AuditDraft) -> object: ...


def _note(primary: BaseException, message: str) -> None:
    try:
        BaseException.add_note(primary, message)
    except BaseException:
        pass


class OwnerLockoutReplacementCommitter:
    def __init__(
        self, factory: OwnerLockoutUnitOfWorkFactory, clock: ClockPort,
        authority: ClosedEnrollmentAuthority, authentication: LocalAuthenticationService,
        proofs: OwnerLockoutFinishProofVerifier, audit: AuditPort,
        audit_commitments: PrivateCommitmentsPort,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if type(authentication) is not LocalAuthenticationService:
            raise TypeError("owner_lockout_local_authentication_required")
        if type(proofs) is not OwnerLockoutFinishProofVerifier:
            raise TypeError("owner_lockout_exact_proof_verifier_required")
        if not callable(getattr(audit, "append", None)):
            raise TypeError("owner_lockout_audit_required")
        if not callable(getattr(audit_commitments, "commit_private", None)):
            raise TypeError("owner_lockout_audit_commitments_required")
        authority.require_uow_factory(factory)
        authentication.require_uow_factory(factory)
        self._factory, self._clock, self._authority = factory, clock, authority
        self._authentication, self._proofs = authentication, proofs
        self._audit, self._audit_commitments = audit, audit_commitments

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    def _replacement_audit(
        self, run: OwnerLockoutRun, receipt: RetirementReceipt, now: datetime,
    ) -> AuditDraft:
        body = canonical_mapping_bytes({
            "schema_version": "tuntun.owner-lockout.replacement-audit.v1",
            "run_id": str(run.run_id), "receipt_id": receipt.receipt_id,
            "candidate_id": run.reservation.reserved_credential_id,
            "generation_before": run.reservation.recovery_generation_before,
            "generation_after": run.reservation.recovery_generation_after,
            "retired_member_count": len(receipt.before),
        })
        return AuditDraft(
            event_id=uuid4(), occurred_at=now,
            actor_pseudonym=f"subject:{run.scope.owner_subject_id}",
            action_code="auth.owner_lockout.replacement_committed", outcome="allow",
            reason_code="owner_lockout_recovery", correlation_id=run.run_id,
            payload_commitment=self._audit_commitments.commit_private(
                "auth.owner-lockout.audit.v1", body,
            ),
        )

    async def _mutate(
        self, uow: OwnerLockoutUnitOfWork, run: OwnerLockoutRun, now: datetime,
    ) -> OwnerLockoutRunView:
        if run.state != "factors_consumed" or run.binding is None or run.candidate is None:
            raise PermissionError("owner_lockout_factors_required")
        repository = uow.owner_lockout
        challenge = await repository.require_factors_and_challenge_in_uow(run, now=now)
        snapshot = await repository.require_exact_prior_authority_in_uow(run, now=now)
        await repository.require_no_inflight_owner_claims_in_uow(run.scope)
        auth = await self._authentication.consume_in_uow(uow, run.recovery_grant_id, run.binding)
        if auth.assurance is not AssuranceLevel.RECOVERY_VERIFIED or auth.assurance_source != "recovery":
            raise PermissionError("owner_lockout_recovery_authority_required")
        # The real authentication service sampled its own clock during consume.
        # Never predate that durable consumption, and never extend an original
        # deadline after an awaited factor/claim check. A denial rolls it back.
        now = self._clock.now()
        require_pending_finish_time(run, now, consumed_at=auth.consumed_at)
        consumed = await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
            "owner_recovery", challenge.challenge_sha256, now=now,
        )
        if consumed.id != challenge.id:
            raise PermissionError("owner_lockout_challenge_consume_mismatch")
        receipt = await repository.retire_prior_owner_authority_in_uow(
            run, snapshot, now=now, recovery_consumed_at=auth.consumed_at,
        )
        await uow.webauthn_credentials.insert_in_uow(
            run.candidate.canonical_record(run.reservation, now),
        )
        await repository.advance_recovery_generation_in_uow(
            run.scope, expected=run.recovery_generation_before,
        )
        audit = self._replacement_audit(run, receipt, now)
        view = await repository.record_replacement_in_uow(run, receipt, audit.event_id, now=now)
        await self._audit.append(uow, audit)
        await repository.require_immediate_postconditions_in_uow(
            await repository.load_in_uow(run.run_id),
        )
        return view

    async def _readback(
        self, lease: ClosedEnrollmentLease, before: OwnerLockoutRun,
        authenticated_proof_scope: OwnerLockoutProofScope, primary: BaseException,
        original_state: str,
    ) -> OwnerLockoutRunView:
        readback: OwnerLockoutUnitOfWork | None = None
        observed: OwnerLockoutRun | None = None
        view: OwnerLockoutRunView | None = None
        failure: BaseException | None = None
        try:
            allocated = self._factory()
            lease.bind_original(allocated)  # strongly retained before any entry
            readback = allocated  # only a bound original may enter/close
            await readback.__aenter__()
            observed = await readback.owner_lockout.load_in_uow(before.run_id)
            if observed.finish_proof_scope() != authenticated_proof_scope:
                raise PermissionError("owner_lockout_readback_intent_mismatch")
            await lease.require_scope_in_uow(readback, observed.scope)
            committed = observed.state in {"replacement_committed", "replacement_login_verified"}
            await readback.owner_lockout.require_current_scope_in_uow(observed, committed=committed)
            if committed:
                view = await readback.owner_lockout.require_committed_effects_in_uow(observed)
            elif observed != before:
                raise PermissionError("owner_lockout_readback_pending_changed")
        except BaseException as error:
            failure = error
        if readback is None:
            # Allocation/bind failed before any native entry. Do not replace the
            # original commit/cancel primary with this secondary setup failure.
            _note(primary, "owner_lockout_readback_setup_unresolved")
            if failure is not None:
                _note(primary, f"readback setup diagnostic: {type(failure).__name__}")
            raise primary.with_traceback(primary.__traceback__)
        failure = await lease.close_original(readback, failure)
        outcome = readback.transaction_outcome
        if (
            failure is not None or not readback.terminal_release_complete
            or outcome is None or not outcome.exit_complete or outcome.state != "rolled_back"
        ):
            _note(primary, "owner_lockout_readback_unresolved")
            if failure is not None:
                _note(primary, f"readback diagnostic: {type(failure).__name__}")
            raise primary.with_traceback(primary.__traceback__)
        if view is not None:
            return view
        if original_state == "rolled_back" and observed == before:
            _note(primary, "owner_lockout_exact_rollback_observed; retry keeps original deadlines")
        else:
            _note(primary, "owner_lockout_commit_unresolved; no replacement or retry was attempted")
        raise primary.with_traceback(primary.__traceback__)

    async def finish(self, run_id: UUID, proof: RecoveryRequestProof) -> OwnerLockoutRunView:
        if type(run_id) is not UUID or run_id.int == 0 or type(proof) is not RecoveryRequestProof:
            raise TypeError("owner_lockout_exact_finish_input_required")
        with self._authority.acquire() as lease:
            original = self._factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            before: OwnerLockoutRun | None = None
            proof_scope: OwnerLockoutProofScope | None = None
            view: OwnerLockoutRunView | None = None
            commit_attempted = False
            try:
                await original.__aenter__()
                now = self._clock.now()  # only after actual writer entry
                before = await original.owner_lockout.load_in_uow(run_id)
                candidate_scope = before.finish_proof_scope()
                self._proofs.require_finish(candidate_scope, proof, now=now)
                proof_scope = candidate_scope  # retained only after successful authentication
                await lease.require_scope_in_uow(original, before.scope)
                committed = before.state in {"replacement_committed", "replacement_login_verified"}
                await original.owner_lockout.require_current_scope_in_uow(before, committed=committed)
                if committed:
                    view = await original.owner_lockout.require_committed_effects_in_uow(before)
                else:
                    # Signed-file/context checks may await; sample again before
                    # the pending-only ceremony deadline checks and first effect.
                    view = await self._mutate(original, before, self._clock.now())
                    commit_attempted = True
                    await original.commit()
            except BaseException as error:
                primary = error
            primary = await lease.close_original(original, primary)
            outcome = original.transaction_outcome
            if not original.terminal_release_complete or outcome is None or not outcome.exit_complete:
                if primary is None:
                    primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
                raise primary.with_traceback(primary.__traceback__)
            expected_outcome = "committed" if commit_attempted else "rolled_back"
            if primary is None and outcome.state != expected_outcome:
                primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
            if primary is None:
                if view is None:
                    raise RuntimeError("owner_lockout_result_missing")
                return view
            if commit_attempted and before is not None and proof_scope is not None:
                return await self._readback(lease, before, proof_scope, primary, outcome.state)
            raise primary.with_traceback(primary.__traceback__)
```

No new proof freshness check appears in `_readback`: it compares the immutable
already-authenticated proof scope. The original call's valid proof cannot expire
retroactively after a successful commit. Every separate `finish` invocation still
authenticates a fresh supplied proof before returning historical effects.
`replacement_login_verified` reaches only the same committed-effect path and does
not manufacture or run a qualification writer. The strict loader must require its
actual authenticated qualification/evidence linkage.

The private `close_original` adapter retains the first primary and appends cleanup
diagnostics using the established `preserve` helper. This service neither schedules
cleanup in another task nor leaves a live original to a newly opened reader.

Append these exact additional reconciliation tests to the transaction module.
They patch only the actual original commit response and the second allocation/
bind boundary. Neither test pretends the committed replacement rolled back.

```python
@pytest.mark.parametrize("failure_boundary", ["factory", "bind"])
async def test_readback_setup_failure_preserves_original_commit_error(
    lockout_case, monkeypatch, failure_boundary,
):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease

    primary = RuntimeError("synthetic_original_commit_response_lost")
    original_commit = UnitOfWork.commit
    factory_call = AsyncUnitOfWorkFactory.__call__
    bind = _ClosedEnrollmentLease.bind_original
    committed = False
    issued = []

    def commit_then_raise(tx):
        nonlocal committed
        original_commit(tx)
        if not committed:
            committed = True
            raise primary

    def allocate(factory):
        if factory is lockout_case.factory and committed and failure_boundary == "factory":
            raise RuntimeError("synthetic_readback_factory_denied")
        original = factory_call(factory)
        if factory is lockout_case.factory:
            issued.append(original)
        return original

    def bind_original(lease, original):
        if committed and failure_boundary == "bind":
            raise RuntimeError("synthetic_readback_bind_denied")
        return bind(lease, original)

    monkeypatch.setattr(UnitOfWork, "commit", commit_then_raise)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", allocate)
    monkeypatch.setattr(_ClosedEnrollmentLease, "bind_original", bind_original)
    with pytest.raises(RuntimeError) as error:
        await asyncio.wait_for(lockout_case.committer.finish(lockout_case.run_id, lockout_case.proof), 10)
    assert error.value is primary
    assert any("readback_setup_unresolved" in note for note in primary.__notes__)
    assert issued[0].terminal_release_complete
    assert issued[0].transaction_outcome.state == "committed"
    assert issued[0].transaction_outcome.exit_complete
    if failure_boundary == "factory":
        assert len(issued) == 1
    else:
        assert len(issued) == 2
        # Never entered: the secondary allocated object acquired no SQL owner.
        assert issued[1].transaction_outcome is None
    monkeypatch.undo()
    assert await lockout_case.canonical_counts() == (1, 1, 2)
```

Use the real original outcome property, not just `terminal_release_complete`:
fresh mutation succeeds only with state `committed`; a read-only committed replay
or reconciliation reader completes only with affirmative state `rolled_back`.
Unknown outcome after complete release enters exact same-run readback, never
returns the previously computed tentative view directly.

## Runnable installation-backed internal fixture

Create `tests/owner_lockout_support.py` with the following complete fixture. It
uses the existing synthetic signed installation producer, real canonical admission,
real PIN/presence/recovery consumption and authentic audit rows. Only the absent
Task4 attestation/recording edge is deliberately represented by isolated signed
test records. No production producer, verified authenticator ceremony or normal
login qualification is claimed. The initial finite fixture retires two canonical
credentials across two RPs, legacy sessions/proof, legacy passkey, old local
challenges/grants/presence and the six run-owned artifacts; broader consumer
cases remain separately required by the acceptance matrix and appendices.

```python
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest_asyncio
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.actions import ActionBinding, DiagnosticActionDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AdminSessionPrincipal, AssuranceLevel, AuthenticationChallenge, AuthenticationRequest, AuthenticationResponse, AuthGrant
from tuntun_core.adapters.sqlcipher.action_claim_repositories import action_claim_repository_facades
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import action_receipt_repository_facades, action_repository_facades
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    SqlWebAuthnCredentialRepository, owner_auth_repository_facades,
)
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    SqlOwnerLockoutRepository, OwnerLockoutFactorVerifier,
)
from tuntun_core.adapters.sqlcipher.ownership_reconciliation import InstallationOwnershipReconciler
from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.memory_action_mapper import MemoryDecisionActionMapper, OwnerActionMapper
from tuntun_core.api.mutations import MutationCoordinator
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import ProfileExportIntent, ProfileLifecycleActionMapper
from tuntun_core.bootstrap.container import build_task1_identity_container
from tuntun_core.bootstrap.owner_mutations import _HouseholdOwnerAuthority
from tuntun_core.bootstrap.action_memory import (
    ActionActorPseudonymService, ActionProposalAuditMapper,
    ActionReceiptCommitmentService, ProductionActionReceiptFactory, UuidFactory,
)
from tuntun_core.deploy.owner_lockout_scope import ClosedEnrollmentAuthority
from tuntun_core.deploy.ownership_store import require_installation_fenced
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
from tuntun_core.services.actions.claims import ActionExecutionClaimAuthenticator, ActionExecutionClaimAuthorityService
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.executor import ActionExecutor, ActionMutationCoordinator, PreparedExternalExecution
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier, ActionResourceScopeBuilder
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.auth.local_presence import LocalConsoleObservation, LocalPresenceKeychainAuthority, LocalPresenceReceipt
from tuntun_core.services.auth.owner_lockout import OwnerLockoutReplacementCommitter
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier, RecoveryRequestProof, finish_proof_payload,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRecordAuthenticator, OwnerLockoutReservationV1, OwnerLockoutCandidateV1,
    OwnerLockoutFactorEvidenceV1, OwnerLockoutRun, RetirementCounts, RetirementIntent,
    replacement_parameters, run_columns, parse_run_columns, scope_from_authenticated_installation,
)
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService, _challenge_snapshot_hmac,
    _insert_webauthn_session_authority,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
from tuntun_testing.fake_clock import FakeClock

from tests.identity_support import build_test_task1_accounting_factory, task1_test_identity_keys
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    KEY, NOW, _prepare, _dispatch, issued_install,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_recovery_runtime import (
    HOUSEHOLD_ID, OWNER_ID, PIN, RECOVERY_CODE, seed_owner, binding as ordinary_binding,
)
from tests.integration.storage.test_webauthn_persistence import _credential

__all__ = ["issued_install", "lockout_case"]

_FIXTURE_CUSTODY = []
_FIXTURE_WORKERS = []


def _tracked_worker(factory, coroutine):
    worker = asyncio.create_task(coroutine)
    _FIXTURE_WORKERS.append((factory, worker))
    return worker


async def _settle_worker(factory, worker, release, primary):
    release.set()
    try:
        if not worker.done():
            worker.cancel()
        done, _ = await asyncio.wait((worker,), timeout=10)
        if worker not in done:
            raise RuntimeError("owner_lockout_fixture_worker_unresolved")
        if not worker.cancelled():
            worker.exception()  # Retrieve even a secondary failure; body checks outcomes.
        _FIXTURE_WORKERS.remove((factory, worker))
    except BaseException as cleanup:
        if primary is None:
            raise
        _cleanup_note(primary, f"owner_lockout_worker_cleanup_unresolved:{type(cleanup).__name__}")


def _cleanup_note(primary, message):
    try:
        BaseException.add_note(primary, message)
    except BaseException:
        pass


async def _close_fixture(custody, primary):
    # Custody was registered before factory construction/use, not allocated in
    # response to a failed close. Never delete beneath an uncertain native owner.
    cleanup = None
    try:
        if any(factory is custody["factory"] and not worker.done() for factory, worker in _FIXTURE_WORKERS):
            raise RuntimeError("owner_lockout_fixture_worker_still_owns_factory")
        if custody["factory"] is not None:
            await custody["factory"].aclose()
        custody["factory_closed"] = True
        custody["engine"].dispose()
        custody["engine_closed"] = True
        for exact in custody["paths"]:
            exact.unlink(missing_ok=True)
    except BaseException as error:
        cleanup = error
    if cleanup is None:
        _FIXTURE_CUSTODY.remove(custody)
        return
    # Strong engine/factory/path references remain in _FIXTURE_CUSTODY. ROOT must
    # reconcile this exact temporary fixture before another runtime gate.
    if primary is not None:
        _cleanup_note(primary, f"owner_lockout_fixture_cleanup_unresolved:{type(cleanup).__name__}")
        return
    raise cleanup.with_traceback(cleanup.__traceback__)


def _public_jwk(private) -> bytes:
    numbers = private.public_key().public_numbers()
    def coordinate(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")
    return canonical_mapping_bytes({"kty": "EC", "crv": "P-256",
                                    "x": coordinate(numbers.x), "y": coordinate(numbers.y)})


def _cose_public(private) -> bytes:
    numbers = private.public_key().public_numbers()
    # Canonical five-field COSE EC2/ES256/P-256 public key, no private scalar.
    return (b"\xa5\x01\x02\x03\x26\x20\x01\x21\x58\x20"
            + numbers.x.to_bytes(32, "big") + b"\x22\x58\x20" + numbers.y.to_bytes(32, "big"))


def _sealed_run(run, authenticator):
    values = run_columns(run)
    values["integrity_key_id"], values["integrity_hmac"] = authenticator.seal("auth.owner-lockout.run.v1", values)
    assert parse_run_columns(values, authenticator) == run
    return values


def _fixture_insert(tx, table, values):
    assert table in {"owner_lockout_runs", "owner_lockout_retirement_snapshots"}
    columns = tuple(sorted(values))
    assert tx.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
        tuple(values[name] for name in columns),
    ).rowcount == 1


def _fixture_factor_update(tx, values):
    columns = tuple(sorted(name for name in values if name != "id"))
    assert tx.exec_driver_sql(
        "UPDATE owner_lockout_runs SET " + ",".join(f"{name}=?" for name in columns)
        + " WHERE id=? AND state='candidate_verified' AND revision=2",
        tuple(values[name] for name in columns) + (values["id"],),
    ).rowcount == 1


def _factor_projection(tx, pin_id, code_id, recovery_id):
    pin = tx.exec_driver_sql("SELECT credential_id FROM authentication_challenges WHERE id=(SELECT challenge_id FROM authentication_grants WHERE id=?)", (str(pin_id),)).scalar_one()
    code_version = tx.exec_driver_sql("SELECT version FROM auth_credentials WHERE id=?", (str(code_id),)).scalar_one()
    pin_version = tx.exec_driver_sql("SELECT version FROM auth_credentials WHERE id=?", (pin,)).scalar_one()
    recovery_challenge = tx.exec_driver_sql("SELECT challenge_id FROM authentication_grants WHERE id=?", (str(recovery_id),)).scalar_one()
    events = []
    for action, correlation in (("auth.recovery.code_consumed", code_id), ("auth.recovery.grant_issued", recovery_id)):
        events.append(tx.exec_driver_sql(
            "SELECT json_extract(canonical_body_json,'$.event_id') FROM audit_receipts "
            "WHERE json_extract(canonical_body_json,'$.action_code')=? "
            "AND json_extract(canonical_body_json,'$.correlation_id')=?",
            (action, str(correlation)),
        ).scalar_one())
    return pin, pin_version, code_version, recovery_challenge, tuple(events)


async def _legacy_session_surfaces(original, clock):
    now = clock.now()
    principals = tuple(AdminSessionPrincipal(
        admin_session_id=uuid4(), household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
        owner_generation=generation, profile_version=1, session_version=1, access_mode=mode,
        authenticated_at=now, idle_expires_at=now + timedelta(minutes=15),
        absolute_expires_at=now + timedelta(hours=8),
    ) for mode, generation in (("loopback", 1), ("loopback", 7), ("lan_https", 1)))
    for principal in principals:
        await original.admin_sessions.insert_in_uow(principal, None)
    # Synthetic SQL commissioning/history only; no LAN listener, certificate,
    # discovery, browser, installed configuration or network claim is involved.
    def seed(tx):
        timestamp = utc_storage(now)
        tx.exec_driver_sql(
            "INSERT INTO lan_origin_commissioning(singleton_id,generation,state,canonical_json,commissioning_sha256,committed_at,last_verified_at,last_failure_code) "
            "VALUES(1,1,'enabled','{}',?,?,?,NULL)", ("d" * 64, timestamp, timestamp),
        )
        tx.exec_driver_sql(
            "INSERT INTO loopback_session_proofs(token_sha256,admin_session_id,proof_public_key_p256_jwk_json,current_nonce_sha256,issued_at,nonce_issued_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,NULL)",
            (b"t" * 32, str(principals[0].admin_session_id), _public_jwk(ec.derive_private_key(83, ec.SECP256R1())), b"n" * 32, timestamp, timestamp),
        )
    await original.run_sync(seed)
    await original.lan_admin_sessions.create_in_uow(principals[2].admin_session_id, origin_generation=1, created_at=now)
    assert await original.admin_sessions.require_principal_in_uow(principals[0], now) == principals[0]
    assert (await original.lan_admin_sessions.require_current_in_uow(principals[2].admin_session_id, origin_generation=1, now=now)).revoked_at is None
    return principals


@dataclass(frozen=True)
class OldLocalSurfaces:
    passkey_id: UUID
    open_pin: AuthenticationChallenge
    open_passkey: AuthenticationChallenge
    unused_pin: AuthGrant
    consumed_pin: AuthGrant
    presence: LocalPresenceReceipt
    created_at: str


async def _old_local_surfaces(factory, services, bootstrap, clock, keys):
    passkey_id = await bootstrap.provision_credential(
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, factor="passkey",
        capability="owner_admin", secret="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz",
    )
    challenges = []
    for assurance in (AssuranceLevel.PIN_VERIFIED, AssuranceLevel.PASSKEY_VERIFIED,
                      AssuranceLevel.PIN_VERIFIED, AssuranceLevel.PIN_VERIFIED):
        challenges.append(await services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID, binding=ordinary_binding(keys), requested_assurance=assurance,
        )))
    grants = []
    for challenge in challenges[2:]:
        grants.append(await services.authentication.verify(AuthenticationResponse(
            challenge_id=challenge.challenge_id, response=PIN, occurred_at=clock.now(),
        )))
    async with factory() as original:
        context = await services.authentication.consume_in_uow(original, grants[1].grant_id, grants[1].binding)
        assert context.consumed_at == clock.now()
        await original.commit()
    presence = await services.local_presence.issue(LocalConsoleObservation(
        interactive=True, remote=False, ssh_connection=False, os_user_confirmed=True,
        login_session_id="synthetic-old-lockout-console",
    ), ordinary_binding(keys))
    assert await services.local_presence.verify(presence, presence.binding) == presence
    return OldLocalSurfaces(passkey_id, challenges[0], challenges[1], grants[0], grants[1], presence, utc_storage(clock.now()))


class _NoProviderSource:
    async def require_persisted_scope_in_uow(self, *args, **kwargs):
        # This fixture admits only actual local source receipts. Never fabricate
        # a provider response receipt or make a provider/network call.
        raise AssertionError("provider source is outside the lockout fixture")


class _SyntheticActionEndpoint:
    provider_name = "synthetic_lockout"
    action_names = frozenset({"reachy.gesture_test", "profile.export"})

    def __init__(self, factory, clock):
        self.factory = factory
        self.receipts = ProductionActionReceiptFactory(UuidFactory(), clock)
        self.calls = []
        self.observed = []
        self.pause = False
        self.fail_after_send = False
        self.entered, self.release = asyncio.Event(), asyncio.Event()

    async def execute(self, proposal, auth):
        self.calls.append((proposal, auth))
        # No robot/network/native endpoint exists. This genuine independent
        # observer only proves the coordinator released its committed writer.
        async with self.factory() as original:
            claim = await original.action_execution_claims.get_by_proposal(proposal.draft.proposal_id)
            assert claim is not None and claim.state == "sent"
            assert claim.grant_id == auth.grant_id and claim.provider_name == self.provider_name
            assert await original.action_receipts.get_optional_by_proposal(claim.proposal_id) is None
            self.observed.append(claim)
        assert original.terminal_release_complete
        self.entered.set()
        if self.pause:
            await asyncio.wait_for(self.release.wait(), 10)
        if self.fail_after_send:
            raise RuntimeError("synthetic_external_response_lost")
        return self.receipts.executed(proposal, provider_name=self.provider_name)


@dataclass(frozen=True)
class ActionSurfaces:
    proposals: ActionProposalService
    provenance: ActionProposalProvenance
    sources: AuditActionSourceReceiptService
    parameters: PrivateCommitmentService
    coordinator: ActionMutationCoordinator
    endpoint: _SyntheticActionEndpoint


def _compose_action_surfaces(factory, services, clock, keys, audit_chain):
    parameters = PrivateCommitmentService(keys.action_parameters)
    approval = ApprovalEvidenceCommitments(parameters)
    approval_evidence = ApprovalEvidenceRepository(commitments=approval)
    sources = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id, chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id, payload_root=keys.audit_payload.root_key,
        clock=clock,
    )
    provenance = ActionProposalProvenance(keys.audit_payload.root_key, key_id=keys.audit_payload.key_id)
    bindings = ActionBindingVerifier()
    audit_parameters = PrivateCommitmentService(keys.audit_payload)
    proposals = ActionProposalService(
        approval_evidence=approval_evidence,
        approval_commitments=approval,
        validator=ActionValidator(ActionRegistry.default(), ActionResourceScopeBuilder(), clock),
        provenance=provenance, source_evidence=ActionSourceEvidenceService(_NoProviderSource(), sources),
        crypto=ActionProposalCrypto(keys.action_parameters.root_key, source_key_id=keys.action_parameters.key_id),
        binding_verifier=bindings, uow_factory=factory, audit=AsyncAuditLedger(audit_chain),
        audit_mapper=ActionProposalAuditMapper(
            UuidFactory(), ActionActorPseudonymService(audit_parameters),
            ActionReceiptCommitmentService(audit_parameters),
        ), clock=clock,
    )
    factory.register_repository_facades(action_repository_facades())
    factory.register_repository_facades(action_receipt_repository_facades(
        ActionReceiptAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
    ))
    factory.register_repository_facades(action_claim_repository_facades(
        ActionExecutionClaimAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
        ActionExecutionClaimAuthorityService(
            proposals=proposals, authentication=services.authentication,
            binding_verifier=bindings, receipt_validator=ActionReceiptValidator(),
        ),
    ))
    endpoint = _SyntheticActionEndpoint(factory, clock)
    providers = ActionProviderRegistry()
    providers.register_external(endpoint, replay_policy="deny")
    ids = UuidFactory()
    pseudonyms = ActionActorPseudonymService(audit_parameters)
    audit_commitments = ActionReceiptCommitmentService(audit_parameters)
    coordinator = ActionMutationCoordinator(
        history=AcceptedActionApprovalHistory(evidence=approval_evidence, commitments=approval),
        proposals=proposals, authentication=services.authentication,
        executor=ActionExecutor(
            policy=services.policy,
            policy_requests=ActionPolicyRequestFactory(ActionRegistry.default(), bindings),
            providers=providers, receipt_validator=ActionReceiptValidator(), clock=clock,
        ),
        receipt_audits=ActionReceiptAuditMapper(ids, pseudonyms, audit_commitments),
        claim_audits=ActionClaimAuditMapper(ids, pseudonyms, audit_commitments),
        audit=AsyncAuditLedger(audit_chain), mutation_scope=AtomicMutationScope(factory),
    )
    return ActionSurfaces(proposals, provenance, sources, parameters, coordinator, endpoint)


@dataclass(frozen=True)
class OldActionSurface:
    draft: DiagnosticActionDraft
    context: ProposalContext
    proposal: object
    grant: AuthGrant
    claim: object
    receipt: object | None = None


async def _old_action_surface(factory, services, actions, clock):
    device_id, session_id = uuid4(), uuid4()
    context = ProposalContext(household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
        actor_subject_id=OWNER_ID, session_id=session_id, turn_id=uuid4())
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(), schema_version="1.0", action_name="reachy.gesture_test",
        resource_type="reachy", resource_id=device_id,
        parameters_commitment=actions.parameters.commit_private("action.parameters",
            canonical_mapping_bytes({"registered_asset_id": "synthetic-lockout-wave-v1"})),
        uncertainty_micros=0, expires_at=clock.now() + timedelta(minutes=5),
        idempotency_key=uuid4(), registered_asset_id="synthetic-lockout-wave-v1",
    )
    def seed_session(tx):
        timestamp = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,'reachy-mini',?,?,?,0,?,NULL)",
            (str(device_id), str(HOUSEHOLD_ID), f"synthetic-lockout-{device_id}", b"p" * 32,
             "synthetic-lockout-device-v1", timestamp),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,opened_at,last_activity_at,closed_at) "
            "VALUES(?,?,?,'active',?,?,?,NULL)",
            (str(session_id), str(HOUSEHOLD_ID), str(device_id), str(OWNER_ID), timestamp, timestamp),
        )
    async with factory() as original:
        await original.run_sync(seed_session)
        source_id = await actions.sources.issue_in_uow(original, context, origin="local")
        await original.commit()
    actions.provenance.attach_local(draft, context, source_receipt_id=source_id, origin="local")
    proposal = await actions.proposals.stage(draft, context)
    challenge = await services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=proposal.validated.binding,
        requested_assurance=AssuranceLevel.CONFIRMED,
    ))
    grant = await services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id, response="CONFIRM", occurred_at=clock.now(),
    ))
    async with factory() as original:
        prepared = await actions.coordinator.execute_in_uow(original, proposal.proposal_id, grant.grant_id)
        assert type(prepared) is PreparedExternalExecution and prepared.claim_created
        claim = await original.action_execution_claims.get_by_proposal(proposal.proposal_id)
        assert claim is not None and claim.state == "pending"
        assert claim.claim_id == prepared.claim_id and claim.grant_id == grant.grant_id
        consumed = await services.authentication.require_consumed_context_in_uow(original, grant.grant_id, grant.binding)
        assert consumed.consumed_at == clock.now()
        assert await original.action_execution_claims.get_by_proposal(proposal.proposal_id) == claim
        await original.commit()
    return OldActionSurface(draft, context, proposal, grant, claim)


@dataclass(frozen=True)
class OldCanonicalChallenges:
    service: ProductionOwnerPasskeyAuthService
    open_login: WebAuthnChallengeRecord
    consumed_login: WebAuthnChallengeRecord


async def _old_canonical_challenges(factory, services, clock, keys, credential):
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory, clock=clock,
        relying_party=WebAuthnRelyingParty(credential.rp_id, credential.origin, "Synthetic lockout"),
        local_authentication=services.authentication,
        binding_root=keys.action_parameters.root_key, binding_key_id=keys.action_parameters.key_id,
    )
    records = []
    for terminal in (False, True):
        options = await asyncio.wait_for(service.create_passkey_options(PasskeyOptionsRequest()), 10)
        decoded = json.loads(base64.b64decode(options.public_key_options_json_b64, validate=True))
        encoded = decoded["challenge"]
        challenge = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        digest = hashlib.sha256(challenge).digest()
        async with factory() as original:
            record = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login", digest, now=clock.now(),
            )
            assert record.subject_id is None and record.capability == "owner_admin"
            assert record.household_id == HOUSEHOLD_ID and record.consumed_at is None
            assert service._require_challenge_integrity(record) is None
            if terminal:
                # Genuine canonical consumption for a HISTORY control only.
                # No assertion, session issuance or login qualification is claimed.
                record = await original.webauthn_challenges.consume_by_challenge_hash_in_uow(
                    "login", digest, now=clock.now(),
                )
                assert record.consumed_at == clock.now()
                await original.commit()
            records.append(record)
    return OldCanonicalChallenges(service, records[0], records[1])


@dataclass(frozen=True)
class OldPreparedSurface:
    coordinator: MutationCoordinator
    authority: ProductionOwnerPasskeyAuthService
    context: OwnerRequestContext
    intent: ProfileExportIntent
    idempotency_key: UUID
    prepared: object
    record: object
    grant: AuthGrant
    receipt: object | None


async def _old_prepared_surface(factory, services, actions, clock, keys, principal, credential, phase, monkeypatch):
    # Explicit synthetic canonical login HISTORY, not an assertion ceremony,
    # login producer, DPoP proof or recovery qualification. The actual current-
    # session consumer below still joins this admitted credential and version.
    profile_crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = "Synthetic lockout owner"
    encrypted_label = profile_crypto.seal_display_label(HOUSEHOLD_ID, OWNER_ID, 1, label)
    async with factory() as original:
        await original.run_sync(lambda tx: _insert_webauthn_session_authority(
            tx, principal=principal, credential=credential, now=clock.now(),
        ))
        changed = await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=? AND household_id=? AND version=1",
            (encrypted_label, str(OWNER_ID), str(HOUSEHOLD_ID)),
        ).rowcount)
        assert changed == 1
        await original.commit()
    authority_service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory, clock=clock,
        relying_party=WebAuthnRelyingParty(credential.rp_id, credential.origin, "Synthetic lockout"),
        local_authentication=services.authentication,
        binding_root=keys.action_parameters.root_key, binding_key_id=keys.action_parameters.key_id,
    )
    authority = _HouseholdOwnerAuthority(HOUSEHOLD_ID, authority_service)
    context = OwnerRequestContext(principal=principal, lan_origin_generation=None)
    async with factory() as original:
        assert await authority_service.require_current_in_uow(original, context, clock.now()) == context
    profiles = ProfileLifecycleActionMapper(
        authority=authority, profile_crypto=profile_crypto, commitments=actions.parameters,
        provenance=actions.provenance, sources=actions.sources, clock=clock, ids=UuidFactory(),
    )
    # Compose the real closed dispatcher. Its unused memory branch is also a
    # real deny-by-authority implementation, never an allow-all test stub.
    locators = SqlMemoryApprovalLocatorService(
        factory=factory, authority=authority, consents=services.consents,
        commitments=actions.parameters,
        approval_tokens=OwnerApprovalTokenCipher(keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id, household_id=HOUSEHOLD_ID),
        clock=clock,
    )
    mapper = OwnerActionMapper(profiles=profiles, memory=MemoryDecisionActionMapper(
        locators=locators, commitments=actions.parameters, provenance=actions.provenance,
        sources=actions.sources, clock=clock, ids=UuidFactory(),
    ))
    coordinator = MutationCoordinator(
        proposals=actions.proposals,
        prepared_display=PreparedMutationDisplayCipher(keys.profile.root_key,
            source_key_id=keys.profile.key_id, household_id=HOUSEHOLD_ID),
        mapper=mapper, authority=authority, clock=clock, ids=UuidFactory(),
        uow_factory=AtomicMutationScope(factory), actions=actions.coordinator,
    )
    intent, idempotency = ProfileExportIntent(profile_id=OWNER_ID, exact_label=label), uuid4()
    prepared = await asyncio.wait_for(coordinator.prepare(context, intent, idempotency), 10)
    assert prepared.display_text == f"Export {label}. Exported copies cannot be remotely revoked."
    assert await asyncio.wait_for(coordinator.prepare(context, intent, idempotency), 10) == prepared
    challenge = await services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=prepared.binding,
        requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
    ))
    grant = await services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id,
        response="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz", occurred_at=clock.now(),
    ))
    receipt = None
    if phase != "prepared_open":
        # Inject only at the real post-commit boundary. Genuine preparation,
        # approval audit, grant consumption and authenticated claim persist first.
        primary = RuntimeError("synthetic_pause_before_prepared_external_send")
        async def pause_before_send(claim_id):
            raise primary
        with monkeypatch.context() as injection:
            injection.setattr(actions.coordinator, "complete_post_commit", pause_before_send)
            try:
                await asyncio.wait_for(coordinator.execute(context, intent, idempotency, grant.grant_id), 10)
            except RuntimeError as error:
                assert error is primary
            else:
                raise AssertionError("expected exact post-commit interruption")
        async with factory() as original:
            pending = await original.prepared_mutations.lock_for_execution_by_scope(
                principal.admin_session_id, idempotency, now=clock.now(),
            )
            claim = await original.action_execution_claims.get_by_proposal(prepared.proposal.draft.proposal_id)
            assert pending.state == "external_pending" and pending.receipt_id is None
            assert claim.state == "pending" and claim.claim_id == pending.claim_id
            assert claim.grant_id == grant.grant_id and pending.grant_id == grant.grant_id
        if phase == "prepared_completed":
            # Complete through the actual claim/receipt pipeline, but deliberately
            # leave owner metadata external_pending. No export/archive is created:
            # this tests the coordinator against a no-I/O synthetic endpoint only.
            receipt = await asyncio.wait_for(actions.coordinator.complete_post_commit(claim.claim_id), 10)
            async with factory() as original:
                await actions.coordinator.require_durable_acceptance_in_uow(
                    original, proposal_id=prepared.proposal.draft.proposal_id, grant_id=grant.grant_id,
                    claim_id=claim.claim_id, provider_name=claim.provider_name, receipt=receipt,
                )
    async with factory() as original:
        record = await original.prepared_mutations.lock_for_execution_by_scope(
            principal.admin_session_id, idempotency, now=clock.now(),
        )
        assert record.state == ("open" if phase == "prepared_open" else "external_pending")
        assert record.authority_retired_at is None and record.receipt_id is None
        staged = await actions.proposals.reload_validated_in_uow(original, record.proposal_id)
        assert staged.origin == "admin" and staged.validated.binding.session_id == principal.admin_session_id
    return OldPreparedSurface(coordinator, authority_service, context, intent, idempotency, prepared, record, grant, receipt)


@dataclass
class LockoutCase:
    factory: object
    clock: FakeClock
    authenticator: OwnerLockoutRecordAuthenticator
    services: object
    committer: OwnerLockoutReplacementCommitter
    run: OwnerLockoutRun
    private: object
    old_ids: tuple[UUID, ...]
    pin_id: UUID
    code_id: UUID
    unused_code_id: UUID
    legacy_principals: tuple[AdminSessionPrincipal, ...]
    old_local: OldLocalSurfaces
    old_canonical: OldCanonicalChallenges
    actions: ActionSurfaces
    old_action: OldActionSurface
    old_prepared: OldPreparedSurface | None
    counters: dict[str, int]

    @property
    def run_id(self):
        return self.run.run_id

    @property
    def proof(self):
        payload = finish_proof_payload(self.run.finish_proof_scope(), int(self.clock.now().timestamp()))
        signature = self.private.sign(b"tuntun.owner-lockout.finish-proof.v1\x00" + payload, ec.ECDSA(hashes.SHA256()))
        r, s = decode_dss_signature(signature)
        return RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))

    @property
    def factor_validation_calls(self):
        return self.counters["factors"]

    @property
    def replacement_insert_calls(self):
        return self.counters["replacement"]

    async def snapshot(self):
        async with self.factory() as original:
            return await original.run_sync(_snapshot_in_uow)

    async def canonical_counts(self):
        def read(tx):
            return (
                tx.exec_driver_sql("SELECT count(*) FROM webauthn_credentials WHERE id=?", (self.run.reservation.reserved_credential_id,)).scalar_one(),
                tx.exec_driver_sql("SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?", (str(self.run_id),)).scalar_one(),
                tx.exec_driver_sql("SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs WHERE household_id=? AND owner_subject_id=?", (str(HOUSEHOLD_ID), str(OWNER_ID))).scalar_one(),
            )
        async with self.factory() as original:
            return await original.run_sync(read)


@pytest_asyncio.fixture
async def lockout_case(issued_install, monkeypatch, request):
    _, _, intent = _prepare(issued_install)
    dispatch = _dispatch(issued_install)
    assert dispatch.exit_code == 0, dispatch.output
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    path = issued_install.layout.database
    custody = {"engine": engine, "factory": None, "factory_closed": False, "engine_closed": False,
               "paths": (path, Path(f"{path}-wal"), Path(f"{path}-shm"))}
    _FIXTURE_CUSTODY.append(custody)
    factory, primary = None, None
    try:
        clock, keys = FakeClock(NOW), task1_test_identity_keys()
        seed_owner(engine, clock.now())
        factory, guard = build_test_task1_accounting_factory(engine, clock, keys)
        custody["factory"] = factory
        services = build_task1_identity_container(factory, clock, keys, budget_guard=guard).identity_services
        authenticator = OwnerLockoutRecordAuthenticator(PrivateCommitmentService(keys.action_parameters))
        audit_chain = AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
        actions = _compose_action_surfaces(factory, services, clock, keys, audit_chain)
        factors = OwnerLockoutFactorVerifier(
            services.authentication,
            LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
            audit_chain, audit_root=keys.audit_payload.root_key, audit_key_id=keys.audit_payload.key_id,
        )
        factors.require_uow_factory(factory)
        facade = owner_auth_repository_facades(
            owner_lockout_authenticator=authenticator,
            owner_lockout_challenges=OwnerLockoutChallengeVerifier(
                binding_root=keys.action_parameters.root_key, binding_key_id=keys.action_parameters.key_id,
            ), owner_lockout_factors=factors,
        )["owner_lockout"]
        factory.register_repository_facades({"owner_lockout": facade})
        old = replace(_credential(HOUSEHOLD_ID, OWNER_ID), id=uuid4(), created_at=clock.now())
        second_id = b"second synthetic canonical credential"
        second = replace(old, id=uuid4(), credential_id_bytes=second_id,
                         credential_id_sha256=hashlib.sha256(second_id).digest(), rp_id="other.example",
                         origin="https://other.example")
        async with factory() as original:
            await original.webauthn_credentials.insert_in_uow(old)
            await original.webauthn_credentials.insert_in_uow(second)
            legacy_principals = await _legacy_session_surfaces(original, clock)
            await original.commit()
        await InstallationOwnershipReconciler(issued_install.layout.database, factory).reconcile()
        fence = require_installation_fenced(issued_install.layout.database)
        assert fence.reason == "enrolled" and fence.first_operation_id == str(old.id)
        bootstrap = LocalCredentialBootstrapService(services.authentication)
        credential_ids = []
        for factor, secret in (("pin", PIN), ("recovery", RECOVERY_CODE), ("recovery", "unused synthetic recovery code 864209")):
            credential_ids.append(await bootstrap.provision_credential(
                household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, factor=factor, capability="owner_admin", secret=secret,
            ))
        pin_id, code_id, unused_code_id = credential_ids
        old_local = await _old_local_surfaces(factory, services, bootstrap, clock, keys)
        old_canonical = await _old_canonical_challenges(factory, services, clock, keys, old)
        old_action = await _old_action_surface(factory, services, actions, clock)
        phase = getattr(request, "param", "pending_action")
        assert phase in {"pending_action", "completed_action", "prepared_open", "prepared_pending", "prepared_completed"}
        if phase == "completed_action":
            receipt = await asyncio.wait_for(actions.coordinator.complete_post_commit(old_action.claim.claim_id), 10)
            async with factory() as original:
                completed = await original.action_execution_claims.get_by_proposal(old_action.proposal.proposal_id)
                assert completed.state == "succeeded" and completed.receipt_id == receipt.receipt_id
                await actions.coordinator.require_durable_acceptance_in_uow(
                    original, proposal_id=old_action.proposal.proposal_id, grant_id=old_action.grant.grant_id,
                    claim_id=completed.claim_id, provider_name=completed.provider_name, receipt=receipt,
                )
            old_action = replace(old_action, claim=completed, receipt=receipt)
        old_prepared = None
        if phase.startswith("prepared_"):
            old_prepared = await _old_prepared_surface(
                factory, services, actions, clock, keys, legacy_principals[0], old, phase, monkeypatch,
            )
        # Existing verified/consumed timestamps must differ from retirement time.
        # No sleep, real-time expiration or new normal-login claim is involved.
        clock.advance(1)
        scope = scope_from_authenticated_installation(
            intent, enrollment_closure_id=str(old.id), household_id=str(HOUSEHOLD_ID), owner_subject_id=str(OWNER_ID),
            owner_generation=1, profile_version=1, subject_authority_generation=1, execution_provenance="offline_fixture",
        )
        private, public_private = ec.derive_private_key(73, ec.SECP256R1()), ec.derive_private_key(79, ec.SECP256R1())
        jwk, public = _public_jwk(private), _cose_public(public_private)
        run_id, reserved, challenge_id, idempotency = uuid4(), uuid4(), uuid4(), uuid4()
        now, expires = clock.now(), clock.now() + timedelta(seconds=120)
        challenge_bytes = bytes(range(32))
        credential_bytes = b"replacement synthetic canonical credential"
        async with factory() as original:
            snapshot = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(scope, run_id=run_id, recovery_generation=1)
            reservation = OwnerLockoutReservationV1(
                **scope.model_dump(), schema_version="tuntun.owner-lockout.reservation.v1", run_id=str(run_id),
                idempotency_key=str(idempotency), recovery_generation_before=1, recovery_generation_after=2,
                browser_proof_public_key_p256_jwk_json=jwk.decode(), browser_proof_key_sha256=hashlib.sha256(jwk).hexdigest(),
                reserved_credential_id=str(reserved), registration_challenge_id=str(challenge_id),
                rp_id="localhost", origin="http://localhost:8787", capability="owner_admin",
                user_handle_b64=base64.b64encode(hashlib.sha256(f"{HOUSEHOLD_ID}:{OWNER_ID}:1:1".encode()).digest()).decode(),
                retirement_intent=RetirementIntent(snapshot_run_id=str(run_id),
                    snapshot_commitment=authenticator.commitment("auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()),
                    counts=RetirementCounts.from_members(snapshot.members)), created_at=utc_storage(now), expires_at=utc_storage(expires),
            )
            candidate = OwnerLockoutCandidateV1(
                schema_version="tuntun.owner-lockout.candidate.v1", run_id=str(run_id),
                reservation_commitment=authenticator.commitment("auth.owner-lockout.reservation.v1", reservation.canonical()),
                credential_id_bytes_b64=base64.b64encode(credential_bytes).decode(), credential_id_sha256=hashlib.sha256(credential_bytes).hexdigest(),
                public_key_cose_b64=base64.b64encode(public).decode(), public_key_sha256=hashlib.sha256(public).hexdigest(),
                user_handle_b64=reservation.user_handle_b64, initial_sign_count=0, transports=("internal",),
                aaguid=str(UUID(int=0)), attestation_format="none", device_type="single_device", backed_up=False,
                rp_id=reservation.rp_id, origin=reservation.origin, capability="owner_admin", credential_version=1,
                registration_challenge_id=str(challenge_id), registration_challenge_sha256=hashlib.sha256(challenge_bytes).hexdigest(),
                attestation_request_commitment=authenticator.commitment("auth.owner-lockout.fixture-attestation.v1", public),
                verified_at=utc_storage(now), expires_at=utc_storage(expires),
            )
            binding = ActionBinding(
                household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, proposal_id=uuid4(), turn_id=uuid4(), session_id=uuid4(),
                idempotency_key=idempotency, action_name="credential.owner_lockout.replace", resource_type="credential", resource_id=reserved,
                parameter_commitment=authenticator.parameter_commitment(replacement_parameters(reservation, candidate)), policy_version="phase1-v1",
            )
            prepare = binding.model_copy(update={"action_name": "credential.owner_lockout.prepare",
                "parameter_commitment": authenticator.parameter_commitment(reservation.canonical())})
            binding_key, binding_mac = services.authentication.binding_hmac_material(prepare)
            challenge = WebAuthnChallengeRecord(
                id=challenge_id, purpose="owner_recovery", challenge_bytes=challenge_bytes, challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
                public_key_options_json=canonical_mapping_bytes({"challenge": base64.urlsafe_b64encode(challenge_bytes).rstrip(b"=").decode()}),
                binding_json=canonical_bytes(prepare), binding_hmac_key_id=binding_key, binding_hmac=binding_mac,
                snapshot_hmac_key_id=binding_key, snapshot_hmac=bytes(32), household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
                credential_id=reserved, prepared_mutation_id=None, auth_grant_id=None, admin_session_id=None,
                idempotency_key=idempotency, access_mode="loopback", rp_id=reservation.rp_id, origin=reservation.origin,
                capability="owner_admin", owner_generation=1, profile_version=1, session_version=None,
                issued_at=now, expires_at=expires, consumed_at=None,
            )
            challenge = replace(challenge, snapshot_hmac=_challenge_snapshot_hmac(keys.action_parameters.root_key, challenge))
            await original.webauthn_challenges.insert_in_uow(challenge)
            run = OwnerLockoutRun(reservation=reservation, candidate=candidate, binding=binding, factors=None, replacement=None,
                state="candidate_verified", revision=2, updated_at=utc_storage(now), closed_at=None, close_reason=None)
            values = _sealed_run(run, authenticator)
            snapshot_values = {"run_id": str(run_id), "members_json": snapshot.canonical(), "member_count": len(snapshot.members)}
            snapshot_values["integrity_key_id"], snapshot_values["integrity_hmac"] = authenticator.seal("auth.owner-lockout.retirement-snapshot.v1", snapshot_values)
            await original.run_sync(lambda tx: _fixture_insert(tx, "owner_lockout_runs", values))
            await original.run_sync(lambda tx: _fixture_insert(tx, "owner_lockout_retirement_snapshots", snapshot_values))
            await original.commit()
        pin_challenge = await services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID, binding=binding, requested_assurance=AssuranceLevel.PIN_VERIFIED,
        ))
        pin_grant = await services.authentication.verify(AuthenticationResponse(
            challenge_id=pin_challenge.challenge_id, response=PIN, occurred_at=clock.now(),
        ))
        presence = await services.local_presence.issue(LocalConsoleObservation(
            interactive=True, remote=False, ssh_connection=False, os_user_confirmed=True, login_session_id="synthetic-lockout-console",
        ), binding)
        recovery = await services.recovery.consume(pin_grant.grant_id, RECOVERY_CODE, presence, binding)
        async with factory() as original:
            observed_pin, pin_version, code_version, recovery_challenge, events = await original.run_sync(
                lambda tx: _factor_projection(tx, pin_grant.grant_id, code_id, recovery.grant_id),
            )
            assert observed_pin == str(pin_id)
            evidence = OwnerLockoutFactorEvidenceV1(
                schema_version="tuntun.owner-lockout.factors.v1", run_id=str(run_id),
                binding_commitment=authenticator.commitment("auth.owner-lockout.binding.v1", canonical_bytes(binding)),
                pin_grant_id=str(pin_grant.grant_id), pin_credential_id=str(pin_id), pin_credential_version=pin_version,
                presence_receipt_id=str(presence.receipt_id), recovery_code_credential_id=str(code_id), recovery_code_credential_version=code_version,
                recovery_challenge_id=recovery_challenge, recovery_grant_id=str(recovery.grant_id),
                code_consumed_audit_event_id=events[0], grant_issued_audit_event_id=events[1],
                consumed_at=utc_storage(recovery.issued_at), recovery_grant_expires_at=utc_storage(recovery.expires_at),
            )
            run = OwnerLockoutRun.model_validate({**run.model_dump(), "factors": evidence,
                "state": "factors_consumed", "revision": 3, "updated_at": utc_storage(clock.now())}, strict=True)
            values = _sealed_run(run, authenticator)
            await original.run_sync(lambda tx: _fixture_factor_update(tx, values))
            assert await original.owner_lockout.load_in_uow(run_id) == run
            await original.commit()
        committer = OwnerLockoutReplacementCommitter(
            factory, clock, ClosedEnrollmentAuthority(issued_install.layout, factory, execution_provenance="offline_fixture"),
            services.authentication, OwnerLockoutFinishProofVerifier(), AsyncAuditLedger(audit_chain), PrivateCommitmentService(keys.audit_payload),
        )
        counters = {"factors": 0, "replacement": 0}
        pending = SqlOwnerLockoutRepository.require_factors_and_challenge_in_uow
        insert = SqlWebAuthnCredentialRepository.insert_in_uow
        async def count_pending(repository, *args, **kwargs):
            counters["factors"] += 1
            return await pending(repository, *args, **kwargs)
        async def count_insert(repository, record):
            if record.id == reserved:
                counters["replacement"] += 1
            return await insert(repository, record)
        monkeypatch.setattr(SqlOwnerLockoutRepository, "require_factors_and_challenge_in_uow", count_pending)
        monkeypatch.setattr(SqlWebAuthnCredentialRepository, "insert_in_uow", count_insert)
        yield LockoutCase(factory, clock, authenticator, services, committer, run, private,
                         (old.id, second.id), pin_id, code_id, unused_code_id, legacy_principals,
                         old_local, old_canonical, actions, old_action, old_prepared, counters)
    except BaseException as error:
        primary = error
        raise
    finally:
        await _close_fixture(custody, primary)
```

## Smallest connected finish, rollback and historical replay tests

Create `tests/integration/storage/test_owner_lockout_transaction.py` with this
module, then append the earlier exact unknown-commit/expiry and readback-setup
tests. The two existing appendices remain mandatory for migration and lower local
grant coverage; these tests do not replace the remaining wider consumer/race matrix.

```python
from __future__ import annotations

import asyncio
import hashlib
from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest, AuthenticationResponse
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnCredentialRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.storage_time import utc_storage

from tests.integration.storage.test_owner_recovery_runtime import HOUSEHOLD_ID, OWNER_ID, PIN
from tests.owner_lockout_support import _sealed_run, _settle_worker, _tracked_worker
from tuntun_core.services.actions.executor import PreparedExternalExecution
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRun

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _finish(case):
    return await asyncio.wait_for(case.committer.finish(case.run_id, case.proof), timeout=10)


async def _retained_factors(case):
    async with case.factory() as original:
        return await original.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT * FROM auth_credentials WHERE id IN (?,?,?) ORDER BY id",
            tuple(str(value) for value in (case.pin_id, case.code_id, case.unused_code_id)),
        ).fetchall()))


async def test_internal_finish_retires_actual_old_authority_and_preserves_owner_factors(lockout_case):
    case = lockout_case
    before = dict(await case.snapshot())
    retained = await _retained_factors(case)
    assert len(retained) == 3
    result = await _finish(case)
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert await case.canonical_counts() == (1, 1, 2)
    after = dict(await case.snapshot())
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert await _retained_factors(case) == retained
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    async with case.factory() as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await original.admin_sessions.require_principal_in_uow(case.legacy_principals[0], case.clock.now())
        with pytest.raises(PermissionError, match="^lan_session_authority_required$"):
            await original.lan_admin_sessions.require_current_in_uow(
                case.legacy_principals[2].admin_session_id, origin_generation=1, now=case.clock.now(),
            )
        sessions = await original.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT auth_grant_id,session_version,revoked_at FROM admin_sessions ORDER BY id",
        ).fetchall()))
        assert sessions == ((None, 2, utc_storage(case.clock.now())),) * 3
        proof = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT token_sha256,current_nonce_sha256,revoked_at FROM loopback_session_proofs",
        ).one()))
        assert proof == (b"t" * 32, b"n" * 32, utc_storage(case.clock.now()))
        old_rows = await original.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT id,credential_id_sha256,credential_version,revoked_at FROM webauthn_credentials "
            "WHERE id IN (?,?) ORDER BY id", tuple(str(value) for value in case.old_ids),
        ).fetchall()))
        assert len(old_rows) == 2
        for _, digest, version, retired_at in old_rows:
            assert version == 2 and retired_at == utc_storage(case.clock.now())
            with pytest.raises(PermissionError, match="^webauthn_credential_not_active$"):
                await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(digest, now=case.clock.now())
        for grant in (case.run.factors.pin_grant_id, case.run.factors.recovery_grant_id):
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                await case.services.authentication.require_consumed_context_in_uow(original, UUID(grant), case.run.binding)
        with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
            await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "owner_recovery", bytes.fromhex(case.run.candidate.registration_challenge_sha256), now=case.clock.now(),
            )
        await original.rollback()
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


async def test_old_local_surfaces_deny_and_preserve_original_terminal_history(lockout_case):
    case, old = lockout_case, lockout_case.old_local
    assert old.created_at < utc_storage(case.clock.now())
    await _finish(case)
    before = await case.snapshot()
    # These are the actual service entry points. The open PIN challenge had a
    # valid retained credential; denial must come from its retired challenge.
    with pytest.raises(PermissionError, match="^authentication_challenge_not_open$"):
        await case.services.authentication.verify(AuthenticationResponse(
            challenge_id=old.open_pin.challenge_id, response=PIN, occurred_at=case.clock.now(),
        ))
    with pytest.raises(PermissionError, match="^local_credential_required$"):
        await case.services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID, binding=old.open_passkey.binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        ))
    async with case.factory() as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.consume_in_uow(original, old.unused_pin.grant_id, old.unused_pin.binding)
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(original, old.consumed_pin.grant_id, old.consumed_pin.binding)
        with pytest.raises(PermissionError, match="^local_presence_receipt_consumed$"):
            await case.services.local_presence.consume_verified_in_uow(original, old.presence)
        def history(tx):
            open_rows = tuple(tuple(tx.exec_driver_sql(
                "SELECT state,verified_at FROM authentication_challenges WHERE id=?", (str(challenge.challenge_id),),
            ).one()) for challenge in (old.open_pin, old.open_passkey))
            terminal = tuple(tuple(tx.exec_driver_sql(
                "SELECT c.state,c.verified_at,g.consumed_at,g.revoked_at FROM authentication_grants g "
                "JOIN authentication_challenges c ON c.id=g.challenge_id WHERE g.id=?", (str(grant.grant_id),),
            ).one()) for grant in (old.unused_pin, old.consumed_pin))
            passkey = tuple(tx.exec_driver_sql(
                "SELECT active,version,revoked_at FROM auth_credentials WHERE id=?", (str(old.passkey_id),),
            ).one())
            presence = tx.exec_driver_sql("SELECT consumed_at FROM local_presence_receipts WHERE id=?", (str(old.presence.receipt_id),)).scalar_one()
            return open_rows, terminal, passkey, presence
        open_rows, terminal, passkey, presence = await original.run_sync(history)
        retired_at = utc_storage(case.clock.now())
        assert open_rows == (("denied", retired_at),) * 2
        assert terminal == (("verified", old.created_at, None, retired_at),
                            ("verified", old.created_at, old.created_at, retired_at))
        assert passkey == (0, 1, retired_at)
        assert presence == retired_at
        await original.rollback()
    assert await case.snapshot() == before


@pytest.mark.parametrize("boundary", ["retirement", "credential", "epoch", "audit"])
async def test_internal_finish_failure_rolls_back_every_replacement_effect(lockout_case, monkeypatch, boundary):
    case = lockout_case
    before = await case.snapshot()
    primary = RuntimeError(f"synthetic_failure_after_{boundary}")
    if boundary == "retirement":
        target, name = SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow"
    elif boundary == "credential":
        target, name = SqlWebAuthnCredentialRepository, "insert_in_uow"
    elif boundary == "epoch":
        target, name = SqlOwnerLockoutRepository, "advance_recovery_generation_in_uow"
    else:
        target, name = AsyncAuditLedger, "append"
    real = getattr(target, name)
    async def fail_after_actual_effect(instance, *args, **kwargs):
        await real(instance, *args, **kwargs)
        raise primary
    with monkeypatch.context() as injection:
        injection.setattr(target, name, fail_after_actual_effect)
        with pytest.raises(RuntimeError) as caught:
            await _finish(case)
        assert caught.value is primary
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    # Same original run/code-consumption record remains usable; the final grant's
    # attempted consume was rolled back, no new reservation or code is created.
    result = await _finish(case)
    assert result.state == "replacement_committed"
    assert await case.canonical_counts() == (1, 1, 2)


async def test_deadline_crossing_after_real_grant_consume_rolls_back(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    consume = LocalAuthenticationService.consume_in_uow
    async def consume_then_cross_deadline(service, original, grant_id, binding):
        result = await consume(service, original, grant_id, binding)
        if grant_id == case.run.recovery_grant_id:
            case.clock.advance(121)
        return result
    with monkeypatch.context() as injection:
        injection.setattr(LocalAuthenticationService, "consume_in_uow", consume_then_cross_deadline)
        with pytest.raises(PermissionError, match="^owner_lockout_original_deadline_elapsed$"):
            await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0


async def test_later_grant_consumption_time_is_not_predated_by_retirement(lockout_case, monkeypatch):
    case = lockout_case
    consume = LocalAuthenticationService.consume_in_uow
    async def advance_then_consume(service, original, grant_id, binding):
        if grant_id == case.run.recovery_grant_id:
            case.clock.advance(1)
        return await consume(service, original, grant_id, binding)
    with monkeypatch.context() as injection:
        injection.setattr(LocalAuthenticationService, "consume_in_uow", advance_then_consume)
        await _finish(case)
    async with case.factory() as original:
        observed = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT g.consumed_at,g.revoked_at,r.retired_at FROM authentication_grants g "
            "JOIN owner_lockout_retirement_receipts r ON r.run_id=? WHERE g.id=?",
            (str(case.run_id), case.run.factors.recovery_grant_id),
        ).one()))
    assert observed == (utc_storage(case.clock.now()),) * 3


async def test_historical_replay_after_expiry_and_normal_authority_movement_has_no_writes(lockout_case):
    case = lockout_case
    first = await _finish(case)
    case.clock.advance(121)
    async with case.factory() as original:
        await original.webauthn_credentials.update_sign_count_in_uow(
            first.replacement_credential_id, current_sign_count=0, new_sign_count=1, now=case.clock.now(),
        )
        await original.commit()
    # Real new PIN grant is unrelated later authority, not a fabricated login or
    # qualification; historical replay must not apply immediate global selectors.
    challenge = await case.services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=case.run.binding, requested_assurance=AssuranceLevel.PIN_VERIFIED,
    ))
    new_grant = await case.services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id, response=PIN, occurred_at=case.clock.now(),
    ))
    assert str(new_grant.grant_id) != case.run.factors.pin_grant_id
    before = await case.snapshot()
    assert await _finish(case) == first
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


async def test_exact_frozen_prior_member_change_denies_without_writes(lockout_case):
    case = lockout_case
    async with case.factory() as original:
        await original.webauthn_credentials.revoke_in_uow(case.old_ids[0], HOUSEHOLD_ID, revoked_at=case.clock.now())
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_prior_authority_changed$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_run_mac_change_denies_without_consuming_final_grant(lockout_case):
    case = lockout_case
    async with case.factory() as original:
        await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE owner_lockout_runs SET integrity_hmac=? WHERE id=?", (bytes(32), str(case.run_id)),
        ).rowcount)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_record_authentication_failed$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_two_finishers_busy_then_exact_same_run_retry_converges(lockout_case, monkeypatch):
    case = lockout_case
    entered, release = asyncio.Event(), asyncio.Event()
    real = SqlOwnerLockoutRepository.require_no_inflight_owner_claims_in_uow
    async def pause_in_original(repository, scope):
        await real(repository, scope)
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=10)
    with monkeypatch.context() as injection:
        injection.setattr(SqlOwnerLockoutRepository, "require_no_inflight_owner_claims_in_uow", pause_in_original)
        first = asyncio.create_task(_finish(case))
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            with pytest.raises(PermissionError, match="^ownership_busy$"):
                await _finish(case)
        except BaseException as error:
            primary = error
            raise
        finally:
            release.set()
            try:
                result = await asyncio.wait_for(first, timeout=10)
            except BaseException as cleanup:
                if primary is None:
                    raise
                primary.add_note(f"lockout_finisher_cleanup:{type(cleanup).__name__}")
    before = await case.snapshot()
    assert await _finish(case) == result
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.replacement_insert_calls == 1


async def test_cancellation_after_epoch_write_rolls_back_original_before_observer(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    entered, release = asyncio.Event(), asyncio.Event()
    real = SqlOwnerLockoutRepository.advance_recovery_generation_in_uow
    async def pause_after_epoch(repository, *args, **kwargs):
        await real(repository, *args, **kwargs)
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=10)
    with monkeypatch.context() as injection:
        injection.setattr(SqlOwnerLockoutRepository, "advance_recovery_generation_in_uow", pause_after_epoch)
        pending = asyncio.create_task(case.committer.finish(case.run_id, case.proof))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(pending, timeout=10)
        finally:
            release.set()
            if not pending.done():
                pending.cancel()
                try:
                    await asyncio.wait_for(pending, timeout=10)
                except asyncio.CancelledError:
                    pass
    # Opening this real observer would fail/hang if original writer custody had
    # escaped; additionally compare every durable row to the pre-finish image.
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_qualified_terminal_state_without_real_qualification_denies_as_history(lockout_case):
    case = lockout_case
    await _finish(case)
    async with case.factory() as original:
        committed = await original.owner_lockout.load_in_uow(case.run_id)
        # Negative storage seed only: no qualification or login-evidence writer
        # is invoked, and this state must never be accepted as a completed drill.
        invalid = OwnerLockoutRun.model_validate({**committed.model_dump(),
            "state": "replacement_login_verified", "revision": 5}, strict=True)
        values = _sealed_run(invalid, case.authenticator)
        await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE owner_lockout_runs SET state=?,revision=?,integrity_key_id=?,integrity_hmac=? WHERE id=?",
            (values["state"], values["revision"], values["integrity_key_id"], values["integrity_hmac"], str(case.run_id)),
        ).rowcount)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_qualification_missing$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


@pytest.mark.parametrize("collision", ["credential_id", "public_key"])
async def test_existing_credential_material_collision_denies_before_retirement(lockout_case, collision):
    case = lockout_case
    copied = replace(case.run.candidate.canonical_record(case.run.reservation, case.clock.now()), id=uuid4())
    if collision == "public_key":
        other_id = b"separate credential id with reused candidate public key"
        copied = replace(copied, credential_id_bytes=other_id, credential_id_sha256=hashlib.sha256(other_id).digest())
    async with case.factory() as original:
        await original.webauthn_credentials.insert_in_uow(copied)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_replacement_credential_collision$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0


async def test_retirement_wins_denies_real_pending_claim_and_proposal_consumers(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    await _finish(case)
    before = await case.snapshot()
    async with case.factory() as original:
        # Authentication is genuine: this loader verifies the immutable claim
        # MAC. Retirement does not invent a subject-revoked claim disposition.
        assert await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id) == old.claim
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await case.actions.proposals.require_pending_current_in_uow(
                original, old.proposal.proposal_id, old.grant.binding,
            )
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        with pytest.raises(PermissionError, match="^action_execution_claim_authority_mismatch$"):
            await original.action_execution_claims.claim(
                proposal_id=old.proposal.proposal_id, grant_id=old.grant.grant_id,
                provider_name=old.claim.provider_name, now=case.clock.now(),
            )
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(
                original, old.grant.grant_id, old.grant.binding,
            )
        projection = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT status,execution_receipt_id,authority_retired_at FROM action_proposals WHERE id=?",
            (str(old.proposal.proposal_id),),
        ).one()))
        assert projection == ("pending", None, utc_storage(case.clock.now()))
        await original.rollback()
    # The same authentic encrypted draft/source idempotency path also denies.
    with pytest.raises(PermissionError, match="^owner_authority_retired$"):
        await case.actions.proposals.stage(old.draft, old.context)
    assert await case.snapshot() == before


@pytest.mark.parametrize("state", ["sent", "ambiguous"])
async def test_authenticated_prior_sent_or_ambiguous_claim_blocks_finish_without_writes(lockout_case, state):
    case, old = lockout_case, lockout_case.old_action
    async with case.factory() as original:
        # This positive transition traverses the real proposal, exact binding,
        # consumed local grant, expiry and assurance checks in this same writer.
        transitioned = await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        assert transitioned.state == "sent" and transitioned.sent_at == case.clock.now()
        if state == "ambiguous":
            transitioned, changed = await original.action_execution_claims.mark_ambiguous_once(
                old.claim.claim_id, case.clock.now(),
            )
            assert changed and transitioned.state == "ambiguous"
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0
    async with case.factory() as original:
        assert await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id) == transitioned
        assert await original.owner_lockout.load_in_uow(case.run_id) == case.run


async def test_rolled_back_sent_transition_preserves_pending_claim_then_retirement_wins(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    before = await case.snapshot()
    async with case.factory() as original:
        sent = await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        assert sent.state == "sent"
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert await case.snapshot() == before
    await _finish(case)
    async with case.factory() as original:
        assert await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id) == old.claim
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        await original.rollback()


async def test_coordinator_pending_retry_rechecks_real_retired_authority(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    before = await case.snapshot()
    async with case.factory() as original:
        retry = await case.actions.coordinator.execute_in_uow(
            original, old.proposal.proposal_id, old.grant.grant_id,
        )
        assert type(retry) is PreparedExternalExecution and not retry.claim_created
        assert retry.claim_id == old.claim.claim_id
        await original.rollback()
    assert await case.snapshot() == before
    await _finish(case)
    before = await case.snapshot()
    async with case.factory() as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.actions.coordinator.execute_in_uow(
                original, old.proposal.proposal_id, old.grant.grant_id,
            )
        await original.rollback()
    with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
        await asyncio.wait_for(case.actions.coordinator.complete_post_commit(old.claim.claim_id), 10)
    assert case.actions.endpoint.calls == []
    assert await case.snapshot() == before


@pytest.mark.parametrize("lockout_case", ["completed_action"], indirect=True)
async def test_completed_exact_action_replays_after_retirement_without_live_grant_or_writes(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    assert old.receipt is not None and old.claim.state == "succeeded"
    assert len(case.actions.endpoint.calls) == 1
    history = dict(await case.snapshot())
    await _finish(case)
    retired = dict(await case.snapshot())
    for table in ("action_execution_claims", "action_receipts", "action_proposals"):
        assert retired[table] == history[table]
    async with case.factory() as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(original, old.grant.grant_id, old.grant.binding)
        assert await case.actions.coordinator.execute_in_uow(
            original, old.proposal.proposal_id, old.grant.grant_id,
        ) == old.receipt
        await case.actions.coordinator.require_durable_acceptance_in_uow(
            original, proposal_id=old.proposal.proposal_id, grant_id=old.grant.grant_id,
            claim_id=old.claim.claim_id, provider_name=old.claim.provider_name, receipt=old.receipt,
        )
        await original.rollback()
    assert await asyncio.wait_for(case.actions.coordinator.complete_post_commit(old.claim.claim_id), 10) == old.receipt
    assert await case.snapshot() == tuple(retired.items())
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lockout_case", ["completed_action"], indirect=True)
async def test_retired_completed_replay_still_requires_authentic_receipt(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    await _finish(case)
    async with case.factory() as original:
        assert await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
            (bytes(32), str(old.receipt.receipt_id)),
        ).rowcount) == 1
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^action_receipt_authentication_failed$"):
        await asyncio.wait_for(case.actions.coordinator.execute(old.proposal.proposal_id, old.grant.grant_id), 10)
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lost_response", [False, True])
async def test_durable_sent_wins_before_finish_and_ambiguous_remains_blocking(lockout_case, lost_response):
    case, old = lockout_case, lockout_case.old_action
    endpoint = case.actions.endpoint
    endpoint.pause, endpoint.fail_after_send = True, lost_response
    worker = _tracked_worker(case.factory, case.actions.coordinator.complete_post_commit(old.claim.claim_id))
    primary = None
    try:
        await asyncio.wait_for(endpoint.entered.wait(), 10)
        assert len(endpoint.observed) == 1 and endpoint.observed[0].state == "sent"
        before = await case.snapshot()
        with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
            await _finish(case)
        assert await case.snapshot() == before
        assert await case.canonical_counts() == (0, 0, 1)
        endpoint.release.set()
        if lost_response:
            with pytest.raises(PermissionError, match="^execution_ambiguous_requires_reconciliation$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)
            async with case.factory() as original:
                ambiguous = await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
                assert ambiguous.state == "ambiguous" and ambiguous.receipt_id is None
            before = await case.snapshot()
            with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
                await _finish(case)
            assert await case.snapshot() == before
        else:
            receipt = await asyncio.wait_for(asyncio.shield(worker), 10)
            async with case.factory() as original:
                succeeded = await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
                assert succeeded.state == "succeeded" and succeeded.receipt_id == receipt.receipt_id
        assert len(endpoint.calls) == 1 and case.replacement_insert_calls == 0
    except BaseException as error:
        primary = error
        raise
    finally:
        await _settle_worker(case.factory, worker, endpoint.release, primary)


async def test_retirement_commits_before_waiting_completion_opens_its_writer(lockout_case, monkeypatch):
    from contextlib import asynccontextmanager
    from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

    case, old = lockout_case, lockout_case.old_action
    coordinator_scope = case.actions.coordinator._scope
    entered, release = asyncio.Event(), asyncio.Event()
    real_open = AtomicMutationScope.open
    opened = []

    @asynccontextmanager
    async def pause_before_original(scope):
        if scope is coordinator_scope:
            entered.set()
            await asyncio.wait_for(release.wait(), 10)
        async with real_open(scope) as original:
            if scope is coordinator_scope:
                opened.append(original)
            yield original

    primary = None
    with monkeypatch.context() as injection:
        injection.setattr(AtomicMutationScope, "open", pause_before_original)
        worker = _tracked_worker(case.factory, case.actions.coordinator.complete_post_commit(old.claim.claim_id))
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert opened == []  # No competing SQL original yet: retirement wins.
            await _finish(case)
            before = await case.snapshot()
            release.set()
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)
            assert len(opened) == 1 and opened[0].terminal_release_complete
            assert opened[0].transaction_outcome.state == "rolled_back"
            assert await case.snapshot() == before
            assert case.actions.endpoint.calls == []
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)
```

Append these prepared-mutation cases to the same module. The private raw reader
is used only to compare persisted history; all positive staging, execution and
reconciliation calls use production coordinators and their authority consumers.

```python
async def _prepared_history(case):
    old = case.old_prepared
    assert old is not None
    async with case.factory() as original:
        return await original.prepared_mutations._lock_by_scope_raw(
            old.context.principal.admin_session_id, old.idempotency_key,
        )


@pytest.mark.parametrize("lockout_case", ["prepared_open", "prepared_pending"], indirect=True)
async def test_genuine_prepared_work_is_fenced_without_restoring_retired_authority(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is None
    assert old.record.state in {"open", "external_pending"}
    assert await _prepared_history(case) == old.record
    await _finish(case)
    retired = replace(old.record, authority_retired_at=case.clock.now())
    assert await _prepared_history(case) == retired
    before = await case.snapshot()
    async with case.factory() as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await old.authority.require_current_in_uow(original, old.context, case.clock.now())
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.prepared_mutations.require_for_session(
                old.prepared.id, old.context.principal.admin_session_id, old.idempotency_key,
                now=case.clock.now(),
            )
    for idempotency in (old.idempotency_key, uuid4()):
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await asyncio.wait_for(old.coordinator.prepare(old.context, old.intent, idempotency), 10)
    # Open records are denied by the real prepared repository first. Existing
    # external_pending records remain readable, but cannot start a new send.
    reason = "owner_authority_retired" if old.record.state == "open" else "current_owner_authority_required"
    with pytest.raises(PermissionError, match=f"^{reason}$"):
        await asyncio.wait_for(old.coordinator.execute(
            old.context, old.intent, old.idempotency_key, old.grant.grant_id,
        ), 10)
    if old.record.state == "external_pending":
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await asyncio.wait_for(case.actions.coordinator.complete_post_commit(old.record.claim_id), 10)
    assert case.actions.endpoint.calls == []
    assert await case.snapshot() == before
    assert await _prepared_history(case) == retired


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_completed_external_pending_reconciles_only_metadata_after_retirement(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    assert old.record.state == "external_pending" and old.record.receipt_id is None
    assert len(case.actions.endpoint.calls) == 1
    completed = dict(await case.snapshot())
    replacement = await _finish(case)
    retired = replace(old.record, authority_retired_at=case.clock.now())
    assert await _prepared_history(case) == retired
    before = dict(await case.snapshot())
    for table in ("action_execution_claims", "action_receipts", "webauthn_session_authorities"):
        assert before[table] == completed[table]
    async with case.factory() as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await old.authority.require_current_in_uow(original, old.context, case.clock.now())
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(original, old.grant.grant_id, old.grant.binding)
    case.clock.advance(301)
    assert case.clock.now() > old.record.expires_at
    assert await asyncio.wait_for(old.coordinator.execute(
        old.context, old.intent, old.idempotency_key, old.grant.grant_id,
    ), 10) == old.receipt
    executed = replace(retired, state="executed", receipt_id=old.receipt.receipt_id,
                       executed_at=old.receipt.occurred_at)
    assert await _prepared_history(case) == executed
    after = dict(await case.snapshot())
    assert after["prepared_mutations"] != before["prepared_mutations"]
    assert {key: value for key, value in after.items() if key != "prepared_mutations"} == {
        key: value for key, value in before.items() if key != "prepared_mutations"
    }
    # Both exact owner history and the authenticated lockout effect loader allow
    # only this completed-before-retirement metadata movement. Neither can send.
    assert await asyncio.wait_for(old.coordinator.execute(
        old.context, old.intent, old.idempotency_key, old.grant.grant_id,
    ), 10) == old.receipt
    assert await _finish(case) == replacement
    assert dict(await case.snapshot()) == after
    assert len(case.actions.endpoint.calls) == 1
    assert await case.canonical_counts() == (1, 1, 2)


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_retired_prepared_reconciliation_rejects_receipt_mac_without_metadata_write(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    await _finish(case)
    retired = await _prepared_history(case)
    async with case.factory() as original:
        assert await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
            (bytes(32), str(old.receipt.receipt_id)),
        ).rowcount) == 1
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^action_receipt_authentication_failed$"):
        await asyncio.wait_for(old.coordinator.execute(
            old.context, old.intent, old.idempotency_key, old.grant.grant_id,
        ), 10)
    assert await _prepared_history(case) == retired
    assert retired.state == "external_pending" and retired.receipt_id is None
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_retired_prepared_history_rejects_different_grant_without_writes(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    await _finish(case)
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^prepared_mutation_external_mismatch$"):
        await asyncio.wait_for(old.coordinator.execute(
            old.context, old.intent, old.idempotency_key, uuid4(),
        ), 10)
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1
```

The action cases exercise genuine lower authority, coordinator pending retry,
authenticated completed replay and finite serialized orderings. The pending
claim and approval decision are created before the frozen snapshot through actual
source receipt/proposal/coordinator/consumed grant/claim authority and audit. The
completed-action variant also completes before reservation, so it never accepts
later drift of a frozen pending member. Synthetic device/session rows provide only
relational context; the synthetic endpoint makes no hardware/network/provider
call. It independently observes actual durable sent before its bounded pause.
`ActionSourceEvidenceService` denies its unused provider-origin branch; local
source, acceptance, claim and receipt authentication remain genuine. Retirement-
first pauses before allocating the competing SQL original, then proves that
original sees retirement and rolls back. Sent-first pauses after committed sent
and original release; finish must deny without writes. Tasks are strongly retained
before the first wait, joined/cancelled within ten seconds, and uncertain task
custody prevents fixture factory close or database deletion. Prepared variants add
an explicit synthetic canonical login-history link through the existing insert
helper; they do not claim a real login, attestation, DPoP or qualification. Actual
production current-owner/session/credential checks, profile mapper, source audit,
encrypted display and owner coordinator produce prepared rows before reservation.
The completed variant finishes its actual authenticated claim/receipt pipeline
before reservation, with only owner metadata left external_pending. After
retirement, exact receipt reconciliation may change only that metadata, preserves
the marker and is accepted by the exact lockout committed-effect reader. No
profile export artifact or restored live authority is claimed.

ROOT-only finite initial connected gate (after source preflight; not authorization):

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/storage/test_owner_lockout_transaction.py::test_internal_finish_retires_actual_old_authority_and_preserves_owner_factors \
  tests/integration/storage/test_owner_lockout_transaction.py::test_old_local_surfaces_deny_and_preserve_original_terminal_history \
  tests/integration/storage/test_owner_lockout_transaction.py::test_internal_finish_failure_rolls_back_every_replacement_effect \
  tests/integration/storage/test_owner_lockout_transaction.py::test_deadline_crossing_after_real_grant_consume_rolls_back \
  tests/integration/storage/test_owner_lockout_transaction.py::test_later_grant_consumption_time_is_not_predated_by_retirement \
  tests/integration/storage/test_owner_lockout_transaction.py::test_historical_replay_after_expiry_and_normal_authority_movement_has_no_writes \
  tests/integration/storage/test_owner_lockout_transaction.py::test_exact_frozen_prior_member_change_denies_without_writes \
  tests/integration/storage/test_owner_lockout_transaction.py::test_run_mac_change_denies_without_consuming_final_grant \
  tests/integration/storage/test_owner_lockout_transaction.py::test_successful_commit_with_lost_response_reconciles_after_ceremony_expiry \
  tests/integration/storage/test_owner_lockout_transaction.py::test_readback_setup_failure_preserves_original_commit_error \
  tests/integration/storage/test_owner_lockout_transaction.py::test_two_finishers_busy_then_exact_same_run_retry_converges \
  tests/integration/storage/test_owner_lockout_transaction.py::test_cancellation_after_epoch_write_rolls_back_original_before_observer \
  tests/integration/storage/test_owner_lockout_transaction.py::test_qualified_terminal_state_without_real_qualification_denies_as_history \
  tests/integration/storage/test_owner_lockout_transaction.py::test_existing_credential_material_collision_denies_before_retirement \
  tests/integration/storage/test_owner_lockout_transaction.py::test_retirement_wins_denies_real_pending_claim_and_proposal_consumers \
  tests/integration/storage/test_owner_lockout_transaction.py::test_authenticated_prior_sent_or_ambiguous_claim_blocks_finish_without_writes \
  tests/integration/storage/test_owner_lockout_transaction.py::test_rolled_back_sent_transition_preserves_pending_claim_then_retirement_wins \
  tests/integration/storage/test_owner_lockout_transaction.py::test_coordinator_pending_retry_rechecks_real_retired_authority \
  tests/integration/storage/test_owner_lockout_transaction.py::test_completed_exact_action_replays_after_retirement_without_live_grant_or_writes \
  tests/integration/storage/test_owner_lockout_transaction.py::test_retired_completed_replay_still_requires_authentic_receipt \
  tests/integration/storage/test_owner_lockout_transaction.py::test_durable_sent_wins_before_finish_and_ambiguous_remains_blocking \
  tests/integration/storage/test_owner_lockout_transaction.py::test_retirement_commits_before_waiting_completion_opens_its_writer \
  tests/integration/storage/test_owner_lockout_transaction.py::test_genuine_prepared_work_is_fenced_without_restoring_retired_authority \
  tests/integration/storage/test_owner_lockout_transaction.py::test_completed_external_pending_reconciles_only_metadata_after_retirement \
  tests/integration/storage/test_owner_lockout_transaction.py::test_retired_prepared_reconciliation_rejects_receipt_mac_without_metadata_write \
  tests/integration/storage/test_owner_lockout_transaction.py::test_retired_prepared_history_rejects_different_grant_without_writes
```

Expected: 34 selected cases pass, without real provider/native interaction; all originals
are terminal before the next observer. The bound is 180 seconds for the command,
10 seconds for each finish. A fixture/collection failure is not a behavioral RED.

## Concrete stored-schema builder

The following body supplies Task 1's new-table DDL in
`0026_owner_lockout_transaction.py`; combine it with the earlier exact revision
constants and additive-marker helpers. These are stored-type checks; strict
application input validation remains independently mandatory.

```python
from alembic import op


def _uuid(name: str, *, nullable: bool = False, reference: str = "", unique: bool = False) -> str:
    shape = (
        f"typeof({name})='text' AND length({name})=36 "
        f"AND length(CAST({name} AS BLOB))=36 "
        f"AND substr({name},9,1)='-' AND substr({name},14,1)='-' "
        f"AND substr({name},19,1)='-' AND substr({name},24,1)='-' "
        f"AND length(replace({name},'-',''))=32 "
        f"AND replace({name},'-','') NOT GLOB '*[^0-9a-f]*' "
        f"AND replace({name},'-','')<>'00000000000000000000000000000000'"
    )
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    suffix = ("" if nullable else " NOT NULL") + (f" REFERENCES {reference}" if reference else "")
    suffix += " UNIQUE" if unique else ""
    return f"{name} TEXT{suffix} CHECK({check})"


def _blob(name: str, low: int, high: int, *, nullable: bool = False) -> str:
    shape = f"typeof({name})='blob' AND length({name}) BETWEEN {low} AND {high}"
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    return f"{name} BLOB{' NOT NULL' if not nullable else ''} CHECK({check})"


def _text(name: str, low: int, high: int, *, nullable: bool = False) -> str:
    shape = f"typeof({name})='text' AND length(CAST({name} AS BLOB)) BETWEEN {low} AND {high}"
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    return f"{name} TEXT{' NOT NULL' if not nullable else ''} CHECK({check})"


def _time(name: str, *, nullable: bool = False) -> str:
    shape = (
        f"typeof({name})='text' AND length({name})=27 AND length(CAST({name} AS BLOB))=27 "
        f"AND {name} GLOB '????-??-??T??:??:??.??????Z'"
    )
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    return f"{name} TEXT{' NOT NULL' if not nullable else ''} CHECK({check})"


def _positive(name: str, *, minimum: int = 1, maximum: int = 9223372036854775807) -> str:
    return (
        f"{name} INTEGER NOT NULL CHECK(typeof({name})='integer' "
        f"AND {name} BETWEEN {minimum} AND {maximum})"
    )


def _create(name: str, columns: list[str], constraints: list[str]) -> None:
    op.execute(f"CREATE TABLE {name} (" + ",".join(columns + constraints) + ")")


def _integrity() -> list[str]:
    return [_text("integrity_key_id", 1, 128), _blob("integrity_hmac", 32, 32)]


def _scope_columns() -> list[str]:
    return [
        _uuid("installation_epoch_id"),
        _uuid("household_id", reference="households(id)"),
        _uuid("owner_subject_id", reference="subjects(id)"),
    ]


def _create_lockout_tables() -> None:
    _create("owner_admin_recovery_epochs", [
        _uuid("household_id", reference="households(id)"),
        _uuid("owner_subject_id", reference="subjects(id)"),
        _positive("owner_admin_recovery_generation"),
    ], ["PRIMARY KEY(household_id,owner_subject_id)"])
    connection = op.get_bind()
    invalid = connection.exec_driver_sql(
        "SELECT 1 FROM current_owner_authority o LEFT JOIN subjects s "
        "ON s.id=o.subject_id AND s.household_id=o.household_id "
        "WHERE s.id IS NULL OR s.profile_class<>'owner' OR s.active<>1 "
        "OR s.revoked_at IS NOT NULL OR typeof(o.owner_generation)<>'integer' "
        "OR o.owner_generation<1 OR typeof(s.authority_generation)<>'integer' "
        "OR s.authority_generation<1 OR typeof(s.version)<>'integer' OR s.version<1 LIMIT 1"
    ).first()
    if invalid is not None:
        raise RuntimeError("owner_lockout_current_owner_invalid")
    op.execute(
        "INSERT INTO owner_admin_recovery_epochs "
        "(household_id,owner_subject_id,owner_admin_recovery_generation) "
        "SELECT household_id,subject_id,1 FROM current_owner_authority"
    )
    _create("owner_lockout_runs", [
        _uuid("id"), _uuid("idempotency_key"), *_scope_columns(),
        _positive("owner_generation"), _positive("profile_version"),
        _positive("subject_authority_generation"), _positive("recovery_generation_before"),
        _positive("recovery_generation_after"), _blob("browser_proof_key_sha256", 32, 32),
        _uuid("reserved_credential_id", unique=True),
        _uuid("registration_challenge_id", reference="webauthn_challenges(id)", unique=True),
        _blob("reservation_json", 1, 32768), _blob("candidate_json", 1, 32768, nullable=True),
        _blob("binding_json", 1, 8192, nullable=True),
        _uuid("recovery_grant_id", nullable=True, reference="authentication_grants(id)", unique=True),
        _blob("factor_evidence_json", 1, 16384, nullable=True),
        _blob("replacement_evidence_json", 1, 16384, nullable=True),
        _text("state", 1, 32), _positive("revision"),
        _time("created_at"), _time("expires_at"), _time("updated_at"),
        _time("closed_at", nullable=True), _text("close_reason", 1, 32, nullable=True),
        *_integrity(),
    ], [
        "PRIMARY KEY(id)",
        "UNIQUE(installation_epoch_id,browser_proof_key_sha256,idempotency_key)",
        "CHECK(recovery_generation_before<9223372036854775807 "
        "AND recovery_generation_after=recovery_generation_before+1)",
        "CHECK(state IN ('reserved','candidate_verified','factors_consumed',"
        "'replacement_committed','replacement_login_verified','cancelled','expired','invalidated'))",
        "CHECK((candidate_json IS NULL)=(binding_json IS NULL))",
        "CHECK((factor_evidence_json IS NULL)=(recovery_grant_id IS NULL))",
        "CHECK(factor_evidence_json IS NULL OR candidate_json IS NOT NULL)",
        "CHECK(replacement_evidence_json IS NULL OR factor_evidence_json IS NOT NULL)",
        "CHECK((state IN ('cancelled','expired','invalidated'))=(closed_at IS NOT NULL))",
        "CHECK((closed_at IS NULL)=(close_reason IS NULL))",
        "CHECK(close_reason IS NULL OR close_reason IN "
        "('user_cancelled','deadline_elapsed','authority_changed','superseded'))",
        "CHECK((state='reserved' AND candidate_json IS NULL AND factor_evidence_json IS NULL "
        "AND replacement_evidence_json IS NULL) OR "
        "(state='candidate_verified' AND candidate_json IS NOT NULL AND factor_evidence_json IS NULL "
        "AND replacement_evidence_json IS NULL) OR "
        "(state='factors_consumed' AND factor_evidence_json IS NOT NULL AND replacement_evidence_json IS NULL) OR "
        "(state IN ('replacement_committed','replacement_login_verified') AND replacement_evidence_json IS NOT NULL) OR "
        "(state IN ('cancelled','expired','invalidated') AND replacement_evidence_json IS NULL))",
        "CHECK(created_at<expires_at AND created_at<=updated_at)",
        "CHECK(closed_at IS NULL OR (created_at<=closed_at AND closed_at=updated_at))",
    ])
    op.execute(
        "CREATE UNIQUE INDEX uq_owner_lockout_unfinished ON owner_lockout_runs "
        "(installation_epoch_id,household_id,owner_subject_id) "
        "WHERE state IN ('reserved','candidate_verified','factors_consumed','replacement_committed')"
    )
    op.execute(
        "CREATE INDEX ix_owner_lockout_current ON owner_lockout_runs "
        "(installation_epoch_id,household_id,owner_subject_id,recovery_generation_after,state)"
    )
    op.execute("CREATE INDEX ix_owner_lockout_expiry ON owner_lockout_runs(state,expires_at,id)")
    _create("owner_lockout_retirement_snapshots", [
        _uuid("run_id", reference="owner_lockout_runs(id)"),
        _blob("members_json", 1, 1048576), _positive("member_count", minimum=0, maximum=4096),
        *_integrity(),
    ], ["PRIMARY KEY(run_id)"])
    _create("owner_lockout_retirement_receipts", [
        _uuid("id"), _uuid("run_id", reference="owner_lockout_runs(id)", unique=True),
        _time("retired_at"), _blob("receipt_json", 1, 1048576), *_integrity(),
    ], ["PRIMARY KEY(id)"])
    _create("owner_lockout_login_evidence", [
        _uuid("admin_session_id", reference="admin_sessions(id)"),
        _uuid("run_id", reference="owner_lockout_runs(id)"),
        _uuid("login_challenge_id", reference="webauthn_challenges(id)", unique=True),
        _blob("session_proof_key_sha256", 32, 32), _time("authenticated_at"),
        _blob("evidence_json", 1, 16384), *_integrity(),
    ], ["PRIMARY KEY(admin_session_id)"])
    op.execute(
        "CREATE INDEX ix_owner_lockout_login_run ON owner_lockout_login_evidence(run_id,authenticated_at)"
    )
    _create("owner_lockout_qualifications", [
        _uuid("id"), _uuid("run_id", reference="owner_lockout_runs(id)", unique=True),
        *_scope_columns(), _positive("recovery_generation"),
        _uuid("replacement_credential_id", reference="webauthn_credentials(id)"),
        _uuid("login_challenge_id", reference="webauthn_challenges(id)", unique=True),
        _uuid("login_admin_session_id", reference="admin_sessions(id)", unique=True),
        _time("qualified_at"), _blob("receipt_json", 1, 32768), *_integrity(),
    ], [
        "PRIMARY KEY(id)",
        "UNIQUE(installation_epoch_id,household_id,owner_subject_id,recovery_generation)",
    ])
    op.execute(
        "CREATE INDEX ix_owner_lockout_qualification_scope ON owner_lockout_qualifications "
        "(installation_epoch_id,household_id,owner_subject_id,qualified_at)"
    )
```

Immutable run reservation/candidate/factor semantics are enforced by verified
repository CAS and strict models. Immutable evidence tables additionally get
BEFORE UPDATE/DELETE ABORT triggers; this concrete generator is called after all
tables are created and its exact trigger names are dropped only after the safe
downgrade emptiness gate:

```python
_IMMUTABLE = (
    "owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts",
    "owner_lockout_qualifications",
)

def _protect_immutable() -> None:
    for table in _IMMUTABLE:
        for operation in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER {table}_no_{operation.lower()} BEFORE {operation} ON {table} "
                "BEGIN SELECT RAISE(ABORT,'owner lockout evidence is immutable'); END"
            )
```

Login evidence has no premature DELETE trigger: Task 4 must preserve referenced
evidence while supporting approved bounded pruning of unused expired-session
evidence. Its UPDATE is prohibited, using this exact additional statement in
`_protect_immutable`:

```python
op.execute(
    "CREATE TRIGGER owner_lockout_login_evidence_no_update BEFORE UPDATE "
    "ON owner_lockout_login_evidence BEGIN "
    "SELECT RAISE(ABORT,'owner lockout evidence is immutable'); END"
)
```

No login-evidence writer or pruning implementation is introduced in this slice.

## Complete canonical challenge rebuild and migration entry points

Append this code to the new migration. It copies 0013's established complete
shape, changing only new-purpose alternatives, and deliberately keeps the
candidate `credential_id` without a credential FK. SQL identifiers below are
constant authored values.

```python
_CHALLENGE_COLUMNS = (
    "id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,binding_json,"
    "binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,household_id,"
    "subject_id,credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
    "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,profile_version,"
    "session_version,issued_at,expires_at,consumed_at"
)


def _rebuild_challenges(*, recovery: bool) -> None:
    purposes = "'login','registration','step_up','restore'"
    actions = "'registration','step_up','restore'"
    branch = ""
    if recovery:
        purposes += ",'owner_recovery'"
        actions += ",'owner_recovery'"
        branch = (
            " OR (purpose='owner_recovery' AND subject_id IS NOT NULL "
            "AND credential_id IS NOT NULL AND prepared_mutation_id IS NULL "
            "AND auth_grant_id IS NULL AND admin_session_id IS NULL "
            "AND idempotency_key IS NOT NULL AND access_mode='loopback' "
            "AND capability IS NOT NULL AND capability='owner_admin' AND session_version IS NULL)"
        )
    # Preflight the complete 0025 search schema for incoming challenge FKs;
    # existing 0024 has none. New lockout referencing tables
    # are created only after this rebuild; safe downgrade drops them first.
    op.execute("DROP INDEX ix_webauthn_challenges_subject")
    op.execute("DROP INDEX ix_webauthn_challenges_expiry")
    op.execute(f"""
    CREATE TABLE webauthn_challenges_0026_copy (
        id VARCHAR(36) NOT NULL PRIMARY KEY,
        purpose VARCHAR(16) NOT NULL,
        challenge_bytes BLOB NOT NULL,
        challenge_sha256 BLOB NOT NULL,
        public_key_options_json BLOB NOT NULL,
        binding_json BLOB,
        binding_hmac_key_id VARCHAR(128),
        binding_hmac BLOB,
        snapshot_hmac_key_id VARCHAR(128) NOT NULL,
        snapshot_hmac BLOB NOT NULL,
        household_id VARCHAR(36) NOT NULL REFERENCES households(id),
        subject_id VARCHAR(36) REFERENCES subjects(id),
        credential_id VARCHAR(36),
        prepared_mutation_id VARCHAR(36) REFERENCES prepared_mutations(id),
        auth_grant_id VARCHAR(36) REFERENCES authentication_grants(id),
        admin_session_id VARCHAR(36) REFERENCES admin_sessions(id),
        idempotency_key VARCHAR(36),
        access_mode VARCHAR(16) NOT NULL,
        rp_id VARCHAR(253) NOT NULL,
        origin VARCHAR(512) NOT NULL,
        capability VARCHAR(32),
        owner_generation INTEGER NOT NULL,
        profile_version INTEGER NOT NULL,
        session_version INTEGER,
        issued_at VARCHAR(27) NOT NULL,
        expires_at VARCHAR(27) NOT NULL,
        consumed_at VARCHAR(27),
        CHECK(length(id)=36), CHECK(purpose IN ({purposes})),
        CHECK(length(challenge_bytes)=32), CHECK(length(challenge_sha256)=32),
        CHECK(length(public_key_options_json) BETWEEN 2 AND 16384),
        CHECK(binding_json IS NULL OR length(binding_json) BETWEEN 2 AND 65536),
        CHECK(binding_hmac_key_id IS NULL OR length(binding_hmac_key_id) BETWEEN 1 AND 128),
        CHECK(binding_hmac IS NULL OR length(binding_hmac)=32),
        CHECK(length(snapshot_hmac_key_id) BETWEEN 1 AND 128), CHECK(length(snapshot_hmac)=32),
        CONSTRAINT ck_webauthn_challenge_action_snapshot CHECK(
            (purpose='login' AND binding_json IS NULL AND binding_hmac_key_id IS NULL
             AND binding_hmac IS NULL) OR
            (purpose IN ({actions}) AND binding_json IS NOT NULL
             AND binding_hmac_key_id IS NOT NULL AND binding_hmac IS NOT NULL)
        ),
        CHECK(length(household_id)=36),
        CHECK(subject_id IS NULL OR length(subject_id)=36),
        CHECK(credential_id IS NULL OR length(credential_id)=36),
        CHECK(prepared_mutation_id IS NULL OR length(prepared_mutation_id)=36),
        CHECK(auth_grant_id IS NULL OR length(auth_grant_id)=36),
        CHECK(admin_session_id IS NULL OR length(admin_session_id)=36),
        CHECK(idempotency_key IS NULL OR length(idempotency_key)=36),
        CHECK(access_mode IN ('loopback','lan_https')),
        CHECK(length(rp_id) BETWEEN 1 AND 253), CHECK(length(origin) BETWEEN 1 AND 512),
        CHECK(capability IS NULL OR capability IN ('owner_admin','adult_self_consent','profile_persona')),
        CHECK(owner_generation>=1), CHECK(profile_version>=1),
        CHECK(session_version IS NULL OR session_version>=1), CHECK(issued_at<expires_at),
        CONSTRAINT ck_webauthn_challenge_purpose_binding CHECK(
            (purpose='login' AND subject_id IS NULL AND credential_id IS NULL
             AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL
             AND admin_session_id IS NULL AND idempotency_key IS NULL
             AND capability='owner_admin' AND session_version IS NULL) OR
            (purpose='registration' AND subject_id IS NOT NULL AND credential_id IS NOT NULL
             AND prepared_mutation_id IS NULL AND auth_grant_id IS NOT NULL
             AND admin_session_id IS NOT NULL AND idempotency_key IS NOT NULL
             AND capability IS NOT NULL AND session_version IS NOT NULL) OR
            (purpose='step_up' AND subject_id IS NOT NULL AND credential_id IS NULL
             AND prepared_mutation_id IS NOT NULL AND auth_grant_id IS NULL
             AND admin_session_id IS NOT NULL AND idempotency_key IS NOT NULL
             AND capability='owner_admin' AND session_version IS NOT NULL) OR
            (purpose='restore' AND subject_id IS NOT NULL AND credential_id IS NULL
             AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL
             AND admin_session_id IS NULL AND idempotency_key IS NOT NULL
             AND capability='owner_admin' AND session_version IS NULL)
            {branch}
        ),
        CONSTRAINT uq_webauthn_challenge_hash UNIQUE(purpose,challenge_sha256),
        CONSTRAINT uq_webauthn_challenge_credential_reservation UNIQUE(credential_id)
    )
    """)
    op.execute(
        f"INSERT INTO webauthn_challenges_0026_copy({_CHALLENGE_COLUMNS}) "
        f"SELECT {_CHALLENGE_COLUMNS} FROM webauthn_challenges"
    )
    op.execute("DROP TABLE webauthn_challenges")
    op.execute("ALTER TABLE webauthn_challenges_0026_copy RENAME TO webauthn_challenges")
    op.execute(
        "CREATE INDEX ix_webauthn_challenges_expiry ON webauthn_challenges(purpose,expires_at,consumed_at)"
    )
    op.execute(
        "CREATE INDEX ix_webauthn_challenges_subject ON webauthn_challenges(household_id,subject_id,purpose)"
    )


def upgrade() -> None:
    upgrade_identity_retirement_columns()
    _marker("prepared_mutations", "authority_retired_at")
    _rebuild_challenges(recovery=True)
    _create_lockout_tables()
    _protect_immutable()
    op.execute(
        "CREATE TRIGGER owner_lockout_login_evidence_no_update BEFORE UPDATE "
        "ON owner_lockout_login_evidence BEGIN "
        "SELECT RAISE(ABORT,'owner lockout evidence is immutable'); END"
    )
    if op.get_bind().exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise RuntimeError("owner_lockout_foreign_key_integrity_failed")


def downgrade() -> None:
    connection = op.get_bind()
    checks = (
        "SELECT 1 FROM owner_lockout_runs LIMIT 1",
        "SELECT 1 FROM owner_lockout_retirement_snapshots LIMIT 1",
        "SELECT 1 FROM owner_lockout_retirement_receipts LIMIT 1",
        "SELECT 1 FROM owner_lockout_login_evidence LIMIT 1",
        "SELECT 1 FROM owner_lockout_qualifications LIMIT 1",
        "SELECT 1 FROM owner_admin_recovery_epochs WHERE owner_admin_recovery_generation<>1 LIMIT 1",
        "SELECT 1 FROM webauthn_challenges WHERE purpose='owner_recovery' LIMIT 1",
        "SELECT 1 FROM authentication_grants WHERE revoked_at IS NOT NULL LIMIT 1",
        "SELECT 1 FROM prepared_mutations WHERE authority_retired_at IS NOT NULL LIMIT 1",
        "SELECT 1 FROM action_proposals WHERE authority_retired_at IS NOT NULL LIMIT 1",
    )
    if any(connection.exec_driver_sql(query).first() is not None for query in checks):
        raise RuntimeError("owner_lockout_downgrade_would_restore_authority")
    for table in (
        "owner_lockout_qualifications", "owner_lockout_login_evidence",
        "owner_lockout_retirement_receipts", "owner_lockout_retirement_snapshots",
        "owner_lockout_runs", "owner_admin_recovery_epochs",
    ):
        op.execute(f"DROP TABLE {table}")
    _rebuild_challenges(recovery=False)
    op.execute("ALTER TABLE prepared_mutations DROP COLUMN authority_retired_at")
    downgrade_identity_retirement_columns()
    if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise RuntimeError("owner_lockout_foreign_key_integrity_failed")
```

The login evidence UPDATE trigger appears once in `upgrade`, not both there and
inside `_protect_immutable`; `_protect_immutable` is exactly the generator above.

## Explicit Task 4 follow-on, not completed here

Connect real reserve/candidate verifier, dedicated same-UoW RecoveryService
recorder and actual factor evidence/audit identifiers. Add stale producer narrow
epoch capture/recheck for login-options and local presence; verify existing
assertion/registration/KDF final-writer fences; strengthen every admin-origin
proposal/preparation insertion's current session check before exposure.

Ordinary login retains its own fresh non-exportable key and records exact
replacement/session/challenge evidence in its actual writer. First actual ordinary
`verify_once` DPoP transaction qualifies atomically with nonce/replay state. Both
real family writers independently require current-scope authenticated qualification
in addition to all existing passkey/consent/guardian/privacy requirements. Do not
require historical login session to stay live forever. Tab loss after replacement
uses a new normal login; no recovery key rebinding or second code consumption.

Truthful retired approvals UI, API/CLI surface, normal transport proof token/
nonce/replay store, real onboarding receipt production, and local-owner/Edge
application composition remain separate reviewed work. No first-pair producer or
fake setup receipt is introduced by this plan.

## ROOT dispatch checklist

- [ ] Fully read this plan and reconciliation against adopted designs.
- [ ] Resolve concrete code/preflight completeness before dispatch; do not send an
  implementer only the transaction pseudocode or a bulk-update task.
- [ ] Confirm sole migration/fixture owner and complete actual consumer inventory.
- [ ] Confirm exact internal proof/schema/provenance interfaces and source fixtures.
- [ ] Confirm connected worker returned runtime and the unrelated profile-delete
  search-preflight failure remains outside this slice.
- [ ] Authorize finite ROOT-owned RED/GREEN targets; retain raw outputs and no
  unresolved original custody before each next gate.
- [ ] Accept schema+guards+committer together; no public reachability until Task 4
  and separate owner/Edge decision are complete.
