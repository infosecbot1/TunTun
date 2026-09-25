# Durable child-trial consent and verifier repair

> Use subagent-driven development for these two sequential, independently reviewed tasks.

**Goal:** make the already-approved private_beta_child_trial receipt durable and current-guardian-only, and make the production family verifier usable repeatedly with correctly owned shutdown.

**Existing design authority:** docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:7079-7094 and 8358-8379. The child stage requires live durable exact child/guardian/purpose/policy/stage-start authority. This is a defect repair within that contract, not a new consent surface or release ceremony.

**Architecture:** new forward SQLCipher migration 0016 plus existing ConsentService gates; generic repository unchanged. A second task gives the dedicated release verifier one owned event loop/runtime. Task 2 depends on Task 1 being reviewed.

## Global Constraints

- Work only in the existing live-cloud-production-composition worktree at HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. Preserve all pre-existing dirty work.
- No staging, commits, resets, cleaning, push, merge, deployments or activation.
- Use existing .venv only. No installs or external network. Synthetic private temporary SQLCipher databases and synthetic test keys only; no real data, secrets, Keychain, providers, camera or hardware.
- Edit files with apply_patch. Preserve historical migrations 0001 through 0015 byte-for-byte.
- No expiry policy, owner exception, public API/CLI/UI change, enum removal, pointer-cap increase or factory loop-guard relaxation.
- private_beta_child_trial is only for active K2/N1 subjects and the exact current guardian ID/generation. Grant, revoke and current lookup must enforce this; detached HMAC verification is not current authority.
- Preserve all release checks: exact receipt/child/guardian/purpose/policy, same current grant at stage-start and now, creation no later than stage-start, and any supplied expiry strictly after verification.
- Do not claim completion of the overall goal or physical/release readiness from these repairs.

## Migration design clarification

Packaging safety refinement: use only the packaging-specific scenario-guard case in the command below. The full scenario-guard suite includes tests that temporarily mutate current site-packages and use loopback networking. See .superpowers/sdd/child-trial-packaging-audit.md. A direct cached Hatchling build is allowed; no real Makefile wheel-smoke/install target is authorized. Root may verify the wheel's extracted migration assets with existing dependencies; that is not an isolated installed-wheel/runtime check.

The prior read-only repair map used “exact expected schema text” loosely. This execution plan deliberately uses exact targeted CHECK fragments, not a full-table DDL allowlist tied to one SQLAlchemy/Alembic release. Require one occurrence of the source fragment, zero occurrences of destination/ninth-purpose fragments on upgrade, and the inverse on downgrade. Replace once and preserve every other SQL byte. Reject unexpected targeted shapes before mutation; require one-row UPDATE and exact readback. This does not claim to validate arbitrary unrelated legacy DDL. Snapshot tests prove the supported legacy schema's columns, indexes, rows and incoming/outgoing references remain intact. The audit's full-DDL freeze concern is resolved by this explicitly narrower transformation contract.

### Task 1: Durable storage and child-only consent authority

**Existing files to modify (exclusive ownership):**
- apps/core/src/tuntun_core/services/identity/consent.py
- tests/contract/test_v1_types_and_ports.py
- tests/unit/identity/test_consent.py
- tests/identity_support.py
- tests/integration/identity/test_profile_consent_migration.py
- tests/integration/storage/test_migrations.py
- apps/core/pyproject.toml
- Makefile
- tests/unit/test_package_smoke.py
- tests/security/test_scenario_guard.py
- tests/integration/deploy/test_core_macos_lifecycle.py
- tests/security/test_identity_negative_reachability.py
- tests/integration/storage/test_durable_face_liveness.py
- tests/integration/storage/test_owner_action_sessions.py
- tests/integration/storage/test_enrolled_face_templates.py

**Create:**
- apps/core/migrations/versions/0016_private_beta_child_trial_consent.py
- tests/integration/storage/test_child_trial_consent.py

Test placement clarification: the focused new test_child_trial_consent.py may contain both the0016-specific migration safety/snapshot tests and real service/UoW lifecycle tests. Keep graph/current-head assertions in test_migrations.py. No additional file ownership is implied.

**Do not edit:** release_ceremony_composition.py or release acceptance tests (Task 2), repository production code, generated contracts, recovery files, historical migrations, other plans.

