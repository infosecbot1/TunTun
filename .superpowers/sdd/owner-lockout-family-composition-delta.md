# Family qualification composition and provenance delta

2026-09-24. Source-only review for ROOT. No Python/runtime, Git, network, installed
state, native cleanup, or production edits performed. References below use paths
relative to this worktree. Line numbers were inspected before concurrent ROOT edits.

## Result and prerequisite

Scope clarification after independent re-reading: the mandatory real family guard
**can and should be implemented now for trusted already-owned non-onboarding
`installed_intact` scope**. The missing setup producer blocks onboarding eligibility,
not the existing-installation guard or its two real writer call sites. The adopted
contract explicitly permits a null setup request for the trusted non-onboarding
branch. Both branches still require genuine current-scope lockout qualification.

The current authenticated qualification reader can be completed independently for
the already represented closed-installation recovery scope. It cannot by itself
complete the adopted onboarding family gate. No current source produces or
authenticates the required original setup request and attended onboarding closure.
Do not infer either from the ordinary DPoP qualification, installation enrollment
fence, or offline fixture. An internal reader's completion must not be reported as
completed family writer wiring or attended/installed qualification.

The adopted requirements are `owner-lockout-persistence-design.md:501–527` and its
fresh ordinary-key addendum `:590–679`; `owner-lockout-family-next-inventory.md`
explicitly keeps real onboarding receipt production distinct. The earlier exact
record contract at `owner-lockout-persistence-design.md:191` permits a null original
setup request only for trusted already-owned **non-onboarding** scope. Lines 201–204
require the installation producer to authenticate provenance and prohibit fixture
evidence from qualifying attended installation.

Concrete source evidence for the missing prerequisite:

- `services/auth/owner_lockout_records.py:75–87`: `OwnerLockoutScope` requires
  `original_setup_request_id: None`; its provenance enum contains only
  `installed_intact` and `offline_fixture`. `scope_from_authenticated_installation`
  (`:932–971`) always supplies `original_setup_request_id=None`.
- `services/identity/installation_ownership.py:17–82`: `OwnershipIntent` has verified
  install identity/claim/preflight/manifest data, but no original setup request or
  attended onboarding identity. `OwnershipFence` has only schema version,
  `first_operation_id`, and reason.
- `adapters/sqlcipher/owner_auth_repositories.py:433–443`: the owner-admin credential
  insertion closes the installation projection with `closure_id=str(record.id)`
  and initializes the owner recovery epoch. This closure ID is the canonical
  credential record ID; it is not an authenticated original setup receipt.
- `deploy/owner_lockout_scope.py:183–215` authenticates intent/ready records against
  current installed key/account context and requires the fence reason `enrolled`.
  It neither reads nor creates a setup request/attended closure.
- A bounded source search of `apps` and `packages` for `original_setup_request_id`,
  `setup_request`, and `setup_closure` finds only the fixed-null lockout scope.
  Other `attended` hits concern provider review or Reachy commissioning, and are
  unrelated authorities.

The missing future producer needs a genuine setup request identity, immutable
authenticated setup closure, exact installation/source/owner bindings, and an
authenticated distinction between attended onboarding and trusted already-owned
non-onboarding. Its issuance and record evolution are distinct work. Changing
`None` to a UUID annotation, adding an enum member, or passing a caller Boolean
would not create that authority.

## Existing writer and custody topology

`ProfileService.create` (`services/identity/profiles.py:174`) obtains the active UoW,
validates fresh action-bound passkey/parameters/household and current owner/guardian,
then inserts a profile. Its `create_in_uow` requires exact active-scope identity and
delegates. Put the required guard after `_guardian_generation_for_create` and before
`uow.profiles.insert`; preserving the other checks is mandatory.

`EnrollmentService._request_in_active_uow`
(`services/identity/enrollment.py:358`) validates current owner, current profile and
version, and exact current consent. Put the guard before `uow.enrollments.create`.
Direct `request`, exact `request_in_uow`, and `EnrollmentMutationCoordinator.request`
all converge here. Keep privacy and direct-action ownership checks intact.

There are **two actual enclosing scope implementations**, a significant integration
constraint:

1. Direct identity coordinators use `SqlIdentityMutationScope`
   (`services/identity/runtime.py:185–259`). It opens the factory original, enters
   it, publishes active authority, clears authority, then exits the original. It
   currently acquires no installation ownership lease.
