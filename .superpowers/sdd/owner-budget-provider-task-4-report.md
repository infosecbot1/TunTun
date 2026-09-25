# Owner budget/provider Task 4 bounded stage report

## Status

Task 4 implementation and its covering verification are complete and frozen for
root combined verification and independent review. The early partial-stage
sections below are retained as chronological TDD evidence; the final full-wiring
record is appended at the end of this report.

## Implemented in this stage

- Added `apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py`.
- Added `tests/unit/api/test_owner_provider_budget_sources.py`.
- Defined the approved exact four-field source bundle as a frozen,
  repr-redacted, slotted dataclass.
- Required exact `ProviderDefaultsDocumentV1`, `PriceCatalog`, and
  `SqlCloudActivationEvidenceStore` instances.
- Required a structurally callable `require_current` identity reader, while
  permitting the synthetic reader needed by offline composition tests.
- Rejected a reader class (an unbound method is not a usable reader instance).
- Kept the exact fixed-path production identity requirement out of the bundle;
  it remains a future `ProductionContainer.build` construction-site check.
- Proved bundle construction preserves object identity and does not call the
  runtime identity reader. The test uses an uninitialized exact SQL-store token,
  so constructing the bundle cannot open storage.
- Proved exact-type rejection (including subclasses), frozen/slots behavior and
  redacted representation.

## TDD evidence

RED command:

```text
.venv/bin/pytest tests/unit/api/test_owner_provider_budget_sources.py -q --tb=short
```

Observed collection failure:

```text
ModuleNotFoundError: No module named 'tuntun_core.bootstrap.owner_provider_budget_sources'
```

This was the expected missing-interface RED. After the minimal module was added,
the focused suite passed. Exact-subclass assertions were then added to strengthen
the already-implemented exact-type boundary; they required no production change.
A second focused RED passed the reader class itself and observed `DID NOT RAISE`;
the minimal follow-up rejected type objects while retaining synthetic instances.

