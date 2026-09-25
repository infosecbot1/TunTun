# Persona profile-version coherence — root verification

Date: 2026-09-20. This is bounded local verification, not Phase1 completion or release acceptance.

## Fresh root matrix

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_profile_persona_version_coherence.py tests/unit/identity tests/integration/identity/test_profile_consent_migration.py tests/integration/identity/test_profile_revocation.py tests/integration/identity/test_consent_revocation.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/unit/api/test_profile_action_mapper.py tests/integration/test_personalized_conversation_workflow.py tests/unit/persona tests/acceptance/test_bilingual_personas.py tests/contract/test_dependency_direction.py

618 passed, 1 skipped, 1 warning in 62.28s (0:01:02)
exit 0
```

This final run is on frozen v2, including the strengthened audit rollback test; an earlier v1 run also passed618 cases in73.26s. The only skip is the existing default-corpus-absent test in tests/acceptance/test_bilingual_personas.py:81, conditional on the synthetic corpus being provisioned in this checkout. Its exact reason was separately confirmed with pytest -rs: default synthetic fixture corpus is provisioned in this checkout. It does not skip any new persona-version regression. The sole warning is the existing LangGraph allowed_objects pending deprecation.

The selection covers all unit identity tests, the real migrated SQLCipher label/version and consent regression, direct repository migration/CAS cases, profile/consent/subject revocation, owner mutations/results, actual lifecycle mapper, personalized conversation, persona construction/language and dependency direction. Test fixtures are synthetic; this proves neither physical acceptance nor a production deployment.

## Static checks

- Ruff check: all checks passed for the seven changed Python files.
- Ruff format --check: seven files already formatted.
- Python compileall -q: exit0 for those files.
- Strict mypy with --follow-imports=silent and the configured source MYPYPATH: success, no issues in all three changed production modules. Existing unused LocalAuthentication/Quartz/Security configuration-section note only.
- git diff --check: exit0.
- After the v2 test-only improvement, root reran seven-file Ruff/format/compile successfully. All production hashes remained unchanged since strict mypy passed.

## Source and preservation audit

All nine selected source/test hashes, including the two unchanged optional unit modules, were identical before and after the root test matrix. Frozen hashes:

```text
0b26af23b20827b869e14854e1dde78e16735a640bd3e19d6df8ae1042923ff9  apps/core/src/tuntun_core/services/identity/profiles.py
38ab3030edc3da2159b3ec37dbddc48d023c23c4f5c374ab1eb2231d6d6bf088  apps/core/src/tuntun_core/services/transactions/identity_uow.py
bedebc06c89d88396fd1fded9a3e2b7cc5a90c357ba9ee9138aa205f8f66bcee  apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py
d2dc227633bff1697412923869fece1e9fbbae7150009b3b18e65bad7fbc9094  tests/identity_support.py
db20fe5628bd9ee0fdc3b78a427f7f422e0cffec700b0fe4a70168714f8e6894  tests/integration/identity/test_profile_consent_migration.py
36f66f7ff0bdf7963a2c53883995cd4cc8f62cc8b78c1c96a70fa7f64c575909  tests/unit/identity/test_profiles.py
196ea37a959529f16cec127121ec257bfcc2a451b39592164c036af3db65cce0  tests/unit/identity/test_profile_fail_closed_tail.py
2f6df00efcecf6858053385ca87981d91b792d650223d207d164a8233022cc31  tests/integration/storage/test_profile_persona_version_coherence.py
57479d4b946797e2e6cce1519eb9e588f9b1a203f69557d6da78253ee7202638  tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
```

Full pre-task dirty-file baseline: 121 paths. 118 remain byte-identical. The only three overlapping dirty files changed were identity_repositories.py, tests/identity_support.py, and test_profile_consent_migration.py, all authorized task files. The additional production modules were clean at the dirty-file baseline; their exact pre-task copies were independently diffed. Optional existing unit modules remain byte-identical to their backups. The exact-baseline review package excludes all prior accepted work.

HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09. Index has no staged diff. No installs, network, real-system access, commits, activation or publication occurred.

## Scope limits

- No already-inconsistent historical row recovery; old-version ciphertext guessing is absent.
- Revocation/deletion/tombstone ciphertext retention and inactive-profile read policy unchanged.
- Owner-read Group1, installed owner transport, remaining project integrations and attended physical/release gates remain unfinished.
- Independent task and final integrated review verdicts are recorded separately; this file alone does not accept the slice.
