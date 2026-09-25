# Task 3 Owner Privacy read composition and connected HTTP report

Root current status: Task3 accepted after v2 corrections and final475-test root
gate; see task-3-root-v2 and wholeincrement root-final-v2. The text below is the
original v1 author report retained for chronology.
Independent task-3-review-v1 found I1/I2/I3 connected-evidence gaps and M1 fixture
cleanup; its findings supersede the original no-concerns claim below. Corrections
are tracked in task-3-http-fix-v2-report and task-3-fixture-fix-v2-report.
Root472connected tests passed before those corrections; final475connected and
independent Task3v2/wholeincrement reviews now approve the corrected bytes.
Production remains frozen.

Date: 2026-09-21 (Asia/Singapore)

## Outcome

Task 3 installs the exact production-issued Owner Privacy read source and reader,
requires that source in both owner builders, and migrates every assigned fixture to
an honest matching enabled or disabled production graph. The connected HTTP proof
uses real passkey login, signed owner requests, private migrated SQLCipher storage,
the actual ProductionContainer, and deterministic production ACK adapters.

The installed application caller (`create_owner_app` assembly outside these
builders) remains root-owned integration work, exactly as stated in the governing
design. No public DTO, route, generation bound, client/schema, capability, or
mutation-authority semantic was changed.

## Behavioral RED

Before production wiring, the new real connected test ran successfully through
production construction, passkey login, DPoP proof verification and the
authenticated Privacy route, then observed the current unavailable reader:

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q

FAILED tests/integration/test_owner_privacy_http.py::test_authenticated_initial_closed_privacy_uses_installed_production_source
AssertionError: {"detail":{"code":"owner_read_unavailable"}}
assert 503 == 200
1 failed, 1 warning in 1.17s
```

This was the required behavioral HTTP RED, not an import, collection, fixture, or
construction error.

## Implementation and behavioral coverage

- `ProductionContainer.owner_privacy_read_sources(boundary)` issues only the sealed
  `OwnerPrivacyReadSources.from_production` binding.
- Both builders require the exact privacy source; the read builder validates the
  exact auth factory, Core factory/clock, shared boundary and shared privacy
  authority before constructing `OwnerPrivacyReader` and installing `.privacy`.
- The mutation builder forwards the identical source object without changing any
  write authority.
- `tests/owner_privacy_read_support.py` supplies one reusable, honest disabled
  structural Core/Production graph for wiring-only fixtures. Its companion
  offline/Reachy authorities are explicitly `None`; sealed issuance and binding
  guards remain active.
- Authority-dependent offline and Reachy tests now use real enabled
  ProductionContainer authority while preserving lifecycle/session/disconnect,
  reopen, native-word and epoch cases.
- Route fixtures use `OwnerPrivacyReadResult` with an async revalidator and sync
  finalizer; direct DTO/wrong-result fail-closed coverage remains intact.
- Connected HTTP covers initial CLOSED incomplete evidence with producer time,
  startup recovery with all nine ACKs while retaining `initial_closed`,
  actor-neutral `edge_keyword` activation origin, one-ACK partial projection and
  canonical missing list, verified reopen with an empty registry, disabled source,
  enabled observation failure, revoke before ordinary auth, revoke between read
  authorization stages, native-version/process-epoch drift, a second eligible
  owner committed after ordinary auth, and final cleanup/finalize/contender order.
- The final ordering witness records cleanup completion, asserts no active factory
  owner in synchronous finalize, then permits the queued same-factory contender to
  resume; observed order is cleanup -> finalize -> contender.
- The connected fixture owns cleanup from the first factory creation. It tracks a
  possibly absent production container, releases the exact process lease, closes
  the exact factory, preserves the primary exception, and attaches all cleanup
  failures rather than leaking or masking them.

## GREEN and verification evidence

Initial production wiring GREEN:

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q
1 passed, 1 warning in 1.73s
```

Builder composition:

```text
.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py -q
17 passed, 1 warning in 0.42s
```

Route envelope migration:

```text
.venv/bin/pytest tests/integration/api/test_owner_app_composition.py -q
143 passed, 1 warning in 4.57s
```

Authority-dependent fixture checks:

```text
.venv/bin/pytest tests/integration/test_owner_offline_http.py -q
11 passed, 1 warning in 12.68s

.venv/bin/pytest tests/integration/test_owner_reachy_access_http.py -q
1 passed, 1 warning in 2.33s

.venv/bin/pytest tests/integration/test_owner_provider_budget_http.py -q
1 passed, 1 warning in 2.31s
```

Required all-Task3 covering command (session 27512, terminal chunk a3c235):

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/privacy/test_runtime_observation_composition.py -q

274 passed, 3 warnings in 181.84s (0:03:01)
```

Warnings were the existing LangGraph `allowed_objects` pending deprecation and two
pytest assertion-rewrite notices for already-imported provider fixture plugins.

After adding the two explicit final checklist witnesses and widening fixture
cleanup, root directed a focused rerun rather than repeating the whole covering
command:

```text
.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q
13 passed, 1 warning in 11.59s
```

Final exact 15-file Ruff and format checks:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/owner_privacy_read_support.py tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py
All checks passed!

.venv/bin/ruff format --check <the same 15 paths>
15 files already formatted
```

The root separately reported the 10-source strict mypy gate terminal/pass with
only the existing unused `LocalAuthentication` note.

### Storage partition evidence

