# Durable child-trial consent repair map

2026-09-20. Read-only plan for a separate repair of the confirmed
`private_beta_child_trial` persistence drift. This does not implement the repair,
change the owner console, or run a database/test/runtime probe.

## Scope boundary

The approved release ceremony already requires a durable consent receipt for each
enrolled child. The verifier must reopen the **same** receipt at child-stage start
and at verification time and prove exact receipt ID, child subject, current guardian,
guardian generation, purpose `private_beta_child_trial`, current grant, policy
version, creation no later than stage start, and non-expiry
(`scripts/release_ceremony_composition.py:149-224`; call site
`scripts/record_family_stage.py:1020-1041`). The release plan freezes that authority
at `docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:7082-7091`
and exports the corresponding receipt IDs for Ceremony D at `:8364-8377`.

Those requirements make SQL persistence plus child/current-guardian policy mandatory
independently of any browser surface. The still-unanswered question—whether this
purpose is displayed/manageable in the owner console or remains ceremony/CLI-only—
must not block or broaden this storage/authority repair.

## Current gap

- Domain, action, API, export and release-verifier code already recognize the ninth
  value (`domain/profile.py:20-29`, `packages/contracts/.../actions.py:369-382`,
  `services/data_lifecycle/export.py:1912-1925`).
- `ConsentService` can grant it to a child through generic guardian authority, and
  `require_current` revalidates current guardian state. It does **not** explicitly
  reject owner/adult subjects for this child-only release purpose
  (`services/identity/consent.py:372-445,510-538`).
- SQL rejects every ninth-purpose insert: the immutable historical migration
  `0002_profiles_consent_enrollment.py:96-115` permits only the original eight.
- The repository is already enum-generic. `_insert_consent_receipt`,
  `_consent_from_row`, `latest`, and `append_replacing_current` need no production
  behavior change (`adapters/sqlcipher/identity_repositories.py:232-247,490-598,
  831-901`). Its eight-current-pointer ceiling should remain: an eligible child has
  six base purposes plus durable memory and child trial.
- Root has reproduced the stale exact-enum assertion in
  `tests/contract/test_v1_types_and_ports.py:2099-2110`: one focused test fails only
  because `private_beta_child_trial` is the extra current value. Evidence is appended
  to `.superpowers/sdd/owner-consent-surface-audit.md`.

## Exact implementation map

### 1. Add one forward migration; do not edit `0002`

Create
`apps/core/migrations/versions/0016_private_beta_child_trial_consent.py` with
`down_revision = "0015_owner_action_sessions"`.

Upgrade requirements:

1. Require the exact expected existing `consent_receipts` schema text before any
   change. Replace only the closed purpose `CHECK` so it contains the original eight
   plus `private_beta_child_trial`.
2. Add a database structural check for the ninth purpose matching its approved
   guardian receipt shape: non-null guardian, explicitly non-null guardian generation
   at least one, and
   `actor_id = guardian_id`. The database cannot prove that the referenced subject is
   K2/N1 or that this is the *current* guardian; the service/UoW must do that.
3. Preserve every column, unique constraint, existing check, index, and both incoming
   foreign keys from `enrollment_sessions.consent_receipt_id` and
   `biometric_templates.consent_receipt_id`. Do not rebuild/drop the referenced table.
4. Increment SQLite `schema_version`, turn `PRAGMA writable_schema` off in `finally`,
   and require both `PRAGMA integrity_check == ok` and an empty
   `PRAGMA foreign_key_check` before returning.

The repository already uses this exact-schema-rewrite pattern for constraint changes
in `0014_argon2id_human_credentials.py:42-101`, while
`0015_owner_action_sessions.py:62-121` explicitly uses it to preserve a heavily
referenced table. A batch table rebuild risks retargeting/dropping incoming foreign
keys and is unnecessary for this one-literal/check amendment.

Downgrade requirements:

1. Before rewriting the check back to eight values, query for **any** historical
   `private_beta_child_trial` row, granted or revoked. If one exists, raise a stable
   `RuntimeError` and leave the database/revision unchanged. Deleting or silently
   coercing release authority is forbidden.
