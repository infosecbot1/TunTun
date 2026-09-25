# First-owner native admission: source-only design input

2026-09-23. Option A's eight approved boundaries are binding. This report proposes
internal implementation details, not deployed authority or successful native evidence.
Only source reads were performed; no native API, installed state, credentials,
runtime, tests, build, network, listener, device or Git write was used.

## Reusable source and circular dependencies

- `services/auth/local_presence.py:120`: `MacOSLocalConsoleInspector.observe()`
  requires Darwin; compares `pwd.getpwuid(os.getuid()).pw_name` with `/dev/console`
  owner; samples process login/session, Security session initialization/graphics/
  remote flags, Quartz GUI console/login/lock state, and established screen-sharing
  TCP connections. SSH environment signals are rejection signals, not positive proof.
- Its default `MacOSLocalUserPresenceVerifier` invokes a fresh `LAContext` with
  `LAPolicyDeviceOwnerAuthentication`; unavailable/denied authentication yields no
  positive confirmation. Use a setup-specific localized reason. The OS policy's
  own account authentication options are not an application PIN fallback.
- These two adapters have no household, owner, adult, credential or SQL dependency;
  their concrete native observations are the appropriate reuse seam.
- `LocalPresenceService.issue()` is unsuitable as-is: `_insert_presence_receipt()`
  calls `_require_current_local_presence_subject()` (`:835`, `:933`), requiring an
  already active owner/adult. Do not seed a subject or weaken this invariant.
- `services/auth/recovery.py:RecoveryService.consume()` additionally requires PIN
  grant and active recovery credential. It cannot admit a never-owned installation.
- `services/data_lifecycle/recovery.py:550` has a separate restore presence verifier
  with receipt flags and FileVault checks. Do not adopt its weaker console matching
  or empty-install detector for first ownership; absence of database/secrets is not
  authenticated never-owned history. Recovery remains a separate authority.
- `deploy/native_bootstrap.py:1357` verifies an enrolled external CTAP credential
  against installation trust. It is not a household credential or first-owner grant.

## Actual installed-account source

- `deploy/lifecycle.py:1521` obtains `owner_home()` from OS passwd and real UID,
  not `$HOME`; launchd is addressed as `gui/{os.getuid()}` (`:1354`).
- `deploy/host_approval.py:production_installed_approval()` verifies the canonical
  signed installed authority, pinned deployment key/generation, current validity,
  exact target ID and fresh possession of the target private key. The file reader
  requires no-follow, bounded, stable, current-effective-UID-owned mode-0600 files
  with safe ancestry/ACLs. `installed_authority.py` supplies per-user Keychain trust.
- This can authenticate *which installation is approved* without a household owner.
  Its `VerifiedHostApproval` and signed `TrustedHostAuthorityRecord` have **no UID,
  account name or home field**. Do not claim they contain a signed account identity.
- Production composition should derive numeric real/effective UID and passwd home
  from the OS, require the same installed-artifact owner and console account, and
  verify the installed authority in that account's exact approved installation.
  Bind target ID, authority/approval identity, UID and canonical home identity into
  the never-owned installation record/request. Caller strings, environment, browser
  flags and an arbitrary passed home cannot establish this binding.
- Revalidate installation/account identity when admitting and completing the request.
  Account/target ambiguity denies. If installation provenance cannot supply an exact
  authenticated record tying these together, implement that installation seam first;
  do not infer it from current active owner count or silently bless legacy installs.
- Adding a user-selected account or allowing any local/admin account would be new
  trust policy beyond Option A. Recording/checking the actual approved per-user
  installation is implementation of Option A's existing account boundary.

## Native evidence gaps to close for this path

- `LocalConsoleObservation` contains only flags and session ID: no UID, target,
  request nonce, observation time or native provenance. A caller-created dataclass
  is not authorization. Keep production construction internal to the native adapter.
- `observe()` samples all state **before** the OS prompt. Sample the same account,
  console, GUI/security/login session and remote state again after successful auth;
  require unchanged identity/session and positive unlocked local conditions.
- `_gui_session()` currently maps missing lock state to false via `is True`. For the
  first-owner path, unavailable/malformed relevant OS observations must fail closed;
  account/session proof must not treat unknown as unlocked. Preserve a documented
  native schema interpretation rather than inventing truth from absent keys.
- `_evaluate_macos_local_authentication()` (`:703`) blocks on `threading.Event`,
  defaults to 30 seconds (configurable only through 55), and does not invalidate its
  context on timeout/completion/cancellation. Late callbacks must be ignored and the
  context invalidated on every terminal path. Use a new context for every request;
  do not introduce authentication-result caching/reuse.