The root-authorized four-file partition is recorded in
`.superpowers/sdd/owner-privacy-read-task-3-storage-report.md`. Its initial broad
run was `86 passed, 1 failed` in 143.79s; the sole failure was the old inventory
treating Privacy as a generic unavailable stub. The correction preserves disabled
Privacy unavailability while asserting that the installed real reader reaches the
sealed disabled graph. The affected module then passed 7/7, and all four partition
files passed Ruff/format. The later 274-test Task3 command covered all four final
partition files together.

## Hashes

Root-captured before hashes (the two new test/support files were absent):

```text
29bd56f188e7e757ba52509c7af780c0e26c61d99bf6fbed279dc990bde6fc56  apps/core/src/tuntun_core/bootstrap/container.py
6c71ad5284557ea63950d79bae8e7aad4873f8c10b576c5f93ba08977515e29e  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
bb4e3d85d3497ddeb68918a709afd561f87d8ae9020c4e24349dbc5e1e4ea5fe  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
d07f72d428b02036f9efb3750600c5da4c80ea1b6e70fcbd5decb2a2f50691e8  tests/unit/api/test_owner_read_composition.py
91923690e769b3add696d59e410eeba0805dce7e77c0c86d2c1afe5bae16e511  tests/unit/api/test_owner_profile_composition.py
db2193681063694e529741b4cd347cd9c9e266e5a5aa6d50aadf2380eb9e66c0  tests/integration/api/test_owner_app_composition.py
7a06a8631b3c48a1fb6fc41abafd9116fc5498df5d10c5e09fea1e63d1778daf  tests/integration/test_owner_offline_http.py
ba81207f3d7cf31cfbd51bb37425e57090916328bfdbfb6b71c99f5bfc69406e  tests/integration/test_owner_reachy_access_http.py
06e19b475a6dee04f90c3641b63fd8aee08b457a7295e5e3a08a7b3e304b663e  tests/integration/test_owner_provider_budget_http.py
ec0afa76f99af053879a2423eb1143b43c4484252c36ebb5dbb0542d26389ef4  tests/integration/storage/test_owner_profile_results.py
6035147e6214f64b8dd6433150f937cdcd40ffe5564c7920cca9bd18a87f8fc0  tests/integration/storage/test_owner_memory_mutations.py
cf03bc1c5e92f6fa16164534eeab992f0284abed5668d5ae4bd3710ff9b909b3  tests/integration/storage/test_owner_read_runtime.py
c8e00b1f76d48464e0bb6177c4dece0ca8eaf78acc34884065f152aa3b7a3b62  tests/integration/storage/test_owner_profile_mutations.py
```

Final hashes:

```text
3f53a8b4112d592ea972b02a7485fa1df843985c077e900a2c74390e5321b0c2  apps/core/src/tuntun_core/bootstrap/container.py
16fff600668aaf6994745ef715e325076bfa5a1d05a9209740cf3765ade81366  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
a4ac2b8c2ae8f3334993bf2a0cf42b06673d51dd51e15d47618fd9f98b4a2ca8  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
bcd1f50bf3a76ab1779401019e14291a40dab27ea2f47f9ce2647d4e917a30d1  tests/owner_privacy_read_support.py
663c0bef5b31f83b2fa0b01a9ff6974b31f29d0f9516d30bbcae87eff75576f9  tests/integration/test_owner_privacy_http.py
87bcfa91f04d10e3ae261eec7c0194a3a7dbad2760fd8c0108cc4a6f4b673d01  tests/unit/api/test_owner_read_composition.py
bd7e041187e5509973085c70ee5f25a5ce7650dcc01acf69db4a6f5c2aeea05b  tests/unit/api/test_owner_profile_composition.py
b72f507840c5e064680081990f83a0de0ee1b3fa86569620fe1339ea3d64a50b  tests/integration/api/test_owner_app_composition.py
f45983252e2cb7aafabd0dd1c29a51fc73bf2dff5a70c53084b9e8f78fb156f7  tests/integration/test_owner_offline_http.py
62736a61c6fadf88e389682ae6b1e54c3b465ba400fadd2816cf06ec75644aa4  tests/integration/test_owner_reachy_access_http.py
46c96168d2377a1328f857fbc53013b00598dfe88ed953255d54a4c83540031a  tests/integration/test_owner_provider_budget_http.py
6fbd2f3173b60909a6646dff13c0404e6c18fda00b655fbd0ba07f5b6fc061a1  tests/integration/storage/test_owner_profile_results.py
9cb52aa185fede9f9ea991e70817e0672054df77b07c439fda75e00751b112cb  tests/integration/storage/test_owner_memory_mutations.py
3d58dbd5d9d038df1745aa8886028740998840f19e6dfc416d9ccb2007bbab03  tests/integration/storage/test_owner_read_runtime.py
0afd77ba8e3d15446c859a19be75f64a817ea5d3f25fb4d328507e8ebd7d01c9  tests/integration/storage/test_owner_profile_mutations.py
```

## Changed files, cleanup and concerns

Owned changes are exactly the 15 paths listed in the final hash block plus this
report. No dependency, generated client, listener, browser, service, live database,
network, Keychain, hardware, provider, Git index, worktree, or commit operation was
created. Private pytest directories were fixture-owned and closed normally.

All command handles are terminal. The only long-lived test handle was session
27512 for the 274-test covering run; it exited 0. No owned process remains.

Concern/outstanding integration: the installed top-level `create_owner_app` caller
assembly is intentionally not part of Task 3 and remains root-owned. Within the
assigned Task 3 scope there is no unresolved implementation or verification
concern.
