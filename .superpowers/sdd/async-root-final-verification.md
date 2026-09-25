# Async repair root final verification

Date: 2026-09-20

## Test evidence

Fresh root execution after both review fixes, using the existing .venv:

```
.venv/bin/python -m pytest -q tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py tests/integration/storage/test_release_evidence_async_lifetime.py tests/integration/storage/test_release_mixed_evidence_runtime.py tests/integration/storage/test_async_p1r0_signed_family.py tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_release_ceremony_family_actions.py tests/acceptance/test_release_evidence_gate.py tests/acceptance/test_p1r0_approval.py tests/acceptance/test_release_async_callers.py tests/acceptance/test_latency_deviation_approval.py tests/acceptance/test_family_trial.py tests/acceptance/test_soak_evidence.py tests/acceptance/test_soak_thresholds.py tests/release/test_candidate_assembly.py tests/release/test_release_gate.py tests/release/test_no_auto_publication.py tests/integration/storage/test_release_partial_runtime_lifetime.py tests/release/test_release_ceremony_production.py
277 passed, 1 warning in 57.67s
```

The warning is the existing LangChainPendingDeprecationWarning concerning
allowed_objects. All28 production/test hashes below matched before and after the
run. This is scoped verification with synthetic evidence and private temporary
SQLCipher/SQLite, not a whole-project suite, installed-wheel test, real ceremony,
deployment or publication claim.

## Static checks and known typing limits

Ruff check, Ruff format --check and py_compile pass across all19 changed Python
files. git diff --check passes. Strict source-path mypy on release_async,
release_action_approval and release_evidence_async exits0.

The source-path composition/latency mypy run retains exactly three prior object
attribute diagnostics (the earlier two protocol errors were removed). The
caller-focused skip-import baseline retains exactly four prior diagnostics; no
new caller diagnostic. Whole-project or whole-script mypy is not claimed green.
No missing stubs were installed and no suppression was added.

```
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --strict --follow-imports=silent scripts/release_async.py scripts/release_action_approval.py scripts/release_evidence_async.py
exit 0


MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --strict --follow-imports=silent scripts/release_ceremony_composition.py scripts/approve_latency_deviation.py
exit 1
scripts/release_ceremony_composition.py:1580: error: "object" has no attribute "expires_at"  [attr-defined]
scripts/release_ceremony_composition.py:1582: error: "object" has no attribute "candidate_version"  [attr-defined]
scripts/release_ceremony_composition.py:1583: error: "object" has no attribute "candidate_commit"  [attr-defined]
pyproject.toml: note: unused section(s): module = ['LocalAuthentication']
Found 3 errors in 1 file (checked 2 source files)

MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --follow-imports=skip scripts/approve_p1r0.py scripts/assemble_release.py scripts/release_gate.py
exit 1
scripts/approve_p1r0.py:102: error: Class cannot subclass "P1R0PasskeyReceiptVerifier" (has type "Any")  [misc]
scripts/approve_p1r0.py:125: error: "object" has no attribute "commitment"  [attr-defined]
scripts/approve_p1r0.py:134: error: "object" has no attribute "execute_p1r0"  [attr-defined]
scripts/approve_p1r0.py:150: error: "object" has no attribute "verify"  [attr-defined]
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Found 4 errors in 1 file (checked 3 source files)
```

## Preservation

The pre-task dirty-file baseline has103 paths;101 remain byte-identical. Only
scripts/release_ceremony_composition.py and
tests/acceptance/test_release_ceremony_family_actions.py changed as explicitly
authorized overlapping consumers. Previously clean scripts/tests changed within
the plan are not part of that prior-dirty count.

HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09. Index remains empty.
No staging, commits, installs, new environments, real systems, network, secrets,
hardware, deployment, activation, tag or publication actions occurred.

## Verification hashes