2. Prepared/action execution uses `ActionMutationCoordinator` with
   `AtomicMutationScope(async_uow_factory)` in `bootstrap/action_memory.py:679–694`.
   `IdentityLocalActionProvider.execute_in_uow`
   (`services/actions/providers/identity.py:44–74`) passes that original directly
   to enrollment. It does not open the identity scope.

`MutationScopeAuthority` (`services/transactions/mutation_scope.py:24–87`) uses one
task-owned ContextVar and validates factory identity. This intentionally lets the
identity service recognize a same-factory atomic original. It does not establish
installation lease custody. Extending only `SqlIdentityMutationScope` would leave
the prepared enrollment path without the required lease.

`_ClosedEnrollmentLease` (`deploy/owner_lockout_scope.py:42–156`) already supplies
the required native custody primitive. Its lease enters `_PositiveLease`, retaining
filesystem ownership; it must bind the exact `AsyncUnitOfWork` **before** entry.
`require_scope_in_uow` insists on that bound original and checks the authenticated
installation records and original's SQL owner projection. `close_original` retries
positive close and quarantines the exact original/factory if release is incomplete.
The positive lease remains retained rather than releasing filesystem ownership.

`AsyncUnitOfWork.__aenter__` (`adapters/sqlcipher/async_unit_of_work.py:330`) takes
the factory transaction lock and enters the SQL writer. Consequently acquiring the
filesystem lease inside the service guard, after obtaining the active UoW, would
invert the existing ownership-before-writer order. A second UoW also cannot satisfy
same-original qualification visibility and commit custody.

## Narrow lifecycle integration once its required authority exists

The smallest coherent integration is one custody-aware mutation scope shared by
both identity coordinators and the local action coordinator, plus a required family
qualification guard borrowing its current original and lease. This is a proposed
delta, not implemented source.

1. Reject nested/copied mutation authority before any filesystem or native entry.
2. Acquire the required closed-installation authority lease.
3. Allocate the original from the exact same factory; retain/bind that original
   before awaiting `original.__aenter__()`.
4. Activate the existing mutation authority, associating the exact original and
   its lease with the owning asyncio task. The guard can only borrow this current
   lease; cross-task, same-factory-but-unleased, wrong-factory and wrong-original
   access must deny.
5. Family guard reads the authenticated current installation/owner scope and
   current recovery generation in this original, then authenticates the exact
   current qualification/run/login evidence/audit/retirement chain. The guard
   neither inserts qualification nor commits. Historical session expiry alone is
   not a reason to revoke historical qualification.
6. Let the existing coordinator/service perform its single original commit. In
   every body/entry/activation/commit/exit/cancellation failure, preserve the primary
   exception and close that exact original while still retaining the lease.
   Follow `_ClosedEnrollmentLease.close_original` and require positive terminal
   release before releasing filesystem ownership. Never drop custody on entry
   failure or use replacement originals for cleanup.
7. Clear active authority on every exit, then release the lease only after step 6.

For action composition, replace the independent `AtomicMutationScope` construction
at `bootstrap/action_memory.py:693` with the existing identity container's shared
custody-aware scope (accessible via `identity_services.enrollment_mutations.mutation_scope`),
or introduce a common lifecycle primitive explicitly used by both. Do not let the
same-factory ContextVar alone stand in for installation custody.

The shared scope is also used for consent and other identity actions. Acquiring its
lease must not silently broaden the full closed-enrollment/qualification check to
unrelated guest, consent-revocation, or recovery work. The actual family guard remains
the place that demands qualification; separately decide whether a dedicated family
scope is needed to preserve callers that legitimately lack installed ownership.
That is a concrete composition concern, not permission to install an allow fallback.

## Required dependencies and construction order

`_build_task1_identity_services` (`bootstrap/container.py:4361–4505`) currently has
factory, revocations, clock, keys and optional privacy, with no `ReleaseLayout` or
closed-installation authority. Both public builders delegate to it:
`build_task1_identity_services_container` (`:4529`) and
`build_task1_identity_container` (`:4628`).

`ProductionContainer._build_shared` obtains Task1 keys, constructs `BudgetGuard`,
installs facades (`:2850`) and builds identity (`:2856`) before action-memory runtime.
It has no lockout recovery/qualification authority composition. There are currently
no production calls to the concrete `ClosedEnrollmentAuthority` constructor; only
`tests/owner_lockout_support.py:2015` and the closed-scope integration fixture create it.
`production_installed_authority_container` in `deploy/installed_authority.py` provides
trust-store/keychain signer, not a closed-enrollment scope or onboarding provenance.

Required facades are incomplete for this work today:

