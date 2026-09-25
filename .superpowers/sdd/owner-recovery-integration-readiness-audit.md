# Owner recovery integration readiness audit

Date: 2026-09-20. Worktree: `live-cloud-production-composition`, HEAD `f779ee8`.
This is a read-only audit of the existing dirty worktree; the only authored file is
this report. Source line references describe the working tree inspected, including
accepted uncommitted repairs. No tests were executed, dependencies installed,
credentials read, databases opened, listeners started, or physical ceremonies run.

## Verdict

The accepted atomic owner-recovery service is implemented. An internal production
dependency-composition slice can proceed offline without changing its authority.
A usable recovery login, replacement-passkey ceremony, or public recovery API is
**not** specified sufficiently to implement as routine wiring. The accepted API
inventory omits those endpoints, the browser explicitly rejects recovery step-up,
and the policy deliberately prevents a recovery grant from satisfying passkey
requirements. Complete Task 20/Phase 1 must remain open.

The next bounded software task should construct the existing recovery and
local-presence services from the existing identity runtime dependencies, verify
that composition with synthetic fixtures, and expose it only internally. Do not
describe that result as a completed owner recovery workflow. Before a subsequent
user-facing task, resolve the exact recovery outcome and local-console entry and
handoff contract described below.

## Requirements and current evidence

| Boundary | Accepted requirement / source | Current implementation and implication |
| --- | --- | --- |
| Atomic factors | Master Task 20, `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1343`; identity execution Task 7 at `docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:4445` | `services/auth/recovery.py:60` constructs the service; `:96` consumes a PIN grant, unused recovery code, and signed exact-binding presence receipt. The final UoW consumes all three and issues a distinct recovery grant. This is completed work, recorded as accepted in `1751c4c` by `.superpowers/sdd/progress.md:71`. |
| Recovery grant scope | Task 7 produces a single-use grant lasting at most 120 seconds | `services/auth/recovery.py:349` issues `recovery_verified` / `recovery` with owner/profile/subject-generation binding. `services/policy/assurance.py:14` makes recovery assurance exact-only. `config/policies/default.yaml:37` through its backup entries require passkey for credential changes and backup restore; there is no recovery-assured action in that registry. A recovery grant therefore does not already authorize a replacement passkey or ordinary backup restore. |
| Trusted physical presence | Master Task 20 requires current interactive Mac console, non-SSH/non-remote session, OS authentication, Keychain-backed signature, exact action binding, and at most 60-second single use | `services/auth/local_presence.py:95` and `:120` implement the bounded OS prompt and native console inspector; `:327` supplies the signing authority; `:383` supplies issuance/consumption. Existing OS checks and signature/receipt logic need reuse, not redesign. |
| Existing production presence wiring | The identity key bundle already supplies receipt and audit roots | `bootstrap/action_memory.py:331` builds `LocalPresenceService` from the runtime UoW, clock, receipt key, and audit keys. `:350` observes the native console only when issuing a backup receipt; `:399` wires the service into backup operations. `cli/commands/backup.py:197` has a corresponding local composition. Presence production wiring is not wholly absent. |
| Missing auth-recovery construction | Task 20 must ultimately be available through its intended production ceremony | The production identity service builder in `bootstrap/container.py:3646` creates `LocalAuthenticationService`; its returned bundle at `:3679` has no recovery service. `services/identity/runtime.py:166` has no recovery field. Repository-wide constructor search finds `RecoveryService(...)` only in `tests/security/test_recovery.py:172`. |
| Owner API authority | Master Task 26 at `...phase1-anchor.md:1625`, C12 at `...phase1-control-console-execution.md:5797`, and C13 at `:8885` require server-staged binding, exact current owner/session, closed DTOs, and exact route inventory | `api/owner_auth.py:194` has passkey-only login, `:207` has confirmation/PIN/passkey step-up, and `:275` has no recovery port. `api/routes/owner_auth.py:227` implements **code rotation**, not code consumption/recovery. No recovery-login/consume route exists in the master endpoint table, route contract, or OpenAPI. Adding one is a contract change. |
| Code provisioning/rotation | Recovery codes are generated once and stored as Argon2id verifiers; ordinary rotation requires passkey | `services/auth/owner_passkeys.py:967` already generates and rotates recovery codes; `:1884` rejects credentials grants unless their assurance/source is passkey. This route must not be repurposed as the recovery ceremony. |
| Browser behavior | Control-console execution C14, `...phase1-control-console-execution.md:9235`, explicitly says recovery ceremony is unavailable in the web console | `apps/admin/src/api/owner-console-client.ts:476` rejects `recovery_verified` with a local-presence ceremony error. The unresolved same-tab Resume versus cross-login download recovery choice in the ledger is a different issue from identity recovery. |
| Actual owner application activation | C12 requires production listener/container composition | `api/owner_app.py:24` has a closed dependency set; `bootstrap/owner_mutations.py:60` builds the accepted profile mutation runtime. Source search finds no production call to `create_owner_app` and no production container call to the profile runtime builder. This existing broader listener gap is separate from recovery service construction and cannot be closed by adding a recovery route. |

All source paths in the table beginning with `services/`, `bootstrap/`, `api/`, or
`cli/` are relative to `apps/core/src/tuntun_core/`.

## What can proceed offline under the existing design

1. Add a small internal recovery runtime/factory using the existing exact
   `LocalAuthenticationService`, identity UoW factory, clock, `Task1IdentityKeyBundle`,
   `LocalPresenceKeychainAuthority`, and `AsyncAuditLedger`. It can be attached to
   the identity container's internal service bundle without creating a public
   route, opening a listener, minting a login session, or invoking OS authentication
   during construction. Reuse the existing receipt and audit key purposes; no new
   Keychain slot or credential is needed for this bounded slice.
