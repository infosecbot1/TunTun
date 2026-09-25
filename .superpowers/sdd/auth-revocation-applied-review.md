# Applied local-authority revocation migration — source review

2026-09-25. **PASS: no blocking source/spec/quality finding.** The applied target and import/plugin changes match `auth-revocation-accepted-delta.md`. This review used read-only source inspection and Markdown only; no Python/import/test/native/runtime or Git operation was performed.

Reviewed applied file SHA-256: `a1e2064a22b989ed2a4bf80d79a98a4b73772200661fe7f04f0483d35be2ffc2`. Proposal SHA-256: `e0d300503bf9a6bfd021c62c51c0d3a4a0cb8910ffaf870776d74aef68b59106`.

## Semantic preservation

In `tests/integration/identity/test_local_authentication.py:3598–3738`, the one locally parametrized `identity_base` test retains:

- Real `_bootstrap(auth).provision_credential` using the original passkey/owner-admin factor/capability and `_OWNER_PASSKEY_SECRET`.
- Actual open `PASSKEY_VERIFIED` `timer.cancel` challenge with the original random timer ID and `reason="subject revoked"`.
- Actual `CONFIRMED` `timer.create` challenge and `CONFIRM` verification, duration 300 / label `tea`; its original grant remains unconsumed until revocation.
- Actual `PASSKEY_VERIFIED` `access.change` challenge/verification and `open_local_admin_session`, with resource type `access`, ID `None`, loopback access, and expected access version 1. All authentication responses use the same accepted clock time.
- Actual composed `action_authorities.revoke_in_uow` with the unchanged `through_generation=2`, `reason="profile_revoked"`, household/owner, and `now`, followed by commit.
- All four exact SQL selection predicates and all four assertion lines unchanged: credential `(0, utc_storage(now))`; challenge `("expired", utc_storage(now))`; grant consumption at `now`; admin-session revocation at `now`.
- Retry of the same confirmation grant and binding, exact `PermissionError` match `auth_grant_already_consumed`, then explicit rollback. There is no substituted inactive-owner, stale-generation, or recovery-qualification denial.

The readback converts the four real rows to tuples before its original closes. This preserves the original row/index assertions without retaining live connection resources.

## Scope, helpers, and ownership

The target uses only `case.identity`, `case.services`, `case.factory`, accepted keys/time, and existing household/current owner. The exact authentication factory check remains real. One `_canonical_await` tracks the complete service sequence; commit and denial transactions use `owner_original`; `_canonical_sql` owns and rolls back the read original on that worker.

The target contains no engine access, engine/factory construction, duplicate household/owner seed, `aclose`, substitute closer, fake grant/principal, new authority, or qualification. The fixture remains the sole owner/closer. The handler's normal revocation of the accepted base credential is not relabeled as a WebAuthn ceremony or family qualification.

`_bootstrap` at lines 3741–3744 and `_binding` at lines 3983–4010 match the pre-application source read during proposal preparation; the latter still commits canonical parameters using the supplied real keys. The immediately preceding test's privacy assertions and its own legacy `finally/aclose`, plus the immediately following credential-row helper, are unchanged in the inspected source. The changed imports/plugin declaration are precisely the proposal: remove the now-unused full-builder and `migrated_database` imports, import the two existing canonical helpers, expose the existing fixture plugin. Only the target receives the indirect marker.

No neighboring edit was found in those inspected blocks. A full pre-application file snapshot was not available for this review, so this is not an independent byte-for-byte claim for every unrelated test elsewhere in the large file. It does not authorize or accept the remaining legacy module tests.

## ROOT-owned execution evidence

ROOT reports the selected node and fixture cleanup completed successfully. The recorded `.superpowers/sdd/auth-revocation-first-terminal.json` corroborates exit code 0 / `1 passed, 2 warnings in 1.83s` (result `967412`). This reviewer read that saved result but did not execute or rerun the test. No broader runtime or whole-goal claim follows.