- [x] Write regression tests first and capture expected RED: direct ninth-purpose insertion fails old CHECK; owner/adult denial-before-read is absent; current actor/current guardian mismatch is denied. Existing exact-enum test failure is baseline evidence, not a substitute for these behavioral RED tests.
- [x] Implement 0016 with revision "0016_private_beta_child_trial_consent", predecessor "0015_owner_action_sessions". Frozen purpose fragments retain original order. Replace old CHECK once with nine-value CHECK followed by this new CHECK (the text is exact):
```sql
CHECK (purpose!='private_beta_child_trial' OR (guardian_id IS NOT NULL AND guardian_generation IS NOT NULL AND guardian_generation >= 1 AND actor_id=guardian_id))
```
  Use get_bind Connection; select exactly consent_receipts table SQL; validate targeted fragment counts before writable_schema. Store schema_version, enable writable_schema, update exactly one sqlite_master row, require exact SQL readback, increment schema_version by one, restore writable_schema in finally and require 0 afterward. Require integrity_check rows exactly [("ok",)] and empty foreign_key_check. Stable RuntimeError messages for shape, row/readback, integrity/FK failures. No table rebuild.
- [x] Downgrade must first refuse ANY row with purpose private_beta_child_trial (granted or revoked/history/non-current). Without such rows, require the precise inserted combined fragment exactly once, restore old fragment, preserve other bytes and run same checks. Failures must roll back schema/revision/version through real Alembic explicit transaction.
- [x] Add child-only gates in _require_subject_authority and require_current_in_uow before receipt lookup, with error "private_beta_child_trial_guardian_consent_required". Extend the existing child-memory current receipt actor/guardian/generation branch to include PRIVATE_BETA_CHILD_TRIAL. Existing exact guardian grant/revoke branch and all HMAC/time/profile checks remain. No mandatory expiry for new purpose:
```python
if (
    purpose is ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL
    and subject.profile_class.value not in CHILD_CONSENT_CLASSES
):
    raise ConsentDenied("private_beta_child_trial_guardian_consent_required")
```
  In _require_subject_authority use command.purpose and the existing profile_class local. Preserve the service's ConsentDenied exception contract.
- [x] Real SQLCipher tests use tests/integration/storage/conftest.py migrated_database, actual ConsentService and production UoW/repositories. Seed synthetic identity through existing test patterns. Prove child grant/commit/reload/current, replacement, revocation, current pointers, expired/corrupt/stale/reassigned guardian rejection; all eight eligible child purposes fit existing cap, ninth pointer rejected before insertion. Test null and malformed guardian shape directly in SQL. Close each real factory on its owner loop before engine disposal.
- [x] Migration tests: graph/head and predecessor; exact old-to-new transformation; valid granted/revoked rows with optional expiry; guardian null, generation null/zero/negative, actor mismatch rejection; existing receipt rows plus enrollment_sessions and biometric_templates incoming-reference rows preserved. Snapshot table rootpage, all columns/FKs/indexes (including autoindexes and per-index columns/rootpages), child SQL/FKs/rows. Clean downgrade/re-upgrade preserves snapshots and increments schema_version once per rewrite. Both granted/revoked history refuse downgrade without mutation. Altered/duplicate targeted fragments refuse pre-write. Real SQLCipher post-rewrite FK failure and bounded injected integrity failure roll back schema/revision/version. Narrow UPDATE/schema-version fault injection must prove writable_schema OFF attempted in finally.
- [x] Update current enum expectation to nine; head schema expectation to nine/new guardian clause. Manually applied identity fixture imports/applies0016 after0015 and downgrades before0015. Historical0002-only fixtures remain eight. Add owner/adult grant/revoke/current denial-before-read tests; preserve existing errors for other purposes.
- [x] Add packaged migration asset; retain all previous assets. Update only current-head assertions to0016 in listed consumers. Makefile wheel smoke checks new file/head and ninth-purpose/check presence. Do not execute its install/create-venv target. Do not mechanically replace intentional0015-target tests.
- [x] Run focused tests and all changed-test suites, Ruff check/format, strict mypy for migration/service, compilation and git diff --check. Use installed tooling only. Record exact RED/GREEN commands/counts; report any unrun package-install gate honestly.
- [x] Self-review task-only diff against before copies in .superpowers/sdd/child-trial-baseline.md; report to .superpowers/sdd/child-trial-storage-report.md. Root generates diff, independent review, fixes/re-review, root verification. No commit.

Verification selection:
```text
.venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes tests/unit/identity/test_consent.py tests/integration/identity/test_profile_consent_migration.py tests/integration/storage/test_child_trial_consent.py tests/integration/storage/test_migrations.py -q --tb=short
.venv/bin/python -m pytest tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges tests/security/test_identity_negative_reachability.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py -q --tb=short
```

### Task 2: Family verifier event-loop ownership and shutdown

