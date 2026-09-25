# Owner lockout retirement: connected implementation task seams

Source-only follow-up, 2026-09-23. Approved authority is unchanged. Read with
`owner-lockout-retirement-design.md` and `owner-lockout-persistence-design.md` in
this directory. This document refines implementation boundaries; it is not an
additional approval gate. `core/` means `apps/core/src/tuntun_core/`; `migrations/`
means `apps/core/migrations/`. Source locations are the inspected checkout, not
promised future line numbers. No runtime, tests, statics, native, network,
installed-database or Git operation was performed.

## Smallest connected first slice

Implement the additive schema, strict lifecycle readers, all live-consumer guards,
and an internal replacement committer using the real transactional repositories.
Test that connected slice against a private temporary database migrated to head.
Do not expose a recovery route, CLI finish command or qualification claim yet.

The internal entry point accepts `run_id`, not a caller-constructed “verified
replacement” object. It loads the authenticated frozen candidate, factor evidence,
exact retirement intent and generation from the same UoW's run repository. A test
may seed authenticated synthetic run evidence using the repository and synthetic
keys; a production caller cannot bypass the real candidate/factor producers.
The subsequent coordinator connects those producers to this already tested writer.

Preserve `current_owner_authority.owner_generation`, `subjects.version`, and
`subjects.authority_generation`. Only
`owner_admin_recovery_epochs.owner_admin_recovery_generation` advances. The
reason remains concrete: owner/guardian consumers require equality between owner
and subject authority generations (`identity_repositories.py:766`,
`memory_projection.py:282`); local PIN/code validation uses subject authority
generation (`services/auth/local.py:2112`). Neither existing epoch is a safe
credential-retirement counter.

### Important refinement: deny new effects, retain completed history

The earlier retirement document's blanket wording about every prepared loader and
`mark_executed` is too broad. Raw loaders must return retirement metadata, not
erase otherwise authentic completed history. The actual split is:

- A retired grant never returns a live `AuthContext`, including through
  `require_consumed_context_in_uow` or the special self-delete context method.
- Retired preparation/proposal authority cannot prepare, step up, create an
  executable claim, or transition a claim to a new external send.
- An exact authenticated receipt already durable before replacement can still be
  read. A matching `external_pending` preparation may be reconciled to that already
  durable receipt without a fresh provider call, grant consumption or session.
- This exception is a receipt/history validator, never an “allow revoked grant”
  switch on live authentication.

Existing behavior deliberately requires this distinction:
`core/api/mutations.py:367-530` and `:538-604`; tests
`tests/unit/api/test_owner_mutation_coordinator.py:1042` and `:1091` replay or
finalize durable receipts after expiry/authority drift. Its unreceipted external
branch still requires live authority (`:1145`). Preserve these contracts.

## Task 1 — one migration owner, strict record propagation

Coordinate one new linear revision after the actual head, currently
`0023_search_status_lifecycle`. Do not let run-persistence and retirement lanes
each invent a competing head. The migration owner composes the run, narrow epoch,
retirement receipt/membership and later login-evidence tables with these columns:

| Existing table | New nullable column | Meaning |
| --- | --- | --- |
| `authentication_grants` | `revoked_at` | No future live authority, whether unused or consumed. |
| `prepared_mutations` | `authority_retired_at` | No new effect; retain actual lifecycle and evidence. |
| `action_proposals` | `authority_retired_at` | No new action authority; retain signed draft/history. |

Use direct `ALTER TABLE ... ADD COLUMN`, as
`migrations/versions/0022_owner_approval_evidence.py:96-105` explicitly does to
avoid rebuilding unrelated source triggers. Nullable timestamps get strict TEXT,
byte-length/length 27 storage checks and canonical UTC parsing on repository
round trip, matching `0023_search_status_lifecycle.py:22`. Retirement may occur
after expiration; do not impose `revoked_at < expires_at`. Preserve existing
`consumed_at` issuance/expiry constraints and its exact value.

Do not re-encrypt drafts or re-sign existing grant bindings just to add a lifecycle
column. Preserve `0015_owner_action_sessions` incoming FKs and immutable scope
triggers. Do not overload `status='expired'`, erase wrapped DEKs, or change an
execution claim's authenticated state to manufacture retirement. Keep run-to-row
membership in the new authenticated retirement receipt rather than introducing
unnecessary circular row-to-run FKs.

