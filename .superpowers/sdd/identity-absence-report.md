# Identity negative-reachability test report

Status: accepted after independent v2 review and fresh root verification. See
identity-absence-review-report-v2.md; only the test-only available-surface contract
is complete, not full Task4 or production activation.

Added five tests using actual action/consent/settings/offline registries, owner
application route registration/OpenAPI/route contract, authenticated capabilities,
and real head-migrated SQLCipher schema. Positive controls assert known actions,
consent purposes, settings, owner paths and biometric tables. Route checks also
normalize slash/hyphen discriminators and exclude candidate/reencounter spellings.
No production behavior or public registration changed.

The feature manifest remains unavailable; the test proves the advertised capability
is false and the composed route is absent. It does not inspect a nonexistent manifest
or certify broader UI/physical/runtime integration.

First focused run: 4 passed, 1 failed because typing.get_args returns an empty tuple
for Python3.12 TypeAliasType. A direct diagnostic confirmed TypeAdapter correctly
exposes the actual GuestConsentPurpose enum. Test changed to that generated schema;
no production patch. Subsequent focused run: 5 passed. These are characterization/
absence tests, not a claimed production RED-GREEN change.

A first adjacent command referenced the saved plan's obsolete
tests/contracts/test_action_contracts.py and exited4 before tests. Actual paths were
resolved with rg. Final command:

```text
.venv/bin/python -m pytest tests/security/test_identity_negative_reachability.py
  tests/unit/config/test_settings.py tests/unit/policy/test_risk_matrix.py
  tests/contract/test_owner_api_contract.py -q --tb=short
137 passed, 1 warning in 1.20s; exit0.
```

Ruff check: passed. Ruff format --check: one file already formatted.
Compileall: exit0. Whole tracked diff --check: exit0. Single pytest warning is the
existing LangChainPendingDeprecationWarning, also observed in the pre-task baseline;
it was not suppressed. No stage/commit/network/install/real-system actions.

Only production-test file changed: tests/security/test_identity_negative_reachability.py.
Supporting source investigation is recorded in active-face-handoff-source-map.md.

## Independent-review finding fixes

All three Important findings from `identity-absence-review-report-v1.md` were
addressed without production edits. The offline test now inspects
`offline.actions._REGISTERED_INTENTS` directly, proves a known member exists in each
of the four real partitions, proves each partition is included in that registry, and
checks `no_match` in the registry rather than adding it by hand. Generated guest
receipt controls require `challenge_id`, `presentation_receipt_id`, and `purpose`;
generated consent-draft controls require the exact `consent.grant` / `consent.revoke`
action-name enum and `purpose`.

Route spelling checks now normalize slash, dot, hyphen, and underscore separators on
both routes and forbidden names. They reject singular or plural candidate segments
at any route location and collapsed/separated reencounter spellings. A small pure
helper regression covers hyphen, underscore, singular, plural, and re-encounter
forms.

Baseline and behavior-preserving helper extraction:

```text
.venv/bin/python -m pytest tests/security/test_identity_negative_reachability.py -q --tb=short
5 passed, 1 warning in 0.49s; exit 0.

.venv/bin/python -m pytest tests/security/test_identity_negative_reachability.py -q --tb=short
5 passed, 1 warning in 0.44s; exit 0.
```

Route-helper TDD regression, before and after the normalization fix:

```text
.venv/bin/python -m pytest 'tests/security/test_identity_negative_reachability.py::test_route_absence_helper_rejects_separator_and_candidate_variants' -q --tb=short
7 failed, 1 passed, 1 warning in 0.31s; exit 1. The seven failures were the
expected DID NOT RAISE failures for spellings the old asymmetric check missed.

.venv/bin/python -m pytest 'tests/security/test_identity_negative_reachability.py::test_route_absence_helper_rejects_separator_and_candidate_variants' -q --tb=short
8 passed, 1 warning in 0.22s; exit 0.
```

The two characterization controls passed immediately against actual current source,
as permitted by the brief:

```text
.venv/bin/python -m pytest 'tests/security/test_identity_negative_reachability.py::test_runtime_action_and_offline_registries_exclude_passive_identity' -q --tb=short
1 passed, 1 warning in 0.32s; exit 0.

.venv/bin/python -m pytest 'tests/security/test_identity_negative_reachability.py::test_current_consent_contracts_exclude_discovery_and_candidates' -q --tb=short
1 passed, 1 warning in 0.23s; exit 0.
```

The first quality pass found only formatter output, which was applied:

```text
.venv/bin/ruff check tests/security/test_identity_negative_reachability.py
All checks passed!; exit 0.

.venv/bin/ruff format --check tests/security/test_identity_negative_reachability.py
unformatted: File would be reformatted; exit 1.

.venv/bin/python -m compileall -q tests/security/test_identity_negative_reachability.py
No output; exit 0.

.venv/bin/ruff format tests/security/test_identity_negative_reachability.py
1 file reformatted; exit 0.
```

Final focused and adjacent verification:

```text
.venv/bin/python -m pytest tests/security/test_identity_negative_reachability.py -q --tb=short
13 passed, 1 warning in 0.91s; exit 0.

.venv/bin/python -m pytest tests/security/test_identity_negative_reachability.py tests/unit/config/test_settings.py tests/unit/policy/test_risk_matrix.py tests/contract/test_owner_api_contract.py -q --tb=short
145 passed, 1 warning in 1.14s; exit 0.

.venv/bin/ruff check tests/security/test_identity_negative_reachability.py
All checks passed!; exit 0.

.venv/bin/ruff format --check tests/security/test_identity_negative_reachability.py
1 file already formatted; exit 0.

.venv/bin/python -m compileall -q tests/security/test_identity_negative_reachability.py
No output; exit 0.
```

The one pytest warning remains the pre-existing LangChain pending-deprecation
warning described above; it was not suppressed. No staging, commit, install,
network, real-data, Keychain, model, hardware, or service action was performed.