2. With no ninth-purpose rows, require the exact upgraded schema, remove only the
   ninth-purpose guardian check, restore the original purpose check, increment
   `schema_version`, and rerun integrity/foreign-key checks.

This follows the fail-closed downgrade precedents in
`0014_argon2id_human_credentials.py:30-40` and
`0015_owner_action_sessions.py:50-61`.

### 2. Close the child-only service policy

Modify `apps/core/src/tuntun_core/services/identity/consent.py` only at the existing
purpose-policy gates:

- `_require_subject_authority(...)`: reject `PRIVATE_BETA_CHILD_TRIAL` unless the
  loaded profile class is K2/N1, before reading or writing a receipt. The existing
  child branch then enforces exact current guardian ID/generation for grant/revoke.
- `require_current_in_uow(...)`: reject the purpose for owner/adult profiles before
  receipt lookup. For K2/N1, retain the existing HMAC, active-profile, receipt-time,
  and exact current-guardian checks.

Do not add an owner exception, alternate actor, release-verifier bypass, or new public
purpose. Do not change `verify_receipt(...)` into a profile authority API; it lacks a
profile/current-guardian read, and the release path correctly uses `require_current`.

No expiry change is justified by the approved contract. The verifier accepts a
non-expiring current receipt and, if `expires_at` is present, rejects expiry at or
before verification. A mandatory child-trial lifetime would be a separate policy
decision.

### 3. Repository and pointer behavior: tests, not new code

`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py` should remain
unchanged unless a failing test exposes a defect. Add SQL-backed coverage proving:

- append/commit/row decode/latest/current work for the ninth enum;
- the current receipt pointer is updated atomically and replacement/revocation remove
  the old current grant exactly as for other purposes;
- six base child grants + `child_durable_memory_v1` +
  `private_beta_child_trial` fit the existing eight-pointer ceiling; a ninth current
  pointer still fails before insert;
- malformed guardian shape is rejected by SQL and stale/reassigned guardian state is
  rejected by the service.

The `subjects.current_consent_receipt_ids` 512-byte bound and repository limit of
eight (`identity_repositories.py:490-542`) require no schema widening.

### 4. Update exact contracts and head-migrated fixtures

Required test/source edits:

- `tests/contract/test_v1_types_and_ports.py`: add the already-approved ninth literal
  to `test_prepared_consent_action_schema_has_exact_durable_purposes`.
- `tests/unit/identity/test_consent.py`: retain the existing positive child/guardian
  case and add owner/adult denial-before-repository-read, stale guardian generation,
  reassignment, revoke, and current-check cases for this exact purpose.
- `tests/integration/identity/test_profile_consent_migration.py`: update only the
  **head-schema** purpose expectation to nine, assert the new guardian-shape check,
  and add real SQL `ConsentService` grant/current/revoke/pointer tests. Tests that
  deliberately migrate only to historical `0002` must continue expecting its
  original eight-purpose schema.
- `tests/acceptance/test_release_ceremony_family_actions.py`: add one SQL-backed
  verifier case using a durably stored child/current-guardian receipt, then prove
  replacement, revocation, guardian reassignment, wrong receipt ID, or expiry denies.
  Existing fake-service tests at `:67-143` remain useful but do not prove persistence.
- `tests/integration/storage/test_migrations.py`: assert the new single head and
  predecessor; test upgrade preservation, the exact new checks, direct invalid-row
  rejection, clean downgrade/re-upgrade, fail-closed downgrade with both granted and
  revoked ninth-purpose history, unchanged incoming FKs/indexes/rows, and integrity
  checks.
- `tests/identity_support.py`: import/apply `0016` after `0015` in the shared
  `migrated_sqlcipher_engine` setup and downgrade it before `0015` in the companion
  teardown path. This is the fixture used by the identity and release-composition
  integration tests.

Packaged/current-head surfaces must also move from `0015` to `0016`:

- `apps/core/pyproject.toml`: force-include the new migration asset.
- `Makefile`: wheel smoke must assert the new file exists, the encrypted database
  reaches `0016`, and the packaged head schema accepts the ninth purpose.