Initialize a narrow positive epoch for the exact existing owner as schema metadata,
not successful-recovery evidence. New owner admission must create its row in its
own writer. Missing epoch/schema at the declared head fails closed; overflow also
denies. Downgrade must refuse when it would discard recovery evidence or any
non-null retirement marker and thereby restore authority. Empty-schema downgrade
and the harmless initial epoch alone can be handled explicitly; never silently
strip tombstones from an installed recovered household.

Mandatory record/reader edits:

- `core/services/auth/local.py`: `_GrantState` (:133), both grant SELECTs in
  `_require_open_challenge` (:1166) and `_load_grant` (:1540), `_grant_from_row`
  (:1788). Parse the new column strictly; a missing column is not NULL.
- `core/services/auth/owner_passkeys.py`: `_CredentialStepUpGrant` (:111),
  `_require_credential_step_up_grant` SELECT (:1896), and its distinct parser
  (:1947). This path does not use the local-auth grant loader.
- `core/services/auth/persistence.py:27`: `PreparedMutationRecord`;
  `core/adapters/sqlcipher/owner_auth_repositories.py:630`: prepared row parser.
- `core/services/actions/proposals.py:197,213,635`: `StagedActionProposal`,
  `PersistedActionProposal`, and `_to_staged`; include lifecycle validation and
  exact propagation through construction/`replace`/test doubles.
- `core/adapters/sqlcipher/action_repositories.py:251`: proposal row parser.
  Its scalar worker handoff (:299-379) already supports TEXT/NULL fields; no new
  serialization format is necessary. Add round-trip coverage so the lifecycle
  field cannot disappear across `lock()` (:410).

Task 1 acceptance: upgrade preserves ciphertext, binding MACs, consumption times,
foreign keys, scope triggers and legacy rows; malformed marker storage denies;
strict readers observe markers; unsafe downgrade refuses. Models and schema must
land together so current services do not read a nonexistent column.

## Task 2 — guard every live consumer, not historical projections

These are part of the first slice, not optional cleanup after the writer ships.

| Consumer seam | Exact required change |
| --- | --- |
| `local.py:684`, `:720`, `:750`, `:1540` | Shared loaded-grant liveness check rejects `revoked_at` before returning any ordinary, recovery, consumed, or self-delete `AuthContext`. Preserve subject-deletion special behavior only for grants not lockout-retired. |
| `local.py:2226` | Consumption UPDATE requires `revoked_at IS NULL` as well as unconsumed/current generation. |
| `owner_passkeys.py:1864`, `:1896` | Independent passkey step-up validator rejects the marker; its consumption UPDATE also requires NULL. Keep recovery assurance rejected. |
| `owner_auth_repositories.py:1055`, `:1131`, `:1162`, `:1211`, `:1236`, `:1252` | Active prepared checks, idempotent staging, session lookup and transition to `external_pending` reject retirement; add NULL guard to new-effect transition CAS. |
| `proposals.py:388-445`, `:567` | A retired pending idempotency match cannot be returned as newly staged authority. `require_pending_current_in_uow` rejects retirement even though subject generation remains current. |
| `services/actions/claims.py:226`, `:343` | Consumed-context guard covers claim authority; direct consumed-time SQL also requires unrevoked grant. |
| `adapters/sqlcipher/memory_repository.py:47-109` | The child-write proof's direct SQL requires `grants.revoked_at IS NULL` and `actions.authority_retired_at IS NULL` at the actual mutation boundary. |

`_require_open_challenge` only reports an already-verified challenge, not live
grant authority, but its separate SELECT still needs the field to satisfy the
strict parser. Do not accidentally make challenge replay an issuance shortcut.

Keep raw proposal `lock` and prepared `_lock`/execution-scope load able to expose
historical rows. `lock_for_execution_by_scope` (:1174) may return an executed or
external-pending retired row to the coordinator, but the coordinator must select
its exact durable-receipt branch before permitting metadata-only reconciliation.
Unreceipted branches still pass the new live guards.

`SqlPreparedMutationRepository.mark_executed_in_uow` (:1318) already verifies
exact claim/receipt linkage with `_require_receipt_bound`; preserve that narrow
external-pending reconciliation, including its retirement timestamp. An open
retired preparation must not become executable. Likewise
`SqlActionProposalRepository.mark_executed` (:425) must only reconcile an exact
already durable receipt, never supply fresh action authority. Retain the original
retirement marker when reconciling, and test mismatch/no-receipt rejection. Do
not add blanket marker rejection to raw loaders or erase markers on completion.

