# Enrolled-face prerequisite root evidence (in progress)

Accepted after v2 independent review and final root verification; see
enrolled-face-templates-checkpoint.md. Historical interim results below are retained
as evidence, not substituted for final acceptance. No stage, commit, install,
network or real-system action occurred.

## Identity read transport regression

Root reproduced the real64-subject failure before the narrow amendment:

```text
.venv/bin/python -m pytest tests/integration/storage/test_enrolled_face_templates.py::test_enrolled_face_template_reader_denies_instead_of_truncating_at_65 -q --tb=short
1 failed, 1 warning in 1.62s; exit1.
Failure: consent_receipts.latest -> AsyncUoW._adopt_result_envelope,
captured source retention bound exceeded.
```

After the amendment, root inspected the20-line diff: only one scalar-item helper
and profiles.get/consent_receipts.latest worker transport changed. SQL, parse logic,
scope, actual current-consent calls and transaction retention caps are unchanged.

```text
.venv/bin/python -m pytest tests/integration/storage/test_enrolled_face_templates.py::test_enrolled_face_template_reader_denies_instead_of_truncating_at_65 -q --tb=short
1 passed, 1 warning in 0.79s; exit0.

.venv/bin/python -m pytest tests/unit/identity/test_profiles.py tests/unit/identity/test_consent.py tests/integration/identity/test_consent_revocation.py tests/integration/identity/test_enrollment_sql.py tests/integration/storage/test_async_transactions.py -q --tb=short
301 passed, 1 warning in 21.27s; exit0.
```

Warning: existing LangChainPendingDeprecationWarning, not suppressed.

## Workspace preservation checkpoint

Before the additional identity read amendment, all77 out-of-scope prior dirty
source/test files matched enrolled-face-before-hashes.txt. The sole mismatch among
the78 recorded files was the explicitly allowed biometric-model-governance.md.
Index was empty; HEAD unchanged f779ee813929fdcf142d4adc681d2704c83f3a09.

## Parallel protocol tests

/root/enrolled_face_reader_contract_tests owns the new
tests/unit/identity/test_enrolled_face_template_reader.py plus separate report.
It covers actual reader clock/UoW/exception behavior with narrow timing/error
injection; it does not replace real encrypted-store or HMAC-consent evidence.

## Final-source root verification before independent review

```text
.venv/bin/python -m pytest tests/integration/storage/test_enrolled_face_templates.py tests/unit/identity/test_enrolled_face_template_reader.py tests/unit/identity/test_face_liveness.py tests/integration/storage/test_durable_face_liveness.py tests/unit/identity/test_face_consensus.py tests/unit/identity/test_face_enrollment.py tests/security/test_face_model_governance.py tests/security/test_face_template_crypto.py tests/security/test_face_retention.py tests/security/test_face_presentation_attacks.py tests/security/test_model_governance.py tests/acceptance/test_face_calibration.py tests/integration/storage/test_async_transactions.py tests/integration/storage/test_migrations.py tests/integration/identity/test_enrollment_sql.py tests/unit/identity/test_profiles.py tests/unit/identity/test_consent.py tests/integration/identity/test_consent_revocation.py tests/security/test_identity_negative_reachability.py -q --tb=short
875 passed, 1 existing warning in 60.77s; exit0.
```

All9 scoped production/test/governance SHA-256 hashes were unchanged across this
run. Root strict mypy passed all5 changed production modules (only the existing
unused-override configuration note). Ruff check/format and compileall passed all8
scoped Python files. Whole tracked diff --check passed. The independent review
packet is enrolled-face-templates-review-v1.diff; reviewer is
/root/enrolled_face_templates_review. Review verdict is still pending.

Separate root run of final protocol tests:28 passed,1 existing warning in0.23s.
Final v2 result on the same broad command above:878 passed,1 existing warning in
59.98s; exit0. All9 scoped hashes unchanged across the run. Root final Ruff/format,
strict mypy5 modules, compile and diff checks pass. Independent v2 review Approved,
no Critical/Important findings. See enrolled-face-templates-review-report-v2.md.

Available-surface registry tests are already separately accepted under
identity-absence-review-report-v2.md (root145 adjacent tests); their13 cases are
also included in the875 above, so these counts must not be summed as disjoint.
