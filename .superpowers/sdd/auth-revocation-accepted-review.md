# Local-authority revocation migration — independent source review

2026-09-25. **No blocking source/spec/quality finding in the complete `auth-revocation-accepted-delta.md`.** Read original target, `_binding`/`_bootstrap`, real authentication/session/revocation/approval-closure implementations, and accepted identity-base/custody APIs. Source/Markdown work only; no Python/import/runtime/native or Git execution. ROOT owns application and selected-node verification.

## Original semantic oracle preserved

The one original definition remains one test-local `identity_base` case. The complete original service sequence is retained: offline bootstrap of `_OWNER_PASSKEY_SECRET` as passkey/owner_admin; open PASSKEY_VERIFIED `timer.cancel` challenge with reason `subject revoked`; real CONFIRMED `timer.create` grant for 300 seconds/`tea` using `CONFIRM`; and real passkey `access.change` grant for loopback/version 1 consumed by actual `open_local_admin_session`. No successful grant/principal or auth validator is fabricated.

The actual composed `action_authorities` handler still runs in one committed caller original with the same household/subject, `through_generation=2`, reason `profile_revoked`, and current accepted time. All four SQL selections and exact assertions survive: credential `(0, utc_storage(now))`, open challenge `("expired", utc_storage(now))`, confirmation-grant consumption at now, and admin-session revocation at now. The original confirmation grant and binding are retried in a new owned original; exact `PermissionError` match `auth_grant_already_consumed` and explicit rollback remain.

The handler updates these authority rows without changing subject active/generation. Thus the consumed-grant denial is not replaced by an earlier inactive-subject/generation/qualification denial. The actual closure collaborator remains `SqlActionApprovalClosureWriter`; an empty pending-proposal selection is the original scenario, not an allow stub. No action runtime or new facade is needed.

## Real authority, time and custody

The proposal reuses the fixture's exact full container/services/authentication/factory/keys/clock/current owner. It asserts container-service and observed factory identity, and calls the actual authentication factory check. All bindings continue using the unchanged real commitment helper on accepted action-parameter keys. Accepted time is used consistently; the fixture clock is not advanced or backdated.

The entire service sequence runs in one `_canonical_await` tracked worker. Service-internal originals use that same observed factory; explicit writer and rollback originals use `owner_original`; `_canonical_sql` executes the four-row read in an owned rollback original on that same worker and materializes tuples before release. No engine access, factory construction, local closer, resource reopen, second owner or custody transfer remains in the target. Shared fixture finalization is unchanged.

Actual revocation also revokes the same owner's canonical credential already seeded by `identity_base`. This is a valid existing handler effect; the fixture finalizer requires physical release, not an active-credential invariant. That fixture credential is synthetic canonical input, not proof of authenticator issuance. The retained offline local-secret passkey flow is not WebAuthn, attended recovery, or family qualification. No family mutation scope or new qualification is entered.

## Scope and verification

The removed full-builder import and imported `migrated_database` fixture are used only by this target in the inspected original. Other imports/helpers and neighboring tests retain their existing uses/owners. Only this definition has the indirect marker; plugin registration merely exposes the accepted fixture. The patch removes the file's single direct full-builder expression, but does not accept the remaining legacy tests or the whole module.

The proposal's pytest line identifies the correct exact parametrized node; ROOT must still execute it through the existing approved bounded runtime envelope, not treat the illustrative bare command as a new execution policy. No passing-test, new native ownership, installed/home, or whole-goal claim follows from this source review.