`ActionMutationCoordinator.complete_post_commit` checks authority before marking
sent (`services/actions/executor.py:717-817`). A distinct retirement denial such
as `auth_grant_revoked`/`owner_authority_retired` must propagate, not be translated
to `current_subject_authority_required`: that exact existing exception triggers
`dispose_subject_revoked` (:733-760), a false history for an unchanged owner.
Test zero provider calls and unchanged claim disposition on retirement denial.

The same executor has an exact-receipt branch that calls live consumed-context
validation (:939 onward). It must not bypass the new grant guard; if historical
retrieval is needed, use the existing separate
`require_durable_acceptance_in_uow` (:635) and exact receipt/claim/history checks.
Do not weaken `require_consumed_context_in_uow` to accommodate receipt replay.

No blanket new-liveness check belongs in historical provider configuration
validation (`services/providers/qwen_activation.py:599-755`) or approval-history
reads (`owner_approval_snapshots.py:49`, `owner_approval_history.py:831`). They
authenticate completed outcomes, not new grant issuance. Keep their consumed
timestamps and signed evidence intact. No recovery flow fabricates a provider
configuration receipt.

## Task 3 — bound retirement repository and one final writer

Use a bound facade registered with `owner_auth_repository_facades()`
(`owner_auth_repositories.py:46`) before factory first use. Repository methods
never open nested UoWs or commit. Suggested small surface:

```text
snapshot_prior_owner_authority_in_uow(owner_scope) -> RetirementSnapshot
require_exact_prior_authority_in_uow(run, snapshot) -> None
require_no_inflight_owner_claims_in_uow(owner_scope) -> None
retire_prior_owner_authority_in_uow(run, snapshot, now) -> RetirementReceipt
advance_recovery_generation_in_uow(owner_scope, expected, replacement) -> None
```

One internal `OwnerLockoutReplacementCommitter.finish(run_id, proof)` owns the
outer UoW; its in-UoW helper loads the run and delegates to those repositories.
The proof and exact candidate/factor state are checked by the persistence lane's
typed ports, not a public `verified=True` or caller-provided retirement list.

Under the existing `BEGIN IMMEDIATE` (`unit_of_work.py:80`):

1. Read time after writer acquisition; authenticate current installation/run,
   frozen candidate, original owner/profile/subject snapshots, narrow generation,
   proof key, exact RP/origin, UV, exact factor evidence and all deadlines.
2. Recompute the frozen exact retirement set. Validate identifiers/versions and
   scope before updates. Explicitly account for this run's own challenge, PIN
   grant, consumed code/presence and newly issued recovery grant in its immutable
   factor evidence; these expected run-owned deltas are not arbitrary permission
   to enlarge the prior set. Any unrelated authority addition/change denies.
3. Reject any owner-bound external claim in `sent` or `ambiguous`, joining both
   proposal and grant ownership. Corrupt/mismatched ownership or unknown state
   fails closed. Pending claims may remain pending but permanently ineligible to
   send through retired authority.
4. Consume the exact still-live, dedicated recovery grant via
   `LocalAuthenticationService.consume_in_uow`; require recovery assurance/source
   and this run's frozen replacement binding. Consume the exact recovery challenge.
5. Retire all prior sets, insert exactly the authenticated canonical candidate,
   revoke the just-consumed recovery grant too, and CAS narrow `g -> g+1`.
6. Verify full postconditions, persist authenticated retirement membership/counts,
   replacement receipt, run transition and audit, then commit once. No admin
   session, passkey grant or qualification is created by this writer.

Set scope is all relevant rows for household/owner, not one RP, one current
generation or one credential: canonical owner-admin passkeys; legacy local
`factor='passkey' AND capability='owner_admin'`; loopback/LAN/legacy admin
sessions; their proofs/LAN rows; owner local and WebAuthn challenges including
subject-null owner login and pending registration; every owner grant including
consumed grants; open presence receipts; open/external-pending preparations; and
pending owner proposals plus proposal references from the retiring grants and
sessions. Validate cross-scope corruption instead of sweeping another identity.
Use exact selectors/postconditions from the retirement design, without paging
away excess rows or ignoring missing tables. Keep replay/history rows. Preserve
PIN, unused code verifiers, non-admin capabilities, adult/child identities and
guardian generations; no broad subject-revocation helper is acceptable.

