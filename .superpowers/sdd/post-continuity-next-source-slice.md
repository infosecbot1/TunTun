# Next source slice after installation continuity

Inventory only. Read current progress TOP (connected acceptance owns runtime), both
approved authority proposals, the adopted lockout implementation design, prior
first-owner closure/rollback input and the local-owner/Edge decision check. No
code/test/runtime or adoption action is performed by this report.

## Answer

**Useful approved transaction work can proceed without choosing the installed
Mac-local owner/Edge application boundary.** The pending choice blocks installed
application composition and exposure, not all ceremony/domain/storage implementation.
This is already resolved by `owner-lockout-retirement-task-seams.md`, particularly
“Smallest connected first slice” and Tasks 1–3; the adopted
`docs/superpowers/specs/2026-09-23-owner-lockout-implementation-design.md` explicitly
incorporates that refinement. Do not redo that design inventory.

The next concrete subproject is the **internal owner-lockout replacement and
retirement transaction, its authenticated durable run evidence, and all real
live-authority consumers**. Its result is an internally callable transaction
verified against temporary canonical storage, not an exposed recovery endpoint or
a completed lockout drill. A table/latch alone, bulk-update test alone, another
continuity audit, or another repair to accepted browser/native work would not
satisfy this slice.

## Authority already granted

- First-owner proposal status and boundaries 1, 5–8 approve fresh attended setup,
  atomic canonical owner creation, permanent setup/first-pair closure and recovery
  qualification. Option B's installation-credential bridge remains unselected.
- Lockout authority proposal status and Option A approve exact current-owner
  three-factor replacement, atomic retirement of all prior owner-admin authority,
  unchanged identity/PIN/unused codes, and subsequent ordinary login. The adopted
  implementation design fixes the narrow recovery generation, sent/ambiguous
  effect refusal, ordinary-login proof-key handling and DPoP qualification.
- Progress's “CONNECTED INSTALLATION CONTINUITY WORK SELECTED” entry explicitly
  permits source CLI/browser/service work before installed composition. The current
  TOP records startup continuity accepted and the remaining connected acceptance
  test-only task executing. Neither entry approves the pending listener split.

## Current source confirms the work is unfinished

Paths below are under `apps/core/src/tuntun_core/` unless specified otherwise.

- `services/auth/recovery.py:96–181`, `RecoveryService.consume`, really verifies
  PIN/code/presence and commits a distinct recovery grant. It has no dedicated-run
  same-UoW recorder, replacement insertion, retirement receipt or qualification.
- `services/auth/local.py:133` `_GrantState` and `:1540` `_load_grant` have no
  grant-retirement field. The separate
  `services/auth/owner_passkeys.py:1896` `_require_credential_step_up_grant` likewise
  reads no retirement marker. Updating just one reader would leave live authority.
- Repository/source searches find no `OwnerLockout*`, `owner_lockout*`, narrow
  `recovery_generation`, or `authority_retired_at` implementation. The last migration
  is now `apps/core/migrations/versions/0024_installation_ownership.py`, already
  packaged at `apps/core/pyproject.toml:81`; the prior task-seams document's 0023
  base is stale and must be rebased in the concrete plan, not edited historically.
- `adapters/sqlcipher/owner_auth_repositories.py:364` already inserts canonical
  WebAuthn credentials and atomically calls `close_ownership_in_tx` for owner_admin
  at line 401. Preserve this accepted closure; do not duplicate credential storage.
  `services/identity/current_owner.py:79` provides current-owner installation but
  requires an existing owner subject and is not first-owner admission.
- No first-owner request coordinator or first-pair bootstrap request/attempt
  repository was found. A first-owner final writer cannot truthfully claim approved
  boundary 6 using an invented no-op cancellation hook. Lockout's specified internal
  transaction is the better-defined independent next slice; it does not reopen or
  create first-pair authority.

## Smallest useful implementation boundary

Use the existing task-seams document's Tasks 1–3 as one connected safety boundary,
split into implementation tasks only after a current-source complete-code plan:

1. One additive linear migration after 0024, strict run/epoch/retirement repository
   and lifecycle-field propagation. Coordinate schema ownership; preserve applied
   migrations, existing encrypted payloads, signed bindings and consumption times.
2. Retirement denial in every live consumer named in that document: local grant
   loaders/CAS, independent passkey step-up, prepared/proposal readers and execution
   guards, claims, and child-write direct SQL. Preserve exact completed receipt
   retrieval and metadata-only reconciliation. Relevant current seams include
   `owner_auth_repository_facades()` (`owner_auth_repositories.py:47`), proposal
   parser/lock/insertion (`action_repositories.py:186,410,458`) and the executor's
   consumed-context checks (`services/actions/executor.py:719,941`).
3. The proposed internal `OwnerLockoutReplacementCommitter.finish(run_id, proof)`
   loads authenticated candidate/factor/retirement state itself, rechecks exact
   current scope/deadlines, refuses sent/ambiguous external claims, consumes the
   dedicated grant/challenge, inserts through the canonical repository, retires
   prior authority, advances only the narrow epoch and commits one authenticated
   receipt. Original-terminal/unknown-commit handling follows accepted UoW rules.

This is bounded by a concrete transaction outcome but is not honestly a tiny
two-file change. Schema/readers/guards must land coherently; do not ship the writer
before old authority is denied by its actual consumers. The existing task-seams
document identifies the unavoidable `tests/identity_support.py` partial-schema
fixture adjustment. A later plan must name exact paths and finite source-audited
gates before implementation/runtime transfer.

Accepted installation provenance is an input, not a recovered-access receipt.
Use the actual installation producer in synthetic temporary acceptance fixtures;
do not invent eligibility from rows or file existence. After canonical owner
insertion, eligible-only `require_installed_ownership_ready` cannot authorize
lockout: it and `require_installed_records_locked` intentionally require an open
store/exact eligible genesis. The plan needs a narrow consumer of authenticated
existing installation scope plus terminal enrollment/current-owner state, using
the accepted `OwnershipIntent` bindings and strict SQL reader without clearing the
fence or requiring eligible state. This is an implementation interface to resolve
under the already approved intact-install rule, not permission to weaken the
ready checker or admit restored/ambiguous provenance.

The prior task-seams design permits authenticated synthetic candidate/factor run
evidence for internal transaction tests. Such fixtures can prove atomic replacement
and actual old-authority denial, but cannot claim real producer integration or
qualification. Follow-on source work must connect real attestation and factor
producers, the `RecoveryService.consume` recorder, ordinary login/DPoP hooks, and
both real family writers before any end-to-end recovery claim.

## Exact remaining blocker and non-blockers

The major decision remains adopting owner/setup/recovery routes exclusively on
the Mac local listener with a separate robot/Edge boundary and shared managed
lifecycle. The earlier decision check still matches current source:
`bootstrap/container.py:3838` builds only health readiness; at
`deploy/runtime_control.py:511–518`, one app/OwnedServiceApplication is passed to
every listener. Adding routes there would expose a boundary the user has not
approved. This report does not select that option, a transport owner, LAN owner
access, another RP, or a separate daemon.

No new authority decision was identified for the internal transaction slice above.
It does require a concrete current-source plan, provenance-consumer contract and
ROOT runtime handoff; these are implementation readiness conditions. Installed
composition/exposure and attended real acceptance remain blocked by the pending
app choice and standing external/native/credential/device holds. Full first-owner,
lockout and Phase 1 remain unfinished.