**Modify only:**
- scripts/release_ceremony_composition.py
- tests/acceptance/test_release_ceremony_family_actions.py
**Create:**
- tests/integration/storage/test_family_consent_release_runtime.py

**Boundary:** _PersistedFamilyConsentReceiptVerifier owns its dedicated _ReleaseRuntime explicitly. Constructor accepts runtime plus clock and derives consents. Preserve existing validation and content-free denial. Composition creates/registers both runtime and verifier.

Static baseline: .superpowers/sdd/family-consent-mypy-baseline.txt records eight existing strict mypy errors before Task2 using explicit source MYPYPATH. Improve touched family consent typing with concrete ConsentService or a narrow protocol and the verifier's precise return type; no blanket Any or suppression. Require no new diagnostics; record the unchanged unrelated diagnostics honestly instead of broadening into unrelated release verifiers/P1R0 typing. Root will compare the residual set, not claim whole-script strict mypy green.

- [x] Write real SQLCipher RED test: two calls on one production-created verifier must succeed for valid receipts (even one-child assembly needs this); old code fails second call because factory binds first Runner loop. Writer/setup uses separate factory closed on writer loop; verifier has a fresh dedicated factory.
- [x] Constructor stores runtime, consents, clock, lazy Runner and terminal closed state. Verify rejects closed state and calls from already-running event loop before making a coroutine. Reuse one Runner for both reads and all calls, no successful-receipt cache.
- [x] Add idempotent close(). Reject synchronous close inside active event loop before state/resource change, so later valid close remains possible. On owning Runner (create lazily even for unused verifier), await runtime.aclose(); in true finally close Runner and clear owned reference; mark verifier terminal. Normal runtime aclose shuts factory executor before engine.dispose. Preserve original shutdown error when runner cleanup also fails. Do not alter global _ReleaseRuntime cross-loop behavior or AsyncUnitOfWorkFactory.
- [x] family_consent_receipt_verifier constructs verifier with runtime, appends to _verifiers and returns it; retain _runtimes entry. Existing composition.close closes verifier first; its subsequent runtime pass is idempotent via runtime.closed. Add an active-event-loop guard at the start of composition.close, before popping any owned verifier/runtime or creating any coroutine: otherwise a rejected verifier close would lose its registered ownership. This is a synchronous-entry guard only, not a rewrite of global runtime shutdown. Test rejected composition.close preserves registrations and later synchronous close completes.
- [x] Real production SQLCipher tests: same receipt twice; multiple children; actual assemble preflight/final multiplicity or an exact two-pass child sequence; fresh SQL denial after replacement, revocation, guardian generation/reassignment, wrong ID, expiry/policy/HMAC defects using independent writer factory; no cache. Close after success, denial and unused construction; verify-after-close denied; no pending transaction or unclosed executor; idempotent composition.close. Active-loop verify/close guard emits no unawaited coroutine warning and leaves valid synchronous close possible. Inject runtime shutdown error to prove Runner still closes and original failure retained.
- [x] Update existing fake-service shape tests to explicit mandatory owned-runtime lifecycle, retain all assertions. Real authority/lifetime proof must not mock ConsentService.require_current or UoW loop binding.
- [x] Run new real tests plus full family-action and family-stage release acceptance tests and nearby release-composition suites selected from repository. Ruff/format, strict mypy of script (respect existing config), compilation/diff checks. Capture RED/GREEN.
- [x] Report to .superpowers/sdd/family-consent-runtime-report.md; root independent review/fixes/root validation/checkpoint. No commit.

Task 2 verification command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_release_ceremony_family_actions.py tests/acceptance/test_family_trial.py tests/acceptance/test_release_evidence_gate.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_latency_deviation_approval.py -q --tb=short
```

Fixture navigation: tests/acceptance/test_soak_thresholds.py:_production_composition_config_for_keys and _secret_provider_config_for_keys provide synthetic static keys. Add the private SQLCipher database key to that synthetic file and use database kind sqlcipher in family_review_approval. The production runtime builder already supports this. Use the Task 1 real consent helper where useful, without editing its file. A fixed clock substitution is allowed; a fake successful consent service or patched UoW guard is not lifetime proof.

## Acceptance and handoff

Both tasks require independent Spec Compliant and Quality Approved outcomes, fresh root test/static results, final source hashes and preservation audit against93 pre-existing dirty hashes. Write checkpoint, progress ledger and outer RECOVERY_HANDOFF only after evidence. Overall goal stays active: owner-console choice, face ownership, public recovery/browser contracts and real physical/release acceptance are outside these repairs.