The writer must coexist with execution's durable-send fence:
`executor.py:800-827` marks sent and commits before external IO. If sending wins,
replacement observes sent/ambiguous and refuses; if replacement wins, the send
writer rejects revoked grant/retired proposal. No new in-memory drain protocol
is needed. An ambiguous provider effect can block finish until truthfully settled;
timeout cannot prove settlement, and factor deadlines are never extended.

Task 3 acceptance uses actual lower consumers to demonstrate denial, not just
SQL marker counts. Inject failure at retirement/candidate/epoch/receipt/audit and
commit boundaries. Earlier factor consumption remains consumed after final-writer
rollback. Ambiguous commit reconciliation waits for original UoW terminal release,
then reads the same authenticated run/receipt; no second replacement is minted.

## Task 4 — connect coordinator and stale-producer fences before exposure

The first slice is internally testable without an endpoint; it is not a complete
user recovery path. These connected dependencies cannot be omitted at exposure:

- Run reservation/candidate sealing and the narrow recorder inside the existing
  `RecoveryService.consume` writer (`services/auth/recovery.py:112`), as specified
  by the persistence lane. Factors must be real PIN/code/local-presence checks,
  not another verifier added to the committer.
- `owner_passkeys.py:157-198` login-options producer captures the narrow epoch
  before out-of-writer work and compares it inside challenge insertion. Old login
  assertions already recheck challenge/credential/version in the final writer
  (:213-296); keep those checks and test their retirement race.
- `services/auth/local_presence.py:465-496,858` owner-scoped issuance captures and
  rechecks that same epoch. Existing receipt consumption checks stored rows (:891).
  No native prompt, Keychain access or presence verifier runs in a SQL writer.
- Ordinary registration final writers retain exact current session/step-up and
  challenge checks (`owner_passkeys.py:722-915`); local KDF completion rereads the
  challenge (`local.py:845`). Test retirement winning those windows.
- Every admin-origin proposal/preparation producer revalidates its session in its
  insertion writer. `_insert_proposal` (`action_repositories.py:458`) currently
  projects admin-session identity without revoked-time checking; strengthen that
  live admin linkage or prove the enclosing current-session writer on every path.
  Do not treat preserved subject generation as current admin-session authority.
- The persistence lane's superseding login addendum applies: a fresh ordinary
  login uses its own proof key. Its real first `verify_once` DPoP writer qualifies
  stored login evidence; it need not reuse the recovery browser key. Qualification
  and normal-session admission remain outside this retirement transaction.
- Before a public approvals surface shows retired requests, it must render a
  truthful recovery-retired state/closure. The existing closure writer hardcodes
  `subject_revoked` (`approval_action_history.py:107`); do not reuse that cause.
  This projection is not needed to prove internal denial, but misleading pending
  UI must not ship with the exposed flow.

The new WebAuthn recovery purpose and its shape must be owned once with the run
lane: `auth/persistence.py:14`, challenge parser `owner_auth_repositories.py:218`,
snapshot verifier `owner_passkeys.py:2227`, and SQL purpose constraints in
`0010_production_webauthn`/compatibility rebuild `0013`. If canonical challenge
storage is selected, preserve restore shape/indexes/FKs in that migration. Do not
mix a second authoritative run-local challenge with the canonical one.

## Offline TDD targets and fixture constraints

These are source-inspected candidates for ROOT to authorize/run; no tests were
executed here and no installed/native success is claimed. New tests should use
synthetic identifiers/keys, fake clocks, temporary files and in-process barriers.