2. Centralize the already established local-presence dependency construction only
   if needed by that factory, preserving backup behavior and its existing tests.
   Production observations must continue to originate at the native console
   inspector; test observations remain synthetic test fixtures. HTTP fields or
   environment assertions must not become presence authority.
3. Add focused composition tests proving the recovery service uses the same auth,
   transaction, clock, and key dependencies as the identity runtime. Exercise the
   accepted atomic service through the composed runtime with synthetic SQLCipher
   data and existing test helpers. Verify constructing the runtime performs no
   native prompt or Keychain access and leaves owner/API route inventories closed.

This slice does not require changes to Argon2id, the accepted grant-time/owner
checks, prepared mutation expiry, browser downloads, restart task-factory handling,
assurance ordering, or existing profile API composition. It should not reopen those
accepted repairs. Existing `LocalPresenceService.issue` and `RecoveryService.consume`
already accept internal bindings; that does not make a client-authored binding a
valid production entry point.

## Contract decisions needed before a usable ceremony

These are unresolved workflow/authority details, not requests to choose a new
cryptographic mechanism or purchase hardware:

- **Exact recovery outcome.** Specify whether recovery authorizes a dedicated
  restricted repair operation, replacement passkey enrollment, owner replacement,
  or only an already-defined recovery action. The current registry supplies none
  with recovery assurance. The test fixture's `backup.restore` binding
  (`tests/security/test_recovery.py:100`) verifies grant binding; it does not prove
  that policy or the backup mutation accepts the grant.
- **Entry without a passkey login.** Existing API PIN step-up requires an
  authenticated `OwnerRequestContext`. Define how a locked-out owner reaches the
  local ceremony and how the server resolves the exact household, current owner,
  operation, proposal/session namespace, and parameter commitment. Reusing a
  browser-created owner/session/binding would violate C12/C13. If the intended
  workflow requires an existing login, state that limitation explicitly.
- **Local-console boundary and handoff.** Choose the user-facing local entry
  (such as an attended CLI/native helper), the server-prepared operation selection
  and confirmation, and any authenticated handoff to the running process/browser.
  The existing native inspector defines physical presence, but the documents do
  not define the complete recovery transport, output receipt, cancellation,
  lost-response behavior, or handoff lifetime. Public API DTOs, paths, and client
  generation must follow the chosen contract rather than precede it.
- **Completion and revocation.** If completion changes an owner or credential,
  specify the exact transaction and resulting session/credential/grant invalidation.
  Task 26 requires session revocation on recovery, and the identity execution plan
  at lines 215 and 1505 requires owner replacement to advance the canonical owner
  generation and revoke the old subject/sessions through the existing cascade.
  `RecoveryService.consume` issues a grant; it does not itself perform that outcome.
- **Physical acceptance.** The prescribed Mac console, OS authentication, receipt
  Keychain root, remote/SSH rejection, and expiry/replay behavior need attended
  evidence on the actual supported host/account/process arrangement. Synthetic
  adapter checks cannot establish the launch/session environment or fresh OS prompt
  behavior on that target. Hardware qualification and any Reachy pairing reuse are
  subsequent evidence tasks; no new presence hardware is implied by this audit.

Do not confuse this with fresh-Mac encrypted archive recovery.
`cli/commands/recovery.py:115` already composes `services/data_lifecycle/recovery.py`
for `RecoveryBootstrap`, an archive/quarantine/import workflow with its own factors.
It neither constructs nor completes the Task 20 auth `RecoveryService`. The
existing `verify-ceremony` command at line 37 merely ensures a backup Keychain seed;
its name is not evidence of the multi-factor owner-auth ceremony.

## Test coverage and validation limits

Inspected coverage, not newly executed results:

- `tests/security/test_recovery.py` contains 21 recovery test functions covering
  single-use issuance, all active code candidates, concurrency, exact presence
  binding, expiry, rollback, owner/profile drift, consumed-context revalidation,
  passkey-reader rejection, bounded KDF failure/cancellation, and generic recovery
  start rejection. The progress ledger records root acceptance of 21 focused and
  187 combined recovery/auth/policy/action tests for the completed service slice.
- `tests/security/test_local_presence.py` covers signature/persistence/single use,
  current console/remote denial, bounded OS confirmation, and backup integration.
  Native adapter tests at lines 590 and 690 stub Security/Quartz/LocalAuthentication
  and process state; they do not represent an attended physical ceremony.
- `tests/integration/identity/test_production_container_wiring.py:1292` checks the
  production **backup** provider and its local-presence closure, including exact
  binding rejection. It is not recovery-auth runtime coverage.
- `tests/integration/storage/test_production_owner_passkeys.py:3338` checks code
  rotation, one-time returned material, and stored Argon2id verifiers. The owner
  auth route tests at `tests/integration/api/test_owner_auth_routes.py:556` test
  rotation dispatch. Neither is recovery-code consumption through an API.
- `tests/integration/api/test_owner_app_composition.py:1665` asserts the current
  exact app route inventory; `tests/contract/test_owner_api_contract.py` and
  `test_owner_api_openapi.py` cover route/DTO/schema consistency. They must remain
  unchanged for the internal-only composition slice, or be intentionally revised
  only after a future ceremony contract is agreed.

For the recommended internal factory task, focused validation should include its
new composition cases and the existing recovery/local-presence/policy suites,
adjacent identity production-composition checks, Ruff, and strict typing on changed
modules. Run only the existing isolated environment and synthetic fixtures; no
dependency installation or real system activation is necessary.

The durable conclusion is therefore **ready for internal dependency composition;
not ready to declare or silently design a public owner-recovery ceremony**.
