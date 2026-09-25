# Task 1 report: active-profile persona version coherence

Status: DONE

## Scope and baseline preservation

- Authoritative worktree remained at `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- Used only the existing `.venv`; no install, network, real system, staging, commit, reset,
  clean, merge, push, listener, activation, or release operation.
- Compared every owned pre-existing file against exact backups in
  `/private/tmp/tuntun-persona-version-before.ssFiF6`, not against HEAD.
- `tests/unit/identity/test_profiles.py` and
  `tests/unit/identity/test_profile_fail_closed_tail.py` remain byte-identical to their exact
  task backups; no task edit was needed. Their dirty/clean status relative to HEAD is prior
  work and was preserved.
- No ProfileCrypto wire-format, historical-version fallback, revocation, tombstone, deletion,
  visibility, or recovery change was made.

## RED evidence

Before the first production edit:

```text
.venv/bin/python -m pytest -q \
  tests/integration/storage/test_profile_persona_version_coherence.py
4 failed, 4 passed, 1 warning in 2.48s
```

Expected failures proved:

- a real SQLCipher/service persona replacement advanced version while retaining the old label
  ciphertext;
- corrupt and subject-swapped display-label envelopes did not fail closed because the label was
  never opened;
- an inactive target fell through to the repository CAS and surfaced as stale rather than being
  rejected as non-current before label processing.

The stale, subject-authority and household rejection-before-open cases and transaction rollback
after an injected production audit append failure already passed at RED, preserving those
existing boundaries. The replacement-without-consent rejection-before-open case was added and
passes against the preserved consent ordering.

## Implementation

- Added the existing `open_display_label` operation to `ProfileCryptoPort`.
- `ProfileService.update_persona_traits` now rejects inactive/revoked and stale targets before
  label decryption, retains authority and replacement-consent/traits validation, then opens the
  current exact-version label and reseals it at `profile.version + 1`.
- Added a required keyword-only `encrypted_display_label` argument to the internal repository
  protocol, SQL implementation, and fake. No default or compatibility fallback was introduced.
- SQL now CAS-updates display-label ciphertext, persona ciphertext/NULL, version, and timestamp
  in one statement and transaction.
- The fake repository mirrors the same atomic model update, and both existing direct SQL
  repository calls supply the required label argument.

The real SQLCipher regression covers replace then clear as successive transitions, exact Unicode
label preservation, new traits at the new version, old-version rejection, persisted rereads,
plaintext absence, corrupt/swapped envelopes, stale/authority/household/inactive and missing
replacement-consent ordering, and audit-failure rollback. Before clear it appends a genuine
HMAC-signed personalization revocation receipt and explicitly proves the production consent
reader rejects it; authorized clear then succeeds without consent.

## GREEN and verification evidence

Focused GREEN after implementation:

```text
tests/integration/storage/test_profile_persona_version_coherence.py
8 passed, 1 warning in 2.78s
```

After the explicit signed-revocation and replacement-consent evidence was added, the focused
module contains 9 collected cases (parameterized boundaries included in pytest's total below).

Targeted unit plus new SQLCipher module:

```text
100 passed, 1 warning in 3.44s
```

Required six-module matrix:

```text
.venv/bin/python -m pytest -q \
  tests/integration/storage/test_profile_persona_version_coherence.py \
  tests/unit/identity/test_profiles.py \
  tests/unit/identity/test_profile_fail_closed_tail.py \
  tests/integration/identity/test_profile_consent_migration.py \
  tests/integration/storage/test_owner_profile_mutations.py \
  tests/integration/storage/test_owner_profile_results.py
