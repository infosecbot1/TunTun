# First-owner lockout recovery resolution — 2026-09-23

Source-only analysis. No source/test change, execution, native operation or installed
state access. Core paths below are relative to `apps/core/src/tuntun_core/`.
All first-owner Option A boundaries and runtime/install holds remain in force.

## Conclusion

The current Phase 1 policy does not authorize PIN + recovery code + presence to
register a replacement owner passkey on an intact installation or to open an owner
session. A successful recovery-grant issuance/consumption alone cannot be called a
completed owner lockout drill: the owner still cannot perform normal passkey login.

Replacement without an old passkey **is explicitly specified in Phase 6**, but only
after its consumed, one-shot offline bootstrap with the live Mac Keychain and identity
database unavailable, quarantine, and revocation of all prior credential generations.
That is not a general live-install PIN/code exception. Moving only the replacement
step into first-owner onboarding would change eligibility, factors and authority.

Therefore an all-passkeys-unavailable drill on the intact newly owned installation
needs a separate, narrowly stated recovery authority decision. Option A's admission
approval does not provide it: boundary 7 reserves established recovery authority and
the proposal explicitly preserves later fresh action-bound passkey requirements.
The guard must stay closed until an authorized, real recovery outcome is proven.

## Normative evidence

1. `docs/superpowers/specs/2026-08-27-tuntun-program-assurance-delivery-i-s.md:449`:
   “Register the first owner passkey locally, generate recovery codes/material, and
   prove lockout recovery before any family enrollment.” This requires an outcome;
   it does not define an exception to credential replacement authority.
2. `docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:349–355`:
   recovery factors are local PIN + unused recovery code + local presence; unknown
   actions deny, high risk requires fresh passkey, and grants bind one exact mutation.
3. `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1377` specifies codes
   generated/shown once, Argon2id hashes and atomic PIN/code/presence consumption.
   It does not say that a recovery grant replaces a passkey for credential addition.
4. `docs/superpowers/plans/2026-08-27-tuntun-phase1-identity-memory-execution.md:4464`
   scopes credentials to current owner/profile/credential generations; its recovery
   implementation at 4792–4827 ends by issuing a distinct `recovery_verified` grant.
5. Anchor plan:1614 explicitly permits **fresh-Mac bootstrap restore** after empty
   install, physical non-SSH console, FileVault, OS authentication, exact archive,
   offline recovery private key, and then either restored passkey or PIN + unused
   restored recovery code. It permits key import/atomic data activation, not a new
   credential or a live-system owner session. Normal restore still needs passkey.
6. `docs/superpowers/specs/2026-08-27-tuntun-phase6-remote-access-product-hardening-design.md:51`
   explicitly states that live-system-unavailable offline bootstrap only verifies,
   decrypts into quarantine and quarantines; recovery then creates a new passkey
   generation and revokes every prior credential generation before reconciliation.
7. Phase 6 execution plan:2235–2276 makes this concrete: `OfflineRecoveryBootstrapV1`
   has `live_identity_state="mac_keychain_and_identity_db_unavailable"` and only
   `verify`, `decrypt_to_quarantine`, `quarantine` operations. A distinct
   `RecoveryIdentityReenrollmentReceiptV1` binds restored owner, bootstrap ID and
   strictly increased passkey generation beyond every revoked credential generation.
8. Phase 6 execution plan:9194 and :9242–9247 says lockout consumes that bootstrap,
   ends only with the reenrollment receipt, and tests old credentials denied before
   any phase is enabled. These are prerequisite constraints, not optional examples.

## Actual called behavior and the missing link

- `config/policies/default.yaml:37–46`: `credential.passkey.add`, credential revoke,
  PIN/code rotation, `access.change`, backup key creation and normal restore all
  require `passkey_verified`; no owner credential recovery action is registered.
- `services/policy/assurance.py:14–17` deliberately makes `recovery_verified`
  incomparable with ordinary passkey assurance; it satisfies only recovery assurance.
- `services/auth/owner_passkeys.py:722–756,839–915` requires current owner session
  and the exact fresh `credential.passkey.add` grant for options and registration.
- `services/auth/local.py:625–680` consumes the action grant but explicitly rejects
  any assurance source other than `passkey` when opening a local admin session.
- `services/auth/recovery.py:94–181` verifies code outside the writer, consumes the
  current PIN grant/presence/code in the writer, audits and commits a recovery grant.
  It does not insert a passkey, open a session, reset a credential or mark recovery done.
- `bootstrap/container.py:4231` constructs this service and exposes it through
  `Task1IdentityMutationServices.recovery`; source searches found no production CLI,
  API or workflow calling its `consume`. Current end-to-end calls are in tests.
- `tests/integration/storage/test_owner_recovery_runtime.py:264–295` explicitly
  proves the composed recovery result is **not passkey authority**, including rejection
  by `open_local_admin_session`. Its later grant-consumption test proves single use,
  not recovered access. Preserve this regression.
- `cli/commands/recovery.py:163–180` is a real production caller of the separate
  `RecoveryBootstrap.stage -> StagedRestore.activate` path.
  `services/data_lifecycle/recovery.py:1424–1450` activates verified restored data
  and returns `RestoreReceipt`, without issuing an owner session/replacement passkey.
- That restore's PIN branch at :1707–1752 reads `owner_recovery_factors` HMAC rows.
  Current owner recovery-code rotation uses canonical `auth_credentials` with the
  Argon2id pipeline in `services/auth/local.py:556–617`. Do not assume codes newly
  displayed by the owner UI automatically have a usable restored-factor record.
  This is a separate source integration gap, not authority to duplicate credentials.
- No Phase 6 `services/hardening/owner_lockout.py` implementation was found.

