## Global Constraints

- Work only in the existing live-cloud-production-composition worktree at HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. Preserve all pre-existing dirty work.
- No staging, commits, resets, cleaning, push, merge, deployments or activation.
- Use existing .venv only. No installs or external network. Synthetic private temporary SQLCipher databases and synthetic test keys only; no real data, secrets, Keychain, providers, camera or hardware.
- Edit files with apply_patch. Preserve historical migrations 0001 through 0015 byte-for-byte.
- No expiry policy, owner exception, public API/CLI/UI change, enum removal, pointer-cap increase or factory loop-guard relaxation.
- private_beta_child_trial is only for active K2/N1 subjects and the exact current guardian ID/generation. Grant, revoke and current lookup must enforce this; detached HMAC verification is not current authority.
- Preserve all release checks: exact receipt/child/guardian/purpose/policy, same current grant at stage-start and now, creation no later than stage-start, and any supplied expiry strictly after verification.
- Do not claim completion of the overall goal or physical/release readiness from these repairs.

### Task 2: Family verifier event-loop ownership and shutdown

**Modify only:**
- scripts/release_ceremony_composition.py
- tests/acceptance/test_release_ceremony_family_actions.py
**Create:**
- tests/integration/storage/test_family_consent_release_runtime.py

**Boundary:** _PersistedFamilyConsentReceiptVerifier owns its dedicated _ReleaseRuntime explicitly. Constructor accepts runtime plus clock and derives consents. Preserve existing validation and content-free denial. Composition creates/registers both runtime and verifier.

Static baseline: .superpowers/sdd/family-consent-mypy-baseline.txt records eight existing strict mypy errors before Task2 using explicit source MYPYPATH. Improve touched family consent typing with concrete ConsentService or a narrow protocol and the verifier's precise return type; no blanket Any or suppression. Require no new diagnostics; record the unchanged unrelated diagnostics honestly instead of broadening into unrelated release verifiers/P1R0 typing. Root will compare the residual set, not claim whole-script strict mypy green.

- [ ] Write real SQLCipher RED test: two calls on one production-created verifier must succeed for valid receipts (even one-child assembly needs this); old code fails second call because factory binds first Runner loop. Writer/setup uses separate factory closed on writer loop; verifier has a fresh dedicated factory.
- [ ] Constructor stores runtime, consents, clock, lazy Runner and terminal closed state. Verify rejects closed state and calls from already-running event loop before making a coroutine. Reuse one Runner for both reads and all calls, no successful-receipt cache.
- [ ] Add idempotent close(). Reject synchronous close inside active event loop before state/resource change, so later valid close remains possible. On owning Runner (create lazily even for unused verifier), await runtime.aclose(); in true finally close Runner and clear owned reference; mark verifier terminal. Normal runtime aclose shuts factory executor before engine.dispose. Preserve original shutdown error when runner cleanup also fails. Do not alter global _ReleaseRuntime cross-loop behavior or AsyncUnitOfWorkFactory.
- [ ] family_consent_receipt_verifier constructs verifier with runtime, appends to _verifiers and returns it; retain _runtimes entry. Existing composition.close closes verifier first; its subsequent runtime pass is idempotent via runtime.closed. Add an active-event-loop guard at the start of composition.close, before popping any owned verifier/runtime or creating any coroutine: otherwise a rejected verifier close would lose its registered ownership. This is a synchronous-entry guard only, not a rewrite of global runtime shutdown. Test rejected composition.close preserves registrations and later synchronous close completes.
- [ ] Real production SQLCipher tests: same receipt twice; multiple children; actual assemble preflight/final multiplicity or an exact two-pass child sequence; fresh SQL denial after replacement, revocation, guardian generation/reassignment, wrong ID, expiry/policy/HMAC defects using independent writer factory; no cache. Close after success, denial and unused construction; verify-after-close denied; no pending transaction or unclosed executor; idempotent composition.close. Active-loop verify/close guard emits no unawaited coroutine warning and leaves valid synchronous close possible. Inject runtime shutdown error to prove Runner still closes and original failure retained.
- [ ] Update existing fake-service shape tests to explicit mandatory owned-runtime lifecycle, retain all assertions. Real authority/lifetime proof must not mock ConsentService.require_current or UoW loop binding.
- [ ] Run new real tests plus full family-action and family-stage release acceptance tests and nearby release-composition suites selected from repository. Ruff/format, strict mypy of script (respect existing config), compilation/diff checks. Capture RED/GREEN.
- [ ] Report to .superpowers/sdd/family-consent-runtime-report.md; root independent review/fixes/root validation/checkpoint. No commit.

Task 2 verification command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_release_ceremony_family_actions.py tests/acceptance/test_family_trial.py tests/acceptance/test_release_evidence_gate.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_latency_deviation_approval.py -q --tb=short
```

Fixture navigation: tests/acceptance/test_soak_thresholds.py:_production_composition_config_for_keys and _secret_provider_config_for_keys provide synthetic static keys. Add the private SQLCipher database key to that synthetic file and use database kind sqlcipher in family_review_approval. The production runtime builder already supports this. Use the Task 1 real consent helper where useful, without editing its file. A fixed clock substitution is allowed; a fake successful consent service or patched UoW guard is not lifetime proof.