Fresh GREEN/static command:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py tests/unit/api/test_owner_provider_budget_sources.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py tests/unit/api/test_owner_provider_budget_sources.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py tests/unit/api/test_owner_provider_budget_sources.py
.venv/bin/pytest tests/unit/api/test_owner_provider_budget_sources.py -q --tb=short
```

Observed:

```text
All checks passed!
2 files already formatted
Success: no issues found in 2 source files
10 passed, 1 warning in 0.20s
```

The warning is the pre-existing LangGraph pending-deprecation warning from the
environment.

## Prepared follow-on test harness scope (deferred)

When root gives GO and Task 3 is accepted, continue RED-first with these exact
assertion groups:

1. `tests/unit/api/test_owner_provider_budget_sources.py` / container composition:
   fail-closed accessor before real build; no constructor/builder injection
   parameter; build exposes the same effective defaults, catalog and runtime
   identity objects used by existing production composition; activation store
   uses the production receipt-derived STT/TTS verifiers; no constructor I/O.
2. `tests/unit/api/test_owner_read_composition.py` and
   `test_owner_profile_composition.py`: both builders require the source bundle
   keyword and replace exactly provider/budget unavailable ports, leaving the
   other nine unavailable sources unchanged.
3. Existing storage fixtures: pass explicit synthetic source bundles without
   weakening earlier profile, memory and consent assertions.
4. `tests/integration/providers/test_gateway_runtime_wiring.py`: preserve the
   existing exact `_FixedPathKeychainRuntimeProviderIdentityReader` production
   ownership invariant at the build site.
5. New authenticated HTTP test: real P256/WebAuthn session plus seeded owner
   provider/budget GET success; revocation denial; malformed source represented
   as explicit unavailable; mutation schemas/results unchanged.

## Intentionally untouched

- `apps/core/src/tuntun_core/bootstrap/container.py`
- `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`
- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- All existing unit/integration composition fixtures
- Any Task 3 reader code

No Git writes, dependency changes, network/listener/browser activity, real
database/Keychain/provider access, or other prohibited operation was performed.

## Container source-composition stage (2026-09-21)

This remains a partial Task 4 report. Owner-builder propagation, fixture updates,
the authenticated ASGI proof, and Task 3 reader wiring remain deferred pending
the reader interface and explicit root full-wiring GO.

### Implemented

- Added a private, non-injectable `_owner_provider_budget_read_sources` slot to
  `ProductionContainer`; normal construction initializes it to `None`.
- Added `require_owner_provider_budget_read_sources()`, which fails closed unless
  a real exact `OwnerProviderBudgetReadSources` is present.
- `ProductionContainer.build` now constructs the bundle internally from the same
  already-loaded `ProviderDefaultsDocumentV1`, caller `PriceCatalog`, and exact
  fixed-path runtime identity reader already used by production composition.
- The activation source is an actual `SqlCloudActivationEvidenceStore` over the
  existing SQL UoW and clock. Its production STT and TTS verifiers are constructed
  from the Task 1 receipt root and key ID. These constructors perform no SQL,
  Keychain, provider, or listener I/O.
- No container initializer/build injection parameter was added, and no private
  `BudgetGuard` attribute is used by the new proof.

### TDD evidence

RED command:

```text
.venv/bin/pytest tests/integration/providers/test_gateway_runtime_wiring.py::test_production_composition_requires_explicit_provider_defaults_contract tests/integration/providers/test_gateway_runtime_wiring.py::test_owner_provider_budget_read_sources_are_unavailable_before_real_build tests/integration/providers/test_gateway_runtime_wiring.py::test_production_container_owns_exact_provider_budget_read_sources -q --tb=short
```

Observed before production changes:

```text
.FF
AttributeError: 'ProductionContainer' object has no attribute '_owner_provider_budget_read_sources'
AttributeError: 'ProductionContainer' object has no attribute 'require_owner_provider_budget_read_sources'
2 failed, 1 passed, 2 warnings in 3.60s
```

Fresh focused GREEN/static command after the minimal implementation and import
ordering correction:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py tests/unit/api/test_owner_provider_budget_sources.py tests/integration/providers/test_gateway_runtime_wiring.py && .venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py tests/unit/api/test_owner_provider_budget_sources.py tests/integration/providers/test_gateway_runtime_wiring.py && .venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py tests/unit/api/test_owner_provider_budget_sources.py && .venv/bin/pytest tests/unit/api/test_owner_provider_budget_sources.py tests/integration/providers/test_gateway_runtime_wiring.py::test_production_composition_requires_explicit_provider_defaults_contract tests/integration/providers/test_gateway_runtime_wiring.py::test_owner_provider_budget_read_sources_are_unavailable_before_real_build tests/integration/providers/test_gateway_runtime_wiring.py::test_production_container_owns_exact_provider_budget_read_sources -q --tb=short
```

Observed:

```text
All checks passed!
4 files already formatted
Success: no issues found in 3 source files
13 passed, 2 warnings in 0.95s
```

The warnings are the environment's existing LangGraph pending-deprecation and
pytest already-imported plugin warnings.

### Gateway regression diagnosis

The broader two-file run initially reported `33 passed, 4 failed`; all four
parameter cases stopped before their original privacy-receipt assertions with
`guest_disclosure_presentation_mismatch`. Investigation showed the fixture's
`c11-route-disclosure-v1` value was stale: SQL verification computes the local
event type as well as the remote event type, and the canonical local helper only
accepts `phase1-disclosure-v1`. The preserved before-baseline repository has the
same verifier behavior and the tracked test helper retained the stale value.

The Task 4-owned fixture constant was narrowly corrected to
`phase1-disclosure-v1`; the remote Reachy device/session receipt path and all
original assertions remain unchanged. Per root direction, only one representative
case was rerun rather than restarting the full suite:

```text
.venv/bin/pytest 'tests/integration/providers/test_gateway_runtime_wiring.py::test_production_provider_gateway_rejects_invalid_privacy_route_receipts_before_network[missing]' -q --tb=short
```

Observed:

```text
1 passed, 2 warnings in 5.26s
```

No Task 3 reader code, owner builder, existing owner storage fixture, authenticated
HTTP route, or installed/live-cloud production file was changed in this stage.

## Full owner-reader wiring stage (2026-09-21)

Root gave explicit full-wiring GO after the Task 3 reader constructor was frozen.
No Task 3 implementation file was edited here.

### Implemented