194 passed, 1 warning in 65.58s
```

The independently owned downstream lifecycle compatibility module also passed `2 passed`.

Static checks:

```text
ruff check (all six task-changed source/test files): All checks passed
ruff format --check: 6 files already formatted
python -m compileall -q: exit 0
strict mypy on all three production modules with required MYPYPATH:
Success: no issues found in 3 source files
git diff --check: exit 0
```

The sole pytest warning is the existing LangGraph `allowed_objects` pending-deprecation warning.

## Changed files and frozen SHA-256

```text
0b26af23b20827b869e14854e1dde78e16735a640bd3e19d6df8ae1042923ff9  apps/core/src/tuntun_core/services/identity/profiles.py
38ab3030edc3da2159b3ec37dbddc48d023c23c4f5c374ab1eb2231d6d6bf088  apps/core/src/tuntun_core/services/transactions/identity_uow.py
bedebc06c89d88396fd1fded9a3e2b7cc5a90c357ba9ee9138aa205f8f66bcee  apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py
d2dc227633bff1697412923869fece1e9fbbae7150009b3b18e65bad7fbc9094  tests/identity_support.py
db20fe5628bd9ee0fdc3b78a427f7f422e0cffec700b0fe4a70168714f8e6894  tests/integration/identity/test_profile_consent_migration.py
3aa65ce2bcea62085ab6ab085063ec1d6c708faf2c64619ace3b5d6477b6de63  tests/integration/storage/test_profile_persona_version_coherence.py
```

Exact pre-task backup SHA-256 values used for review:

```text
28bc78bde8bafa46f9b45fc5dd450ba88c8e87b4fc9ebe1b67878910ebb43e90  profiles.py
8f7ca6505b6e456b5762ecf3890d621598178ec1b6d3e222eb1be8bef8f14f4f  identity_uow.py
d581f04577f6885da7f71e39c8db4d6de7449a8ea3d5ee13582439fb3b4c8e02  identity_repositories.py
b4430191cd73b820ec63de97e4cd0eea7c8dd75967ba8e49826309afabed9852  identity_support.py
2f810fcac374f3fb7c5032ea30c775c54fc0214a1ff589b739cefeb7a71d91b2  test_profile_consent_migration.py
36f66f7ff0bdf7963a2c53883995cd4cc8f62cc8b78c1c96a70fa7f64c575909  test_profiles.py
196ea37a959529f16cec127121ec257bfcc2a451b39592164c036af3db65cce0  test_profile_fail_closed_tail.py
```

## Caveats

- This task intentionally does not repair already-inconsistent historical rows and does not
  change retained ciphertext handling on revocation/deletion/tombstoning; those remain separate
  work exactly as scoped.
- No commit was created. Independent exact-baseline review and root integrated verification
  remain the controller's next gates.

## Post-review coverage refinement

The approved task review in `profile-persona-version-task-review-v1.md` identified one Minor
rollback-evidence improvement. No production or shared-helper source changed. The SQLCipher audit
failure case now begins with genuine non-NULL traits encrypted at profile version 1, proves that
envelope opens to the expected traits, advances the synthetic clock by one second, then attempts
an authorized clear whose audit append raises. Its persisted reread separately proves exact
rollback of display-label ciphertext, persona-traits ciphertext, version, and `updated_at`, plus
whole-profile equality.

Fresh focused evidence after that test-only refinement:

```text
.venv/bin/python -m pytest -q \
  tests/integration/storage/test_profile_persona_version_coherence.py
9 passed, 1 warning in 2.62s

.venv/bin/ruff check tests/integration/storage/test_profile_persona_version_coherence.py
All checks passed!

.venv/bin/ruff format --check tests/integration/storage/test_profile_persona_version_coherence.py
1 file already formatted

.venv/bin/python -m compileall -q \
  tests/integration/storage/test_profile_persona_version_coherence.py
exit 0

git diff --check -- tests/integration/storage/test_profile_persona_version_coherence.py
exit 0
```

The warning remains the same pre-existing LangGraph `allowed_objects` pending-deprecation warning.
The final superseding SHA-256 for the only refined file is:

```text
2f6df00efcecf6858053385ca87981d91b792d650223d207d164a8233022cc31  tests/integration/storage/test_profile_persona_version_coherence.py
```
