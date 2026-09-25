# Owner offline readiness Task 4A report

Date: 2026-09-21. Status: DONE; implementation and tests are frozen for
independent review. No commits.

## Delivered scope

- Added exact frozen/redacted `OwnerOfflineReadSources` and the container's
  no-observation `owner_offline_read_sources(boundary)` factory.
- `ProductionContainer` owns exactly one lifecycle constructed from `core.clock`.
  It starts after all existing lifecycles, stops/drains before them, participates
  in start-failure cleanup, and remains outside mandatory readiness dependencies.
- Successful guest installation binds the exact selected recognizer synchronously
  after route/composition validation and immediately before installed-app
  publication. Failed composition and stopped binding publish neither app nor
  binding. Linear, LangGraph, pre-start and late-install identity are covered.
- Both owner builders require the offline source bundle. They reject non-exact
  bundles and split boundary/privacy identities before reader construction; the
  mutation builder rejects a split before auth/read composition. The production
  offline reader is installed in `OwnerReadPorts`; the six unrelated ports remain
  unavailable.
- Updated all eight pre-existing builder-caller fixture files with one matched
  Reachy/offline boundary/privacy pair.

## RED/GREEN evidence

Initial source RED:

```text
.venv/bin/pytest tests/unit/api/test_owner_offline_sources.py -q --tb=short
9 failed, 1 warning in 0.53s
```

Failures were the expected missing module and missing container lifecycle slot.
After source/container creation: `9 passed, 1 warning in 0.28s`.

Builder RED:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py -q --tb=short
13 failed, 3 passed, 1 warning in 0.76s
```

Failures were the expected missing `offline_read_sources` signatures/wiring.
After implementation, the final source/builder unit group passed
`25 passed, 1 warning in 0.32s`.

The first changed-suite run found one stale legacy expectation:
`test_owner_mutation_runtime_exposes_real_reads_and_http_routes` still counted
offline among unavailable readers. After updating the expected unrelated count
from seven to six, its focused run passed.

A named stop-order audit then identified a new first-failure precedence risk.
The deterministic regression
`test_container_stop_preserves_offline_cancellation_over_later_timer_failure`
failed because a later timer `RuntimeError` replaced the offline stop
`CancelledError`. Guarding the timer assignment with `if primary is None` made
the focused test pass while preserving drainage of later resources.

## Final verification

Before the final stop-precedence correction, the complete Task 4A suite passed:

```text
.venv/bin/pytest tests/unit/api/test_owner_offline_sources.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_provider_budget_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/api/test_guest_bootstrap.py tests/integration/identity/test_production_container_wiring.py -q --tb=short
205 passed, 1 warning in 96.33s
```

Fresh covering runs after that two-line correction:

```text
.venv/bin/pytest tests/integration/identity/test_production_container_wiring.py -q --tb=short
38 passed, 1 warning in 14.45s

.venv/bin/pytest tests/integration/api/test_guest_bootstrap.py -q --tb=short
54 passed, 1 warning in 0.92s

.venv/bin/ruff check <all 15 Task 4A source/test paths>
All checks passed!

.venv/bin/ruff format --check <all 15 Task 4A source/test paths>
15 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py
Success: no issues found in 4 source files
```

All final commands exited 0. Pytest's only warning is the inherited LangChain
pending deprecation. Mypy emitted the existing unused `LocalAuthentication`
configuration note.

## Frozen SHA-256

```text
93e89982d0f00b594c6ef9b5a152663ed08b5acce88729f3f8e1e50676453f43  apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
27429ab69ef39cbbce0eafeb5134b6993e7d68cb8ac5d7047392c0f7edce6723  apps/core/src/tuntun_core/bootstrap/container.py
6c71ad5284557ea63950d79bae8e7aad4873f8c10b576c5f93ba08977515e29e  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
bb4e3d85d3497ddeb68918a709afd561f87d8ae9020c4e24349dbc5e1e4ea5fe  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
00fdb32c5d96c5b0edfeeaa6ee4cc1ec921cceba8326dd6d2737751064543222  tests/unit/api/test_owner_offline_sources.py
d07f72d428b02036f9efb3750600c5da4c80ea1b6e70fcbd5decb2a2f50691e8  tests/unit/api/test_owner_read_composition.py
91923690e769b3add696d59e410eeba0805dce7e77c0c86d2c1afe5bae16e511  tests/unit/api/test_owner_profile_composition.py
83518827b71f00e4f749425c68440e4a5eac027878835c416a53169254d12586  tests/integration/api/test_guest_bootstrap.py
9e3c834b71a8c0be1aac69f8ee25077d882492bd97314b5c4de111b4c9967a76  tests/integration/identity/test_production_container_wiring.py
6035147e6214f64b8dd6433150f937cdcd40ffe5564c7920cca9bd18a87f8fc0  tests/integration/storage/test_owner_memory_mutations.py
c8e00b1f76d48464e0bb6177c4dece0ca8eaf78acc34884065f152aa3b7a3b62  tests/integration/storage/test_owner_profile_mutations.py
ec0afa76f99af053879a2423eb1143b43c4484252c36ebb5dbb0542d26389ef4  tests/integration/storage/test_owner_profile_results.py
cf03bc1c5e92f6fa16164534eeab992f0284abed5668d5ae4bd3710ff9b909b3  tests/integration/storage/test_owner_read_runtime.py
06e19b475a6dee04f90c3641b63fd8aee08b457a7295e5e3a08a7b3e304b663e  tests/integration/test_owner_provider_budget_http.py
ba81207f3d7cf31cfbd51bb37425e57090916328bfdbfb6b71c99f5bfc69406e  tests/integration/test_owner_reachy_access_http.py
```

No installs, dependency changes, network/listener/browser, native-model, audio,
installed database, Keychain, provider, robot or VPN operations were performed.
