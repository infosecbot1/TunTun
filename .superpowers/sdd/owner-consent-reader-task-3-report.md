# Task 3 owner consent reader/runtime — test preparation

Root owns Task3 files; no dependent production edits yet. Task1 now independently
Approved; Task2 contract/client is still in progress. All previous accepted work
is preserved by the owner-consent-reader290 baseline.

## Genuine runtime/route RED

Root command:
`.venv/bin/pytest tests/integration/storage/test_owner_read_runtime.py::test_owner_mutation_runtime_exposes_real_reads_and_http_routes tests/integration/api/test_owner_app_composition.py::test_owner_consent_read_rejects_malformed_nested_projection -q --tb=short`

Exec13972 TERMINAL exit1: eight failures/three warnings,9.93s. The actual installed
runtime/real P256/ASGI authenticated owner consent GET returned503 instead of200.
Seven malformed route-reader results (nested dict/subclass, list instead of tuple,
missing timestamp, unknown state, duplicate purpose, broken equality metadata)
returned200 instead of the required503. These are actual missing integration/guard
failures, not fixture setup failures. Two warnings came from invalid values reaching
Pydantic serialization; inherited LangGraph warning is separately retained.

## Private SQL fixture preparation

New test_owner_consent_views.py reuses existing private metadata-runtime fixture,
real canonical runtime/signer and SQL receipt rows. Initial command selecting
fixture proof plus missing-purpose matrix, exec21644 TERMINAL exit1,5fail/1warning:
four explicit absent-reader assertions were intended; fixture proof failed because
the test constructed the identity container while already holding its UoW. Its
schema probe tried a second SQL connection and hit database-is-locked. Source and
trace identify a test setup ordering error, not a production deadlock. Root moved
service composition before UoW entry, matching the actual runtime. Rerun pending.

Corrected rerun exec37402 TERMINAL exit1: one real signed-receipt fixture proof
passed, four missing-reader assertions failed as intended, one inherited warning,
2.01s. The first proof confirms the real canonical service authenticates the seeded
receipt despite empty current pointers. No production source change was needed.
The additional states/authority/corruption/time-transition SQL matrix is prepared
but not yet exercised; root Ruff check on all three owned test files passes after
formatting. Existing runtime test still includes the old unavailable-consent tuple;
remove only that entry/count when wiring the actual reader and retain its corrupt
legacy enrollment receipt as an explicit HTTP503 regression.

The rest of the new SQL matrix is prepared, not yet exercised. No tests/source
marked green or accepted before execution. No real system operation or Git write.

## Production implementation and final freeze

Status: `IMPLEMENTED_GREEN_AWAITING_INDEPENDENT_REVIEW`

Task2 received independent Spec-compliant / Quality-Approved review and root gave
explicit production GO before any Task3 production edit. The implementation binds
the exact canonical `ConsentService` already stored at
`action_memory.child_memory_consents`; no signer, service, runtime or fallback was
created.

### Delivered behavior

- `SqlOwnerConsentReader` validates exact context/UUID/epochs and the configured
  household before source access. It uses the canonical scoped profile repository,
  rejects inactive/revoked/cross-household/missing targets and never decrypts the
  profile label.
- One real async SQL UoW contains initial current-owner authorization, scoped target
  load, all seven/eight canonical latest-decision assessments at one fixed UTC
  `observed_at`, exact projection, terminal current-owner authorization and explicit
  rollback. Every purpose receives the same UoW object and observation time.
- The projection includes all six closed states, nullable never-recorded time,
  exact grant/expiry/latest-decision semantics and the specified static bounded
  English purpose/state copy. It exposes no receipt, guardian, actor, key, signature,
  policy/disclosure, label, biometric, memory or template data.
- The earliest `next_change_at` controls publication. A root source inspection found
  that the first implementation sampled terminal time before awaiting terminal
  authority; a grant/session boundary could cross during that await. The final code
  samples a fresh `publication_time` after the await, rechecks the owner session
  window, rejects backward time across both terminal intervals, and compares the
  earliest consent boundary against that post-await instant. Focused tests cover
  both consent expiry and owner-session expiry during the awaited authority call.
- Composition adds one required exact `ConsentService` dependency and binds only
  `consent_list_reader`. Owner mutation composition passes the identical canonical
  instance. All other unavailable ports and mutation/authority semantics remain.
- The consent route has a dedicated guarded boundary: exact outer/profile binding,
  exact tuple/items/field sets, strict reconstruction, equality and duplicate/date/
  state validation all happen before final owner revalidation. Malformed trusted
  results uniformly become no-store `503 owner_read_unavailable`, with no sentinel
  leakage or serialization warning.

### Fixture preparation and meaningful RED

The expanded real SQL fixture proof initially repeated the already-known mistake of
constructing the identity container while its UoW was active. Exec26079 TERMINAL
reported seven `database is locked` setup failures. Moving `_service(rt)` before UoW
entry corrected only the test harness:

