# Persona profile-version coherence implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Restore active profile encrypted-label coherence after authorized persona changes as a prerequisite to owner reads.
**Architecture:** Reseal unchanged label at next profile version and CAS-write it with new/cleared traits. Keep existing cryptography, service authority and UoW rollback semantics.
**Tech Stack:** Existing Python3.12 .venv, pytest, SQLCipher, existing ProfileCrypto.

## Global Constraints

- Existing .venv only; no installs/network/new venv.
- No production data/secrets/Keychain/providers/hardware/listener/activation/release.
- No staging/commits/reset/clean/reclone/push/merge. Preserve all prior dirty work.
- Preserve exact household/subject/purpose/profile-version AEAD binding; do not change ProfileCrypto wire format or try old versions.
- Preserve action binding, subject/current guardian policy, replace-consent checks and consent-independent authorized clear.
- Write both ciphertexts and version/timestamp in one CAS/transaction; failure must not partially advance state.
- No changes to revoked/deleted profile visibility, tombstone retention, or historical recovery.
- Work in the existing authoritative linked worktree at unchanged f779ee813929fdcf142d4adc681d2704c83f3a09; exact backups /private/tmp/tuntun-persona-version-before.ssFiF6.

---

### Task 1: Preserve label ciphertext across persona replace/clear

**Files:**
- Modify apps/core/src/tuntun_core/services/identity/profiles.py
- Modify apps/core/src/tuntun_core/services/transactions/identity_uow.py
- Modify apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py
- Modify tests/identity_support.py
- Adapt tests/integration/identity/test_profile_consent_migration.py only for required internal argument.
- Create tests/integration/storage/test_profile_persona_version_coherence.py
- Extend tests/unit/identity/test_profiles.py and tests/unit/identity/test_profile_fail_closed_tail.py only when needed.

**Interfaces:**
- Add the existing real crypto operation to ProfileCryptoPort:
```python
def open_display_label(
    self, household_id: UUID, subject_id: UUID, profile_version: int,
    encrypted_display_label: bytes,
) -> str: ...
```
- Add a required keyword-only argument to the existing internal repository protocol,
  SQL implementation and fake, preserving existing positional arguments:
```python
async def update_persona_expected_version(
    self, subject_id: UUID, expected_version: int,
    encrypted_persona_traits: bytes | None, now: object, *,
    encrypted_display_label: bytes,
) -> Profile: ...
```
- No compatibility default: all current direct repository callers must supply it.

- [x] Add real SQLCipher regression before production changes. Reuse migrated_database,
  task1_test_identity_keys, real ProfileCrypto and the authoritative service/UoW
  construction shown in owner-metadata-contract-check.md. Use genuine exact-bound
  synthetic AuthContext/command and production audit; do not mock ProfileCrypto
  or the method being repaired. Cover replace and clear, successive changes and
  no-personalization-consent clear. Central assertion:
```python
assert updated.version == before.version + 1
assert updated.encrypted_display_label != before.encrypted_display_label
assert crypto.open_display_label(
    updated.household_id, updated.id, updated.version,
    updated.encrypted_display_label,
) == original_label
with pytest.raises(PermissionError):
    crypto.open_display_label(
        updated.household_id, updated.id, before.version,
        updated.encrypted_display_label,
    )
```
  Replacement traits must open at the new version; clear must leave None. Prove
  ciphertexts do not contain the exact synthetic UTF8 label/traits payload.
- [x] Run .venv/bin/python -m pytest -q tests/integration/storage/test_profile_persona_version_coherence.py.
  Record expected RED label-version failures before implementation.
- [x] In update_persona_traits, retain all existing parameter, fresh-passkey,
  actor/household/class and subject/guardian checks; reject inactive/revoked target
  and stale expected version before decrypting. Preserve replacement-consent and
  traits validation before reseal, while clear does not require consent. After
  those checks prepare:
```python
label = self._profile_crypto.open_display_label(
    profile.household_id, profile.id, profile.version,
    profile.encrypted_display_label,
)
next_label = self._profile_crypto.seal_display_label(
    profile.household_id, profile.id, profile.version + 1, label,
)
```
  Pass encrypted_display_label=next_label to the existing update call. Keep
  returned Profile and audit semantics unchanged.
- [x] Atomically include the new label in SQL:
```python
"UPDATE subjects SET encrypted_display_label=?,encrypted_persona_traits=?,"
"version=version+1,updated_at=? WHERE id=? AND version=? AND active=1 "
"RETURNING *"
```
  Parameters are new label, new traits, persisted timestamp, subject ID, expected
  version. Preserve stale CAS failure. FakeProfileRepository updates both fields
  in its same model_copy. Adapt the two existing direct repository test calls.
- [x] Add exact stale/authority/household rejection-before-label-open tests,
  corrupt/swapped-label fail-closed checks, failure rollback (including audit
  failure after UPDATE) and persisted reread proof. Record every new RED boundary
  before its corresponding repair; do not weaken pre-existing expectations.
- [x] Run new module plus tests/unit/identity/test_profiles.py,
  tests/unit/identity/test_profile_fail_closed_tail.py,
  tests/integration/identity/test_profile_consent_migration.py,
  tests/integration/storage/test_owner_profile_mutations.py and
  tests/integration/storage/test_owner_profile_results.py.
  Ruff/format/compile all changed files; strict mypy production modules with
  MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src.
  Compare any unrelated baseline errors, do not suppress or install.
- [x] Self-review exact diff against backups (not HEAD), report RED/GREEN, changed
  files, static checks, caveats and frozen hashes to
  .superpowers/sdd/profile-persona-version-task-1-report.md. No commit.


### Final verification

- [x] Independent downstream regression contribution: new tests/unit/identity/test_persona_profile_lifecycle_compatibility.py runs the real ProfileService followed by the real ProfileLifecycleActionMapper for export/delete after persona replace/clear. It uses the existing in-memory identity harness with real ProfileCrypto; that disclosed boundary complements, not replaces, Task1 real SQLCipher tests. Assert exact Unicode confirmation works at the new profile version and a changed label rejects. Separate file ownership permits parallel test development without modifying the implementation's shared fixtures. Report RED/GREEN accurately in .superpowers/sdd/persona-downstream-regression-report.md.

- [x] Independent task spec/quality review against exact baseline; fix Important/Critical issues and re-review.
- [x] Root integration matrix and frozen-hash/preservation audit; separate final integrated review.
- [x] Update progress/handoff with this prerequisite and remaining owner-read/full-project gaps; no broad completion claim.
