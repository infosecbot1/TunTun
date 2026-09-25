# Task 2 — owner Reachy/access runtime

Status: implemented and frozen for independent Task 2 review. Root granted production GO after independent Task 1 review. No live test handles remain.

## Evidence so far

- Read the binding spec, plan Global Constraints and source/race investigation.
- Applied test-driven-development skill and its testing anti-pattern reference.
- Initial source RED: `.venv/bin/pytest tests/unit/api/test_owner_reachy_access_sources.py tests/integration/storage/test_owner_reachy_access_views.py -q --tb=short` produced 10 failed source-presence assertions, plus 19 fixture errors because the synthetic clock lacked `monotonic`. Corrected that fixture before relying on reader RED.
- After source implementation and fixture correction, same command: **10 passed, 19 failed**; every reader failure was the intended `authenticated owner Reachy/access reader required` assertion. Existing LangChain pending-deprecation warning only.
- Source class preserves exact boundary/supervisor/channel/privacy references; strict types, paired transport, loopback boundary, frozen slots and redacted repr.
- Reader tests extended for real SQL owner denial, real publication/drain/replacement, native privacy reopen/raw-word and repeated-cycle races, unknown source errors, malformed observations, cancellation, backward/non-UTC time, expiry during rollback, no decryption/no DML/rollback and no channel await inside SQL transaction.
- Prepared real synthetic WebAuthn P256/DPoP ASGI test and required source-argument fixture migrations, exact app-boundary identity and seven unavailable port expectations.
- Builder/HTTP RED: `.venv/bin/pytest tests/unit/api/test_owner_profile_composition.py tests/integration/test_owner_reachy_access_http.py -q --tb=short` → **6 failed, 1 passed**, missing required Reachy/access keyword; no fixture setup failures.
- Scoped Ruff check across the 12 staged source/test files: passed after removal of two obsolete boundary imports. Scoped Ruff format: **12 already formatted**.
- `.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py` → **Success: no issues found in 1 source file** (existing unused Darwin module-section note).

## Scope

Owned production files: source bundle, authenticated SQL reader, container source method, owner read builder and owner mutation-runtime builder. New tests and the named fixture migrations are listed in the frozen hashes below. No Task 1 or Task 3 file was edited.

No Git writes, dependencies, network, listener, installed DB, Keychain, provider/robot/VPN/audio activity. Synthetic SQLCipher fixtures, ephemeral synthetic auth cryptography and process-local native privacy words only. Independent component review and root combined gate remain pending.

## Implementation

- `OwnerReachyAccessReader` uses exact owner context/principal and concrete factory/source validation, persisted passkey authority before and after source observation, and rollback-only UoWs. SQL transactions end before all channel reads.
- Two attempts maximum. Each attempt brackets a real channel snapshot and terminal owner authorization/revalidation with supervisor readiness and native privacy epoch/raw-word observations. Positive-token invalidation triggers a complete retry; initial absence is re-sampled after authorization. Ordinary source errors are unknown, never proof of absence or readiness. Malformed values fail the read. Cancellation propagates because only `Exception` is handled for source observations.
- UTC, non-backward time and principal expiry are checked after rollback and final session awaits. `observed_at` records stable observation completion. The existing route revalidates the owner again; no future transport/HTTP lease is claimed.
- Container factory reads only its own supervisor/channel/privacy references, performs no observation or I/O, accepts the exact app boundary and no replacement source set. Both builders require the bundle and share the existing passkey service; production ports bind its boundary. Exactly two unavailable ports replaced; seven remain unavailable.
- ASGI test uses actual synthetic P256 WebAuthn login, real DPoP request proofs and real SQL authority. It returns degraded+privacy-closed with a present authenticated session, reports loopback configuration, rejects equal-but-distinct app provenance, and returns401 after persisted owner-generation revocation.

## GREEN, diagnosis and commands

1. Initial implementation run, handle89514 TERMINAL exit1: **49passed,7failed**. Five failures were a test-fixture assumption that a new native privacy word starts open; it correctly starts closed. Corrected the fixture using the real `observe_closed_for_verified_owner`/`reopen_after_verified_owner` APIs. Two failures were invalid synthetic revoked_at formatting; corrected canonical UTC text. No production behavior was weakened.
2. Handle73788 TERMINAL exit0, **56passed,1warning in8.11s**:

   `.venv/bin/pytest tests/unit/api/test_owner_reachy_access_sources.py tests/integration/storage/test_owner_reachy_access_views.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/test_owner_reachy_access_http.py -q --tb=short`