```text
.venv/bin/pytest tests/integration/storage/test_owner_consent_views.py::test_real_consent_fixture_authenticates_without_current_pointer tests/integration/storage/test_owner_consent_views.py::test_real_sql_fixture_produces_each_authenticated_latest_state tests/integration/storage/test_owner_consent_views.py::test_real_sql_fixture_rejects_corrupt_latest_without_older_fallback -q --tb=short
9 passed, 1 warning in 4.61s
```

This proves genuine SQL-backed HMAC authentication for missing, granted, unbounded,
revoked, expired, future and changed-guardian states, plus corrupt-latest rejection
without older-grant fallback. A second fixture-only correction updated the
cross-household seed for current required household columns and the fixed
`Asia/Singapore` timezone constraint.

Before the reader existed, the complete SQL file produced the intended module RED:

```text
.venv/bin/pytest tests/integration/storage/test_owner_consent_views.py -q --tb=short
30 failed, 9 passed, 1 warning in 12.49s
```

Twenty-nine failures were the exact
`real owner consent reader is required` assertion. The remaining failure was the
obsolete cross-household fixture just described, corrected before production work.
The earlier real P256/ASGI and malformed-route RED remains recorded above in
exec13972; no source stub substitution was used.

### Focused GREEN evidence

```text
.venv/bin/pytest tests/integration/storage/test_owner_consent_views.py -q --tb=short
42 passed, 1 warning in 19.48s

.venv/bin/pytest tests/unit/api/test_owner_read_composition.py -q --tb=short
7 passed, 1 warning in 0.38s

.venv/bin/pytest tests/integration/api/test_owner_app_composition.py::test_owner_consent_read_rejects_malformed_nested_projection tests/integration/api/test_owner_app_composition.py::test_owner_consent_read_revalidates_session_after_nested_validation tests/integration/api/test_owner_app_composition.py::test_owner_entity_reads_reject_cross_resource_result_substitution -q --tb=short
10 passed, 1 warning in 0.82s

.venv/bin/pytest tests/integration/storage/test_owner_read_runtime.py::test_owner_mutation_runtime_exposes_real_reads_and_http_routes -q --tb=short
1 passed, 1 warning in 15.01s
```

The runtime test uses actual synthetic P256 passkey login and nonce-bound DPoP over
ASGI. It now returns exact seven-row owner and eight-row child missing projections,
proves direct/HTTP rollback events, and verifies the reader holds the same
`actions.child_memory_consents` object. The deliberately invalid legacy enrollment
receipt still returns the closed no-store 503 response.

### Final covering and static verification

Final source-frozen covering command, exec82792 TERMINAL:

```text
.venv/bin/pytest tests/integration/storage/test_owner_consent_views.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/storage/test_child_trial_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/identity/test_consent_latest_assessment.py -q --tb=short
317 passed, 1 warning in 51.80s
```

The one warning is the inherited LangGraph pending-deprecation warning. It was not
suppressed or altered.

```text
.venv/bin/ruff check <the nine owned source/test paths>
All checks passed!

.venv/bin/ruff format --check <the nine owned source/test paths>
9 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Success: no issues found in 5 source files

git diff --check -- <the nine owned source/test paths>
<no output; exit 0>
```

### Frozen nine-path hashes

```text
9e763281457f02e9850bbf17c9ee8014d1ee0bd78dfec6ed7b5e257e68cac97d  apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
1410092d74b5f4f2b88ab351830966a67b5a56bc1d33652596efffdf17901441  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
ae55851d18d244da4148b5ede1319d43cff2a70996113e607f3bcf9c49f24434  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
7c099d286285fdca3748b715518124e1f3a6cc48960a7805da1121f172ecb168  apps/core/src/tuntun_core/api/owner_reads.py
fd4540d2e65a7c1bbe0c54d6081596f40bc2d20f3d513d8f86f87e26099ecefc  apps/core/src/tuntun_core/api/routes/owner_reads.py
f8fded859033af0c7d3c0afedda6aa85a71ffbe63aa71ad61a0b258d495a3b17  tests/integration/storage/test_owner_consent_views.py
06f49867fe5749a3233a86eb74670c6666b85f32c725432ea40c8437ee77d156  tests/unit/api/test_owner_read_composition.py
ce815fb05017b67036cceac5fb3e5b16ffe28668a09467cd3666ca452f1ad2fc  tests/integration/storage/test_owner_read_runtime.py
2c083635bd0cb9af4d6965420c7d2007d4ffe80bf5336abf3d8eb01842e64a70  tests/integration/api/test_owner_app_composition.py
```

These nine paths are frozen for independent Task3 review. The report itself is not
part of the source freeze hash set.

### Sessions, constraints and limitations

Root-owned exec13972/21644/37402 and Task3 exec26079/70157/62546/43891/64775/82792
are all TERMINAL. There are no live Task3 command handles. No Git write, install,
network call, listener, browser, real/home database, Keychain, provider, robot, VPN,
SSH or recording operation occurred.

Evidence is offline private synthetic SQLCipher/P256/ASGI only. It does not claim
installed transport, browser visual/VoiceOver, physical device or full Phase1
acceptance. No Task1/Task2/frontend source was edited by Task3.