- `TASK1_REQUIRED_IDENTITY_REPOSITORY_FACADES` (`container.py:455`) omits
  `owner_lockout`; both factory installers (`:4326`, `:4344`) call
  `owner_auth_repository_facades()` without lockout dependencies.
- `owner_auth_repository_facades` (`adapters/sqlcipher/owner_auth_repositories.py:54`)
  adds `owner_lockout` only when all three real dependencies are supplied:
  `OwnerLockoutRecordAuthenticator`, `OwnerLockoutChallengeVerifier`, and
  `OwnerLockoutFactorVerifier`. Partial supply raises. No duplicate registration
  of the existing admin/session/credential names is allowed.
- `AsyncUnitOfWorkFactory.__call__` (`async_unit_of_work.py:675`) permanently closes
  facade registration before original entry. All new facade registration must be
  finished before the first factory call, not merely before the first commit.

A valid construction order is: existing keys/factory/base facades; audit chain and
payload commitments; existing `LocalAuthenticationService`; real factor verifier;
lockout facade; same-factory installed authority and custody scope; required family
guard; both family writers/coordinators; action runtime using that shared scope.
`LocalAuthenticationService` does not depend on `ProfileService` or `EnrollmentService`,
so it can move earlier within the constructor to break the apparent dependency cycle.

Use the same existing key slots, not new fixture roots: record authenticator and
challenge binding use `keys.action_parameters`; factor verification uses existing
authentication, `LocalPresenceKeychainAuthority(keys.receipt...)`, the actual audit
chain, and `keys.audit_payload`; the guard reads that same authenticated facade.
`tests/owner_lockout_support.py:1940–1990` demonstrates this internal dependency
order, but its `offline_fixture` authority is not production provenance.

The installed composition needs the real verified layout/installation authority
passed from its owning composition boundary. Do not derive trust from a guessed
application path or silently label every caller `installed_intact`. A real required
guard must be injected into both service constructors. `None`, omitted-guard default,
or production always-allow implementation is not an acceptable compatibility path.

## Complete direct constructor inventory

Exact word-boundary source search found these consumers (excluding unrelated
`FaceEnrollmentService`):

| Constructor | Source consumers |
| --- | --- |
| `ProfileService` | `bootstrap/container.py:4438`; `tests/identity_support.py:563` |
| `EnrollmentService` | `bootstrap/container.py:4427`; `tests/identity_support.py:546`; `tests/e2e/test_privacy_interrupt.py:758` |
| `SqlIdentityMutationScope` | `bootstrap/container.py:4370`; `tests/integration/identity/test_subject_revocation_handlers.py:369,415,445,453` |
| `ClosedEnrollmentAuthority` concrete class | `tests/owner_lockout_support.py:2015`; `tests/integration/storage/test_owner_lockout_closed_scope.py:76` |

`tests/unit/transactions/test_mutation_scope.py` additionally instantiates the two
scope classes through parameterized aliases; direct textual constructor search
alone misses those lifecycle compatibility tests.

Required-builder arguments would affect these current consumer files (all call
sites within each file must be handled, not just the first):

```text
apps/core/src/tuntun_core/bootstrap/container.py
tests/identity_support.py
tests/owner_lockout_support.py
tests/fixtures/search_answer_path.py
tests/integration/test_owner_provider_budget_http.py
tests/integration/actions/test_action_repository.py
tests/integration/actions/test_external_execution.py
tests/integration/data_lifecycle/test_export_delete.py
tests/integration/data_lifecycle/test_profile_search_transaction.py
tests/integration/faults/state_boundary_support.py
tests/integration/identity/test_enrollment_sql.py
tests/integration/identity/test_local_authentication.py
tests/integration/identity/test_profile_consent_migration.py
tests/integration/identity/test_subject_revocation_handlers.py
tests/integration/memory/test_child_memory_proposal_authority.py
tests/integration/storage/test_child_trial_consent.py
tests/integration/storage/test_enrolled_face_templates.py
tests/integration/storage/test_family_consent_release_runtime.py
tests/integration/storage/test_owner_approval_evidence_producers.py
tests/integration/storage/test_owner_consent_views.py
tests/integration/storage/test_owner_memory_mutations.py
tests/integration/storage/test_owner_metadata_views.py
tests/integration/storage/test_owner_profile_mutations.py
tests/integration/storage/test_owner_profile_results.py
tests/integration/storage/test_owner_read_runtime.py
tests/integration/storage/test_owner_recovery_runtime.py
tests/integration/storage/test_production_owner_passkeys.py
tests/integration/storage/test_profile_persona_version_coherence.py
tests/security/test_persisted_suppression_receipts.py
tests/security/test_recovery.py
```