- Existing async backup callback (`bootstrap/action_memory.py:365`) directly calls
  synchronous `observe()`. Do not copy that event-loop blocking behavior. A bounded
  worker/native bridge must deliver a result only to its still-live request.
- Cancelling an asyncio waiter does not stop its worker. Maintain a terminal-state
  gate shared with the callback; cancel invalidates the native context and prevents
  any later grant issuance. Never write authorization from the worker callback.

## Proposed narrow internal interfaces

1. `InstalledSetupIdentitySource.require_current()` returns a verified internal
   installation/account snapshot (target, approval identity/generation, UID, home
   identity, never-owned installation identity). No household lookup or creation.
2. `FirstOwnerSetupBinding` is immutable and canonical: purpose/version, installation
   snapshot identity, setup request ID and 32-byte nonce, intended household/owner
   IDs and exact intended identity commitment, browser proof-key thumbprint, accepted
   localhost origin/RP, WebAuthn challenge ID/hash and request generation/deadline.
   Allocate intended IDs without inserting an owner before the final transaction.
3. `MacOSFirstOwnerAdmissionSource.authenticate(binding, cancellation)` obtains
   installed identity plus before/after console observations and fresh OS auth, then
   returns a private `VerifiedFirstOwnerAdmission` bound to this exact canonical
   request. Its timestamps are captured by the authority, never supplied by browser.
   A separate snapshot helper can reuse inspector loaders without prompting twice.
4. `FirstOwnerAdmissionService.record_verified(...)` rechecks live request state,
   never-owned eligibility and bindings after native work. Record a purpose-separated
   one-time authorization in setup request state, not ordinary `AuthGrant` or the
   existing adult `local_presence_receipts` table. The browser receives no bearer
   capability; its non-exportable proof key must still prove the exact request.
5. `consume_verified_in_uow(uow, admission, exact_request)` performs exact stored
   binding/generation/deadline, never-owned and unconsumed comparisons inside the
   same final transaction as challenge consumption, canonical credential insertion,
   current-owner installation, permanent setup/first-pair closure and cancellations.
   Native authentication and WebAuthn verification happen outside the writer lock.
   This capability can authorize only first-owner registration, never later actions.

Existing local presence lifetime is 60 seconds (`_LOCAL_PRESENCE_SECONDS`), ordinary
WebAuthn ceremonies and recovery grants use 120 seconds. Adopt a 60-second admission
window from native confirmation and cap by request/challenge expiry; check at issue
and final consume. A 120-second challenge does not extend native admission. Reject
future timestamps, invalid ordering and clock rollback; use a monotonic deadline
while in-process. Expiry/cancellation requires fresh admission, with no ownership
committed. Persisted request identity supports ambiguous-commit reconciliation;
restart must not revive a pending native result or create a replacement owner.

## Offline test requirements (no native calls)

- Positive: real production composition uses concrete inspector/authenticator and
  OS-derived account source; instrument fake Security/Quartz/LA modules, passwd,
  console subprocess and installed-authority loader, not pretrusted bool receipts.
  Assert fresh context/purpose, before/after probes, exact account/target/request and
  successful one-time consumption on a fixture with no owner/adult rows.
- Reject wrong real/effective/console UID, wrong home/installation/artifact owner,
  target/key/generation mismatch, unsafe or missing authority, legacy/unknown history.
- Reject SSH, remote Security session, screen sharing, locked/off-console/unlogged-in
  GUI, unavailable/malformed probes, unsupported platform, OS policy unavailable,
  refusal, timeout and exceptions. Prompt must not start for invalid initial state.
- Change account/session/lock/remote/installed approval during authentication; deny.
  Deliver success after cancellation/timeout/request expiry; no row or grant appears.
  Assert native invalidation occurs and UI event loop remains responsive.
- Exact 60-second expiry fails; stale/future/rollback time fails; challenge expiry
  wins if earlier. Never refresh an old observation by resetting issued-at.
- Alter each binding field, browser key, nonce, intended owner, origin/RP or challenge;
  replay/concurrent consumes, in-flight pairing activation/closure and request
  replacement deny or serialize correctly. Test rollback and ambiguous commit by
  reconciling original request, never retrying creation under a new identity.
- Ensure ordinary presence/recovery still reject no-subject use, native admission
  cannot authorize provider/device/family actions, and recovery display/lockout test
  remains required before family enrollment. Existing adapter fixtures live at
  `tests/security/test_local_presence.py`; extend them with deferred callbacks.