- `tests/unit/test_package_smoke.py` and `tests/security/test_scenario_guard.py`:
  track the new packaged file/head.
- Update hard-coded **current-head** assertions (not tests intentionally targeting
  old revisions) in `tests/integration/deploy/test_core_macos_lifecycle.py`,
  `tests/security/test_identity_negative_reachability.py`,
  `tests/integration/storage/test_durable_face_liveness.py`,
  `tests/integration/storage/test_owner_action_sessions.py`, and
  `tests/integration/storage/test_enrolled_face_templates.py`.

No change is required in `ConsentPurpose`, `ConsentActionDraft`, generated owner API
artifacts, profile export parsing, `record_family_stage.py`, or
`release_ceremony_composition.py`; those already accept/enforce the approved purpose.

## Verification commands for the repair turn

Use installed/offline dependencies and a private temporary cache/database only:

```text
.venv/bin/python -m pytest \
  tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes \
  tests/unit/identity/test_consent.py \
  tests/integration/identity/test_profile_consent_migration.py \
  tests/acceptance/test_release_ceremony_family_actions.py \
  tests/integration/storage/test_migrations.py -q --tb=short
```

Then run the package/head consumers:

```text
.venv/bin/python -m pytest \
  tests/unit/test_package_smoke.py \
  tests/security/test_scenario_guard.py \
  tests/security/test_identity_negative_reachability.py \
  tests/integration/deploy/test_core_macos_lifecycle.py \
  tests/integration/storage/test_durable_face_liveness.py \
  tests/integration/storage/test_owner_action_sessions.py \
  tests/integration/storage/test_enrolled_face_templates.py -q --tb=short
```

Static verification should cover the new migration, consent service, changed tests,
and packaging metadata with Ruff format/check, strict mypy for the changed production
modules, Python compilation, `git diff --check`, and the existing core wheel smoke.
Do not run a real release ceremony or use real household data.

## Migration and authority risks

1. **Referenced-table rewrite:** rebuilding `consent_receipts` can disturb its two
   incoming FKs. Exact guarded schema-text replacement plus integrity/FK checks is
   the established safer pattern, but `writable_schema` must always be restored.
2. **Unvalidated schema edit:** changing `sqlite_master` does not substitute for
   explicit old/new schema-shape checks and row preconditions. Unexpected schema
   text must abort before mutation.
3. **Lossy downgrade:** every ninth-purpose row is release authority/history. A
   downgrade must refuse, including when the latest receipt is revoked or omitted
   from the current-pointer blob.
4. **Child-only authority:** SQL can enforce guardian-shaped columns, not profile
   class or current guardian relation. Grant, revoke, and `require_current` must load
   the active child and compare the exact current guardian generation.
5. **Historical versus head tests:** do not rewrite `0002` or change tests that
   intentionally exercise it. Only the new head should contain the ninth literal.
6. **Pointer cardinality:** do not raise the eight-pointer bound. The legitimate
   child set is exactly eight; accepting both child durable memory and adult web
   search for one profile would indicate a policy defect, not a capacity need.
7. **Release-time stability:** the verifier requires the same receipt at stage start
   and now. Replacement, revocation, expiry, guardian change, corrupt HMAC, or policy
   version drift must remain denial, not fallback to another receipt.
8. **SQL NULL semantics:** the new guardian-shape check must explicitly require
   `guardian_generation IS NOT NULL`; do not rely on `guardian_generation >= 1`
   alone to reject a missing generation in a nullable column. Include that boundary
   in the future synthetic migration tests without altering historical migrations.

## Unresolved choices kept out of this repair

- Owner-console visibility/manageability of `private_beta_child_trial` remains the
  binary product decision recorded in `owner-consent-surface-audit.md`. Neither
  migration nor service authority depends on it.
- A mandatory expiry duration for child-trial consent is not specified by the
  approved release verifier. Do not invent one in this repair.
- The CLI command that produces `tuntun.release-child-trial-consents.v1` is named in
  the release ceremony, but this map does not design a new CLI or owner API. If its
  concrete export command remains absent, that is a separate composition task after
  durable receipts exist.