This inventory is source evidence, not execution/green-test evidence. No full family
integration is claimed; the missing onboarding authority and uncomposed production
closed-installation lifecycle remain explicit prerequisites.

## Independent source review of the current qualification reader proposal

Reviewed `.superpowers/sdd/owner-lockout-family-repository-delta.md` in full against
the actual repository parsers, historical-effects reader, SQL indexes, and existing
scope authority. **Verdict: approved for the stated internal current SQL recovery
reader scope; no source-design blocker found.** This verdict does not certify tests
or complete family/onboarding authorization.

- The two discovery queries use the current installation/household/owner/recovery
  generation and `LIMIT 2`; they do not trust a public run UUID. Run discovery
  accepts committed states or non-null replacement evidence. Thus a corrupted
  committed-state discriminator cannot silently hide an evidence-bearing competing
  run. Cancelled/failed attempts without replacement evidence are excluded, which
  is necessary because multiple attempts may target the same next generation.
  Duplicate relevant runs or receipts deny rather than selecting an arbitrary row.
- The query reads the epoch without initializing or incrementing it. Accepting
  `1 <= generation <= MAX_GENERATION` is correct for historical qualification;
  `require_reservation_scope_in_uow` would incorrectly reject the final generation
  because its separate reservation purpose requires remaining increment capacity.
- `parse_run_columns` authenticates every SQL projection before deriving the run.
  The full `OwnerLockoutScope` equality check covers source/provenance/closure as
  well as installation/owner generations; phase 5 and revision 5 are explicit.
  Exact selected qualification-row equality with the run-ID lookup prevents a
  qualification selected under these scope columns from being exchanged for a
  different run's row while retaining a positive result.
- Existing `load_in_uow`, `require_committed_effects_in_uow`, and
  `require_qualification_in_uow` authenticate the retirement snapshot/receipt,
  run, qualification, login evidence, exact replacement material and qualification/
  replacement audit. `parse_qualification_columns` also validates every receipt
  projection and exact run/login/replacement/factor/retirement links. The final
  current-scope read plus full discovered-row comparison preserves the observed
  epoch and source rows across awaited verification.
- `utc_storage(now)` validates and normalizes the caller's aware datetime; denying
  `qualified_at > timestamp` prevents a clock-regressed future ceremony from being
  accepted. The helper does not renew or expire historical proof.
- All operations stay on `self._uow`; the proposed code calls only read/parse/check
  helpers and emits no INSERT/UPDATE/DELETE, commit, nested factory invocation, or
  ownership-lease acquisition. A malformed scope fails validation before SQL.
  The active native UoW's own task/entry checks remain in force.
- The historical path does not call the current-session verifier or require an
  old replay row. Winning-session expiry/revocation therefore does not erase the
  qualification; current action/session authorization remains a separate caller
  responsibility. Existing `_require_replacement_credential(..., immediate=False)`
  handles historical credential lifecycle movement rather than requiring the
  original post-replacement snapshot to stay live forever.

The reader's documented prerequisite matters: supplied scope must already be
authenticated under a bound original lease. Calling this repository method alone
does not establish that lease, attended provenance, a fresh action grant, or prior
transaction commit visibility. The real future family writer must use a later
owned mutation original after qualification commit, with the original scope and
custody integration described above. These are explicit higher-layer boundaries,
not reasons to block implementation of this pure reader.

Nor do they block the existing-installation family guard. Exact positive authority
already exists: `deploy/owner_lockout_scope.py:183–208` verifies signed intent/ready,
current installed key/account and enrolled fence; `owner_lockout_repositories.py:151–170`
compares restore/database binding and exact SQL closed intent/digest/closure/owner;
the lease reconstructs and compares complete scope at `owner_lockout_scope.py:98–129`.
The adopted transaction plan `:2009–2018` explicitly assigns `installed_intact` from
trusted composition, `offline_fixture` from isolated test composition, and reserves
setup-request evidence for future onboarding. Use this explicit branch, never a
runtime `missing receipt -> allow` fallback or caller-selected provenance. No new
policy permission is needed to finish both required family writers under that scope.

Finite ROOT verification should witness phase-4 denial, genuine phase-5 return,
current-epoch/complete-scope mismatch denial, duplicate conflict denial, corrupt
receipt/run/audit denial, future-time denial, historical winning-session expiry,
and final `MAX_GENERATION` acceptance. This source reviewer ran no runtime checks.