## What can be honestly proven under existing authority

There are two concrete narrower outcomes, neither equivalent to all-passkey loss:

- **Loss of the primary authenticator, spare passkey available.** While the initial
  passkey still works, use its ordinary action-bound registration authority to enroll
  an independent spare owner passkey. Clear/revoke the test's prior owner session,
  make the primary authenticator unavailable, then use the spare with real required-UV
  normal login. `owner_passkeys.py:215–296` verifies that assertion and atomically
  creates the canonical owner session/proof binding. This regains real owner access
  and needs no recovery-assurance override. Existing multi-passkey support and the
  last-owner-passkey revocation guard at :1767–1812 support this model. It cannot
  certify that PIN/codes recover an account after every passkey becomes unavailable.
- **Fresh-Mac data recovery.** Run the separately authorized offline-key plus
  PIN/code/OS-presence restore to actual quarantined data activation and integrity
  reopening. That proves recovery of durable state, not login after total passkey loss;
  its declared empty-install, factor-source and cleanup conditions must really hold.

Do not silently choose either narrower meaning for boundary 8, destroy the live
installation to manufacture eligibility, or promote a synthetic test receipt into
real onboarding evidence. A spare-passkey drill can be recorded as that exact case
while the total-lockout family guard remains unsatisfied.

## Recommended narrow decision and subsequent coordinator

For the intended intact-install total-lockout outcome, root should present a concrete
authority addition: permit **only the already-current owner**, proven by current
local PIN + one unused recovery code + fresh physical approved-Mac OS-authenticated
presence, to register one new owner-admin passkey and retire the explicitly bound
prior credential/session authority. It must not admit a different household/owner,
reopen first-owner setup/pairing, grant an admin session, or authorize other actions.
This is the missing major rule; this document proposes it and does not authorize it.
If the user instead chooses the existing Phase 6 offline path, preserve its full
unavailable-system/quarantine prerequisites and do not treat that as this live path.

After that exact live rule is approved, the minimal concrete implementation is:

1. `services/auth/owner_lockout.py::OwnerLockoutRecoveryCoordinator` reserves an exact
   recovery run for the current owner/installation/owner/profile/credential epochs,
   browser proof key, intended new public credential and revocation-set commitment.
   A real local CLI command and dedicated loopback client/routes call this coordinator.
   It never calls first-owner admission or changes normal owner registration guards.
2. Reuse `RecoveryService` for PIN/code/presence verification, including replay,
   rate-limit, expiry and current-owner validation. The dedicated binding must describe
   only replacement plus exact prior-authority retirement. Do not relabel the result
   as `passkey_verified` or accept arbitrary recovery action names from the browser.
3. Reuse `WebAuthnCeremonyVerifier` and exact configured RP/origin/required UV; verify
   replacement attestation outside SQL. Its challenge is purpose-separated and binds
   the run, current owner, key and exact recovery/revocation intent.
4. In one serialized final writer transaction recheck all run/challenge/current-owner
   and factor epochs/deadlines, consume the recovery grant with
   `LocalAuthenticationService.consume_in_uow`, consume the registration challenge,
   insert via `uow.webauthn_credentials.insert_in_uow`, retire the bound prior authority,
   revoke old sessions/proofs and record durable `replacement_committed` plus audit.
   Keep identity ownership unchanged. Exact generation advancement/revocation coverage
   belongs in that approved recovery spec; no parallel credential table is introduced.
5. Lost response reconciles this run's committed candidate, never registers another.
   A rejected transaction gives no replacement; previously consumed factors remain
   truthfully consumed. No caller-supplied success flag or returned grant completes it.
6. Clear browser session state and perform ordinary passkey login using the newly
   inserted credential. Successful login must go through the existing challenge,
   signature-counter, owner-pointer and proof-key checks in `owner_passkeys.py`.
7. In that existing login writer transaction, an exact recovery-run hook records
   `replacement_login_verified` only for the committed replacement credential/run,
   unchanged owner/installation epoch and proven revoked prior authority. An optional
   authenticated status request can prove the resulting normal session works; the
   browser cannot author the durable qualification receipt.
8. Persist a distinct lockout-drill receipt tied to original setup request, run,
   qualified installed/source identity, owner/credential epochs, factor-consumption
   audit and verified login. Simulated/synthetic provenance cannot satisfy a production
   gate. Missing/stale/conflicting evidence keeps the guard closed after restart.

## Guard and bounded acceptance

Add a mandatory `require_lockout_recovery_qualified_in_uow` repository/service check
in `services/identity/profiles.py::ProfileService.create` and
`services/identity/enrollment.py::_request_in_active_uow` before family mutations.
The guard checks the server-authenticated completed outcome, current owner and exact
qualification scope; it does not simply test that any recovery grant/audit row exists.
Existing fresh owner passkey, guardian, consent and privacy requirements remain intact.
First-owner installation itself uses its separate initializer, not this family path.

Required offline source acceptance cases: actual PIN/code/presence producer through
the called coordinator; all old passkeys unavailable; real fixture attestation;
canonical credential insertion and real normal-login assertion; old session/credential
denial; same-run ambiguous-commit reconciliation; substituted owner/key/RP/generation,
expired/replayed factors, and every crash before verified login leaves guard closed.
An independent existing test must still reject an ordinary recovery grant at
`open_local_admin_session` and the ordinary passkey-add route.

Until the missing live rule is decided (or full scoped Phase 6 recovery is selected),
root can implement the approved first-owner admission, one-time recovery display and
fail-closed guard, but must report boundary 8's total-lockout integration as unfinished.
No listener, native credential ceremony, installation or real recovery action is
authorized by this source analysis.