3. Additional bounded edge coverage addressed final-session-await expiry/backwards/non-UTC time, same-object withdrawal/republish, ordinary revalidate failure, malformed context, persisted revocation after snapshot, and no-I/O owned privacy composition. Handle69178 TERMINAL: **50passed,1failed**; the new owned-privacy seam exposed a missing module-scope `PrivacyAuthorityStore` import (the old import was local to another method). Added the module import. The forty reader tests passed; the one failing source seam was rechecked below.
4. Handle46403 TERMINAL exit0, **36passed,1warning in0.22s**:

   `.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py tests/unit/api/test_owner_reachy_access_sources.py::test_container_source_factory_preserves_owned_privacy_without_observation -q --tb=short`

   This covers new GET state/strictness contracts, legacy mutation schema-hash compatibility, and the corrected exact owned-privacy source seam.
5. Covering fixture/regression handle82910 TERMINAL exit0, **90passed,2warnings in117.07s**:

   `.venv/bin/pytest tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_provider_budget_http.py tests/integration/reachy/test_production_composition.py::test_production_container_builds_one_shared_core_transport_composition tests/integration/test_installed_guest_ptt_offline.py -q --tb=short`

   Includes the real production construction seam (without startup) and synthetic installed Guest PTT with external I/O blocked by its fixture. Nothing started a live listener.
6. Scoped Ruff check on all sixteen files below: **All checks passed**. `ruff format --check` on the same list: **16files already formatted**. Handle46403 contains both static results before its focused pytest run.
7. Handle91521 TERMINAL exit0:

   `.venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py apps/core/src/tuntun_core/bootstrap/container.py`

   **Success: no issues found in5sourcefiles**. Inherited unused LocalAuthentication config note.
8. Scoped `git diff --check` for all sixteen files: exit0. `git diff --cached --quiet`: exit0; index remains empty. Read-only baseline diff inspection showed only intended imports/source method in container and required source wiring in builders.

Warnings are inherited LangGraph pending-deprecation noise and, in the combined regression invocation, a PytestAssertRewriteWarning for the previously imported `tests.fixtures.provider_routes`. These are recorded rather than called pristine. No known correctness concern remains; independent review is pending.

## Frozen source/test SHA-256 values (all sixteen changed paths)

```text
dc799e69348137e4c5e6d86073ca59d6384c6348619ca4c49f8a4bdd44f8635f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
da477051fbf84a74bceec57e1cb039c338e20b74e813d7fb975ff15a0d995251  apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
81864111be4788616b9a0d48e92b22ea5880c4405447b99ee2ba196730eed55c  apps/core/src/tuntun_core/bootstrap/owner_read_views.py
8e866955d5ec9c26f1097b3a25cc75da406f9eb855426e8191d6be5b350f4d6c  apps/core/src/tuntun_core/bootstrap/owner_mutations.py
faf7792e821bab4d1b37f45f224c938463f61635e0116b2796bb4eb2ebc9e44d  apps/core/src/tuntun_core/bootstrap/container.py
9ea428a36c99ac072257cdaf3c5a534277371b9802189f193d045df0a64515a5  tests/unit/api/test_owner_reachy_access_sources.py
210681326813bd272ff9bc43d3181c3a3e53498c30495a728d8c726aeed381f9  tests/integration/storage/test_owner_reachy_access_views.py
0b34bb80050a200c6a4b73bbbcbfad5c9b5fce2d91230047bad8c0da102d78aa  tests/integration/test_owner_reachy_access_http.py
2a9d777c3caaac820794795c8863b51c0886ebbe590766745e669dda245f09d5  tests/unit/api/test_owner_read_composition.py
0ba6370977ac478911435214e150d2dd10bd9d0f2b1c5aced85054617087a806  tests/unit/api/test_owner_profile_composition.py
4b11e28eebf134e1dc8f7e656bd4ee1b5136748dbd5657f7e713f41869076513  tests/integration/storage/test_owner_read_runtime.py
2955ffd550532c2290a01babc52bb91daed70ab5668b71072667986d622923b5  tests/integration/storage/test_owner_profile_results.py
786161f7579bc0b1c6330f1ba360790741ffaf7952147a5136decc633203d88a  tests/integration/storage/test_owner_profile_mutations.py
fa1760a168a434889eb57a9fb9eb2958f975789bc0d68a94268734229dbfd8fc  tests/integration/storage/test_owner_memory_mutations.py
3a89f1df149134ab51fa4fc64a258bceca0d225d16609f443d802fa8b211c680  tests/integration/test_owner_provider_budget_http.py
806456b1571d53419c7fa56135d4a0819e445b9d6aa00820dd887ddfb36a5582  tests/integration/reachy/test_production_composition.py
```