| Existing target / seam | Add or retain |
| --- | --- |
| `tests/integration/storage/test_owner_approval_evidence_migration.py:245,432` | Pattern for previous-head upgrade, row preservation, malformed storage, rollback, FK/trigger preservation and guarded downgrade. |
| `tests/integration/storage/test_owner_auth_persistence.py:927,986,1233,1600` | Strict prepared marker round trip; live denial; external-pending exact durable-receipt reconciliation keeps marker; mismatched/no receipt denies. |
| `tests/integration/actions/test_action_repository.py:79,313,990,1107,1257,1480` | Scalar handoff retains timestamp; pending staging denies; unused/consumed revoked grants deny; claim CAS/send guard; subject-revocation behavior unchanged. |
| `tests/integration/identity/test_local_authentication.py:2047,2129,2303,2545` | Grant parser/CAS denial and KDF/challenge/session revalidation retirement races. |
| `tests/security/test_recovery.py:605,726,847,910,947,990,1036` | One winner, factor rollback, consumed recovery guard, self-delete/passkey recovery non-promotion, audit rollback. |
| `tests/integration/storage/test_production_owner_passkeys.py:1380,1464,2062,2650,2731,2937,3330` | Real synthetic WebAuthn crypto; retired assertion and step-up denied; pending registration loses; ordinary last-key prohibition intact; fresh normal login still works. |
| `tests/integration/actions/test_external_execution.py:953,1163` | Real SQL writer/send boundary with fake provider; block fake provider after committed sent and assert finish refuses; inverse ordering yields zero send; commit-failure rollback. |
| `tests/unit/actions/test_external_coordinator.py:782,1029,1045,1066,1118,1143,1160,1174` | No send/replay on retired authority; distinct retirement error never fakes subject revocation; exact durable receipt handling retained. |
| `tests/unit/api/test_owner_mutation_coordinator.py:1042,1091,1145` | Historical replay/reconciliation versus live unreceipted effect, with retirement added to records. |
| `tests/integration/memory/test_child_memory_decisions.py:901` | Direct lower child-write proof fails after owner grant/action retirement, without changing child/guardian authority. |
| `tests/integration/storage/test_owner_recovery_runtime.py:218,264,361` | Composition remains native-side-effect-free; ordinary recovery remains one-use and non-passkey with exact binding. |

For the new end-to-end transaction fixture, use
`tests/integration/storage/conftest.py:24` `migrated_database`: private `tmp_path`
SQLCipher DB, synthetic `bytes(range(32))` key, Alembic head and disposal. The
external execution suite's `head_sqlcipher_engine` (:423) is likewise temporary;
its `_SqlObservingReachyProvider` (:249) is a fake, not a device connection.
The recovery runtime composition test explicitly trips native console, presence
and Keychain entry points if called. Keep those tripwires.

Seed at least two owner RPs, old-generation/stale rows, legacy owner passkey and
sessions without canonical credential links, loopback/LAN proof rows, open local
and subject-null WebAuthn challenges, pending registration, unused and consumed
grants, open preparation and pending claim, one durable completed receipt, PIN
and two unused recovery codes, same-owner non-admin rows, other adult and child
identities. Assert exactly one new canonical credential and every old-authority
consumer denied; assert retained rows byte-identical where appropriate. Repeat
for an unexpected authority inserted between snapshot and finish, two finishers,
sent/ambiguous claims, and each rollback boundary. Required state preservation
includes failed finish after a previously committed factor consumption.

### Unavoidable shared legacy fixture edit

`tests/identity_support.py:3730-3797` applies a selected migration sequence
`0002/0003/0004/0014/0015/0016` directly over foundation metadata, not Alembic
head. Its `migrated_sqlcipher_engine` (:3800-3810) is actually plain SQLite.
Both local-auth tests and `test_action_repository.py` consume this fixture.
Requiring the new grant/proposal columns therefore requires a deliberate fixture
change in the same implementation slice.

Recommended: factor the new migration's additive grant/action-column operations
into explicit small helpers and invoke that exact subset in this current-service
fixture; prepared/run tables still belong only to full-head fixtures. Mirror the
subset reversal for its migration runner. Keep genuinely historical schema tests
on their declared old shape. An alternative is moving current-service consumers
to a separate head fixture, but changing the entire shared fixture to head would
also change intentional historical access-mode/schema assertions. ROOT should
own this file to avoid concurrent fixture edits.

Do not patch historical applied migrations, blindly execute the full new migration
against an intentionally partial schema, or add production “missing retirement
column means unrevoked” behavior merely to make these tests pass.

## Merge boundary and handoff

Tasks 1-3 are the first connected, offline-testable transaction slice. They can be
implemented as coordinated small commits but are not independently safe feature
flags: schema/reader compatibility and every live-consumer guard must agree.
Task 4 connects admitted factor production and normal-login qualification before
any user-facing authority becomes reachable. ROOT owns runtime scheduling and all
test execution. None of these source changes permits installed database mutation,
local-presence/Keychain use, listener/network/device execution or a live drill;
all existing holds remain in effect.