```
8f7d412630fed5c7a30246f48985c3d603f4fdff61b5a5d9ed2f48413512a067  scripts/release_async.py
4475416917091fe0f57fb751572946eed86f5e0d43dedf1d0b72b4a382e3a9ad  scripts/release_evidence_async.py
59c4a52b8105c3f05e74048b9a3bcfba7945f8fee3ee9c43e8783e68047396e1  scripts/release_action_approval.py
d123d249bb0c9b28e1a867b9add099488dd576301e482a07152d0e2ed5cbbc49  scripts/release_ceremony_composition.py
c5d99db8b8611605157431c32b933505db486e2fe07fe4d54886948707affd16  scripts/approve_latency_deviation.py
5e1dc1352771d2e656a22a9bc2fbf212ad7b6176a7575d09ffa952a874e79daf  scripts/approve_p1r0.py
d693de54b1f74a2327a2d5c8765cae9dfad605e45cf45d573ecf8276955996e9  scripts/assemble_release.py
27245eb6770c82e3f381b8adcbf692a3916d97c93624a23171fd68e54b122d8a  scripts/release_gate.py
466a553813ceb6d1534b15b49586b6a3a0ce0c5a44849cfbbe00affa6cad6661  tests/unit/test_release_async.py
9237ed18638b4403c69113774b164576379e48154ba2816a30ed3c8251f23fb1  tests/integration/storage/test_release_receipt_async_lifetime.py
6070c5af4ecc8c6d05fc6f2f40f0e7145184b36ae00d1ecde3498a4246508c18  tests/integration/storage/test_release_evidence_async_lifetime.py
1af19cd237b2b859cbaa1cc19f6e425fb040e5eef367cbb46842fd243a930cbd  tests/integration/storage/test_release_mixed_evidence_runtime.py
ca09f4027c4cd27f543f3cd6573d414b68d1f9782642a0952e279280892af4a3  tests/integration/storage/test_async_p1r0_signed_family.py
a52b52ebbcb1e74c4229707a0e9c7b962d2ed8e0b521e4053009bcbb73de0cc0  tests/integration/storage/test_family_consent_release_runtime.py
91e4030a60259ab8cdcfe66722bc662168c1c9d18d324aad5a6aff97e20f8e58  tests/acceptance/test_release_action_approval.py
941a5a662c52cc05d05780df7ef5afdbb36e4840f546729ed60ff06ba38c17a8  tests/acceptance/test_release_ceremony_family_actions.py
1ee0900dc6ca169198b83158e17690ff50d878aea5345256fe57ae879e5f31d1  tests/acceptance/test_release_evidence_gate.py
c9e30ba46dafa384bb662518b8a2ce5485f0854b015bd8b8cff40460860258c4  tests/acceptance/test_p1r0_approval.py
472e4b983cf2708d35825062faedaab508c08ce73bab59e1f91a1379b14f8295  tests/acceptance/test_release_async_callers.py
afad6bc625b3548fc735f3d1aed6136bbad83c15333ab8b9dbb60e64091d6264  tests/acceptance/test_latency_deviation_approval.py
064475d0a8154be42c8c83ab26dcd77a06d02caabaf8d7038498c616a8fc60ef  tests/acceptance/test_family_trial.py
97437f7ebbf93805b80769a1043775cb334259524af30aeb0c41d0b32e9d1c30  tests/acceptance/test_soak_evidence.py
f40c239ecd7ec4d47c9306cee0cc51010fca5d3d93c457b312a60c8d34b2aab9  tests/acceptance/test_soak_thresholds.py
0caf47267ecdbbfa17792b3e56a2695c4bc92c30b07cb536e7f07308f896df99  tests/release/test_candidate_assembly.py
d8e6d92e6e2c4a101ed5815705883ad5c38aecac6bd2f54255e320ed1df528a5  tests/release/test_release_gate.py
05170d6e98ae10ce6c380cd29dc87ff3387988c738a4dab9925dee0c7f04baf5  tests/release/test_no_auto_publication.py
f273a80d5145d323acab0e6134e524b589ee46cbdde512a5b3dc6b8f1b7397ae  tests/integration/storage/test_release_partial_runtime_lifetime.py
786c4da19f258cd11b0afa4c6aa964d9c0329ecd8768b1b3088988702835da08  tests/release/test_release_ceremony_production.py
```

## Review boundary

All three task v2 reports approve their scoped code with no remaining findings.
The final integrated review is separately recorded in
async-final-integration-review.md. This verification file records execution
evidence, not an independent review verdict or full-project acceptance.