- `build_owner_read_ports` now requires the exact
  `provider_budget_read_sources` keyword with no default, constructs one
  `SqlOwnerProviderBudgetReader` with the existing household, SQL factory, clock
  and exact production owner authority, and wires only `.providers` and `.budget`.
- The other nine unavailable owner sources remain the same fail-closed callable.
- `build_owner_profile_mutation_runtime` requires and validates the same exact
  bundle and forwards it once to the owner-read builder. No household,
  authentication or relying-party authority is guessed.
- Updated only the four listed existing integration fixtures to supply explicit
  synthetic bundles. Their profile, memory, consent, backup, download and
  lifecycle assertions remain intact.
- Added `tests/integration/test_owner_provider_budget_http.py`. It performs a
  real synthetic P256/WebAuthn login and DPoP-authenticated ASGI GETs, using a
  real SQLCipher reader, canonical signed OpenAI review, current route catalog,
  verified STT/TTS activation pair, one settled reservation and one outstanding
  reservation with canonical bindings. It proves exact `25,000,000` spent,
  `50,000,000` reserved and `75,000,000` projected totals, truthful unavailable
  activation after malformed stored evidence, and HTTP 401 after owner authority
  revocation.
- Existing provider/budget mutation contracts and profile mutation results were
  not changed. Their contract and integration suites are included below.

### Builder TDD evidence

RED command:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py -q --tb=short
```

Observed before production builder changes:

```text
11 failed, 1 passed, 1 warning in 0.58s
```

Every failure was the expected missing required keyword/reader wiring boundary,
including `unexpected keyword argument 'provider_budget_read_sources'` and the
absent signature parameter.

GREEN command:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py -q --tb=short
```

Observed:

```text
12 passed, 1 warning in 0.41s
```

### Full affected fixture covering selection

Command:

```text
.venv/bin/pytest tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_read_runtime.py -q --tb=short
```

Observed:

```text
87 passed, 1 warning in 228.45s (0:03:48)
```

This is the complete set of existing fixture files named in the Task 4 brief.

### Authenticated route and compatibility covering selection

Command:

```text
.venv/bin/pytest tests/unit/api/test_owner_provider_budget_sources.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/test_owner_provider_budget_http.py tests/contract/test_owner_provider_budget_read_dtos.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_contract.py -q --tb=short
```

Observed:

```text
68 passed, 1 warning in 2.11s
```

The ASGI test was rerun after adding the nonzero settled/outstanding budget
records and passed independently:

```text
.venv/bin/pytest tests/integration/test_owner_provider_budget_http.py -q --tb=short
1 passed, 1 warning in 3.16s
```

### Production gateway/identity covering selection

The complete gateway file was rerun after the stale disclosure fixture was
corrected, so all four formerly failing parameter variants are included:

```text
.venv/bin/pytest tests/integration/providers/test_gateway_runtime_wiring.py -q --tb=short
```

Observed:

```text
27 passed, 2 warnings in 10.77s
```

This includes the no-injection production signatures, fail-closed pre-build
accessor, exact source identity, fixed-path runtime identity type, and receipt-key
STT/TTS verifier construction.

### Offline guest PTT regression

Command:

```text
.venv/bin/pytest tests/integration/test_offline_reachy_ptt_boundary.py tests/integration/test_installed_guest_ptt_offline.py -q --tb=short
```

Observed:

```text
3 passed, 1 warning in 7.85s
```

### Final scoped statics

Command:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_provider_budget_sources.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_provider_budget_http.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_provider_budget_sources.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_provider_budget_http.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py
```

Observed:

```text
All checks passed!
13 files already formatted
Success: no issues found in 4 source files
```

Mypy also reported the existing informational unused-module-section note for
`LocalAuthentication`. Pytest warnings in the covering commands are the existing
LangGraph pending-deprecation warning and, in the gateway file, the existing
already-imported plugin warning.

### Freeze and boundaries

Task 4 production, fixture and test edits are frozen at this point. No Git write,
dependency/install, network, browser, listener, installed database/Keychain,
provider, robot/VPN, capture or credential operation was performed. No
`installed_live_cloud_production.py`, activation service/store, Task 1/2/3,
frontend, or accounting implementation file was edited.
