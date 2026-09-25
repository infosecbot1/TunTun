# Installed PTT activation policy worker-boundary repair

## Scope and diagnosis

Only the assigned production module, new storage regression, and this report were
edited. No repository facade changes, installs, network calls, provider calls,
hardware, Keychain, production database access, or git mutations were performed.
The test database is the existing private `migrated_database` fixture: migrations
to head, synthetic 32-byte key, unpooled SQLCipher engine, fixture disposal and
database/WAL/SHM deletion afterward.

`SqlOpenAISpeechActivationPolicyGuard.require_current` returned its public
`OpenAISpeechActivationPolicySnapshot` directly from `AsyncUnitOfWork.run_sync`.
That frozen dataclass has `__post_init__` and `commitment_sha256` methods. The
strict repository result inspector requires generated data-only record shapes;
its rejection was converted into the public commissioning PermissionError.
Existing working data handoffs, such as `_CredentialState` in `services/auth/local.py`,
contain only field data. The same separation is now applied using an exact typed
tuple, avoiding any change to the strict inspector or public snapshot shape.

The worker still loads both reviews through the real `ProviderReviewStore`, checks
their equivalence and runtime identity, and constructs/validates the exact public
snapshot before selecting its immutable field values. After the real worker
handoff, explicit rollback and context cleanup, the caller reconstructs the same
public snapshot. Reconstruction remains inside the existing fail-closed exception
handling. Cancellation is still propagated separately.

## TDD evidence

Before the production edit:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_openai_speech_policy_worker_boundary.py
1 failed, 4 passed, 1 warning in 1.05s
FAILED test_current_policy_crosses_real_worker_boundary_with_exact_values
PermissionError: openai_speech_activation_commissioning_unavailable
```

The valid-review failure occurred in the real guard/UOW path after a real
owner-attended review commissioning into the test database. No fake `run_sync`,
stub policy result, or stub review store was used. The other cases already proved
expired review, malformed stored review, mismatched runtime identity, and worker
cancellation fail closed with connection/ownership release.

After the production edit, the same command returned:

```text
5 passed, 1 warning in 1.43s
```

The valid-policy test asserts exact public type, every field through equality,
the policy commitment, two fresh runtime identity checks, and no boundary-result
quarantine. Every case checks all real UOWs release their sync handle/writer lock,
the factory has no active owner, the transaction lock is free, and all observed
SQLAlchemy/SQLCipher connections have closed before and after factory shutdown.

## Verification

```text
.venv/bin/python -m pytest -q \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py \
  tests/unit/providers/test_openai_speech_activation_commissioning.py \
  tests/unit/providers/test_openai_speech_activation_adapter.py \
  tests/unit/providers/test_openai_speech_activation_cli.py \
  tests/security/test_provider_review_freshness.py
103 passed, 2 warnings in 11.57s

.venv/bin/ruff check \
  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py
All checks passed!

.venv/bin/ruff format --check \
  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py
2 files already formatted

.venv/bin/mypy --strict --follow-imports=silent \
  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
Success: no issues found in 1 source file

git diff --check -- \
  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py \
  tests/integration/storage/test_openai_speech_policy_worker_boundary.py
exit 0
```

Warnings: installed LangChain dependency's pending deprecation for
`allowed_objects`; existing provider_routes fixture plugin import order produces
an assertion-rewrite warning in the combined run. Mypy reports unused unrelated
platform-specific override sections. None is a failed check. Mypy checked the
changed production module with imported modules followed silently; this is not a
whole-repository strict check.

SHA-256 at handoff:

```text
17be9fa20fc21fd86736480d3b755f40870f9191489d9f23faa0788e4809f918  apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
2d292975f047478e2b82c7d3fbf6d238915a77b79e5eb10b5de346101d60f07d  tests/integration/storage/test_openai_speech_policy_worker_boundary.py
```

Root and the installed-rehearsal implementation agent were notified immediately
after focused GREEN. These files are stable for independent review. This report
establishes only the bounded worker-policy repair; it does not claim installed
full-rehearsal completion, physical home play, or whole-project completion.
