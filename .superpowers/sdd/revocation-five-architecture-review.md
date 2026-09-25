# Revocation five — independent architecture review

2026-09-25. **No concrete source blocker found for the planned five singleton migrations.** Read the complete next plan, all five original bodies and relevant helpers, the accepted `identity_base` branch, real composition/scope/consent paths, revocation worker and heartbeat/task cleanup. This is source-supported compatibility, not an applied-source or runtime verdict. No Python/import/runtime/native/Git/network execution or Python edits.

## Exact accepted composition

`tests/owner_lockout_support.py:2033` builds the full identity container with its existing accounting factory, exact budget guard, real closed-enrollment authority, clock and keys. Its `identity_base` branch at line 2066 inserts the accepted canonical credential, reconciles the installation fence, and yields that same container/services/factory/guard; it neither runs recovery qualification nor starts workers. The additional accepted owner/credential does not collide with any of these five fixed synthetic household/subject IDs. No original assertion requires globally empty identity/authentication tables.

`bootstrap/container.py:4688` uses the same defaults as the five old builders: absent experimental search, action authorities not installed, no privacy override. Its exact transactional handlers, post-commit handler set, search registry and worker instances are built at lines 4624–4806 over the supplied factory. The provider revocation ports receive that exact budget guard. The case's keys match `_task1_test_keys()` field-for-field; use `case.keys` without a new key/factory composition.

This preserves the facade test's seven attributes, exact four-handler name set, four non-null service assertions and budget-guard identity. The authentication test retains the actual ordered failures: `_require_action_binding` runs before SQL, then the valid-shaped binding reads the missing grant and raises `auth_grant_required` (`services/auth/local.py:690–709`). An unrelated accepted WebAuthn credential cannot satisfy the fixed nonexistent grant ID. Keep one owned rollback original and create no grant.

## Biometric consent authority is a compatible nonfamily seam

The original test's `AuthContext` is explicit, synthetic service input, not an actually consumed WebAuthn grant. Preserve it and its real parameter commitment/HMAC-signed receipt; do not describe the migration as proving authentication issuance or family eligibility.

`ConsentService.revoke` (`services/identity/consent.py:708`) verifies the command parameter binding and the supplied passkey-source/binding/age/actor relationship (`:590–620`). It then opens its own already-composed scope if none is active. It does not call `authentication.consume_in_uow`, an owner-family guard, or the closed-owner scope projection. Inside the original it requires an active subject and matching command household, then adult self-consent (`:803–828`); this permits retaining the original distinct adult/household instead of substituting the accepted owner.

The real `InstallationOwnedMutationScope.open` acquires its existing authority lease **before** original allocation and closes the original positively before lease release (`services/transactions/installation_mutation_scope.py:113`). Mere lease entry acquires ownership custody; household/owner discovery is a separate method (`deploy/owner_lockout_scope.py:75,102`). Consent revoke never invokes that family-specific discovery. Thus there is no need for a fake scope, owner promotion, fabricated qualification, extra authority, or new native lifetime. Call `case.services.consents.revoke` directly inside the tracked exercise; do not hold an outer original around it.

The actual biometric cascade remains the builder's `BiometricConsentRevocationHandler` (`bootstrap/container.py:4428`; `identity/revocation_handlers.py:198`): cancel only the consent modality, revoke its templates, invalidate speaker identity, and audit each erased template. Retain all six original final predicates: speaker cleared; activity updated; face enrollment cancelled; face template revoked/expired at returned receipt time; voice template unchanged; filtered erasure-audit count exactly one. Use `revoked.created_at`, since receipt ordering may advance beyond the seed time. Existing fixture audit history must not be cleared or mistaken for an extra erasure event.

## Transactional rollback/commit remains distinct

Keep the original synthetic adult, placeholder receipt, enrollment/template and route-envelope rows as direct handler inputs. They are not claimed genuine issuance or new authorization. Invoke the same three actual handlers and exact generation/reason/time arguments.

The first `owner_original` block must exit **without explicit commit or rollback**, preserving the original implicit rollback oracle. Read back the unchanged capturing enrollment, null template timestamps and exact route JSON. The second block must explicitly commit, then verify cancelled enrollment, both template timestamps, and deleted route. Do not collapse the blocks, wrap handlers in an unrelated scope, or replace the first exit with an explicit rollback. The ownership helper adds positive release proof without changing this transaction distinction.

## Controlled search: admission and cleanup

The case exposes every needed real collaborator. Preserve actual budget reservation and mark-sent calls; original route issue and consumption in **separate** committed originals; actual cascade; and the real `run_one_periodic_drain`. Do not seed settlement results or replace cancellation with a stub. The synthetic `cast(AuthContext, object())` input belongs to the existing direct cascade test; `SubjectAuthorityRevocationCascade.apply_in_uow` explicitly discards it (`subject_revocation.py:502`) and verifies the generation transition before enqueuing and signaling.

Commit signaling only sets the worker event (`subject_revocation_worker.py:99`); it does not start its loop. Keep both tasks live before commit and immediately after exit, then require first real drain 1, target cancellation only, exact ambiguous-call/settled-reservation tuples, one cost-ledger row and second drain 0. The actual provider handler cancels registered local subject work before conservative settlement (`subject_revocation_handlers.py:336`); the registry claims no remote provider recall.

The plan's narrow cleanup strengthening is necessary: put **both task creations and startup waits inside the cleanup `try`**, retain every successfully created task, and cancel/gather all of them before the canonical exercise exits. The original `try` starts too late to cover a startup failure. Keep `_tracked_controlled_first_pass` unchanged, including `finally: tracked.close()`; these parked tasks themselves do no SQL.

Real heartbeat operation/tick tasks are part of the existing worker, not replacement native owners. `LeaseHeartbeatRunner.run` owns them and cancels/gathers the tick on normal completion and pending work on error (`subject_revocation_handlers.py:168–202`). The accepted fake clock lacks `sleep_until`, so `_Task1RuntimeClock.sleep_until` uses its existing cancellable `asyncio.sleep` fallback (`bootstrap/container.py:4296`). Do not add a clock adapter, auto-advance it, start the periodic loop, or suppress cleanup failures. Completion within existing canonical/process bounds still requires ROOT's runtime evidence; source inspection cannot guarantee timing.

## Closed-data and scope boundaries

Use one canonical tracked exercise per selected test. Canonical setup callbacks return `None`; read callbacks materialize exact tuples/scalars/JSON strings before leaving the SQL worker. Convert `.one()` results to builtin tuples **inside** callbacks, including the nested provider/reservation result. Perform the biometric audit scan/count in the callback. Never transfer a SQLAlchemy Row/RowMapping, Result, generator, engine, task, scope, or service through `run_sync`.

Use `owner_original` for explicit async repository transactions and `_canonical_sql` for raw seed/read callbacks. Service-managed originals and worker-managed originals stay on the exact accepted factory and must positively close; the fixture remains the sole factory/engine closer. No new fixture or production change is indicated.

All five original singleton obligations are compatible with this boundary. Leave the three malformed-constructor tests and unrelated shared helpers untouched. If ROOT applies and verifies these five, the direct-expression counter can fall by exactly five; that is neither module-wide migration nor a whole-suite/home/family-goal completion claim.
