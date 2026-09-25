# Family consent verifier lifetime checkpoint — 2026-09-20

Task2 is accepted, uncommitted at unchanged HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
This is verified progress, not completion of the broader goal or release readiness.

## Implemented boundary

The production-created persisted family-consent verifier explicitly owns its dedicated runtime and one lazy asyncio.Runner. All stage-start/current authority reads and subsequent calls use that same loop, with no successful-receipt cache. Runtime shutdown executes on the owning loop before Runner closure, including for an unused verifier; close is terminal and idempotent, and secondary Runner cleanup cannot replace the original shutdown error.

Active-loop verify rejects before creating a coroutine. Composition close rejects active-loop entry before changing ownership registrations. The global runtime shutdown behavior and SQLCipher factory loop guard remain unchanged, as do exact child/guardian/purpose/policy/time/same-grant receipt checks.

## Independent review

V1 and test-only v2 review: Spec Compliant / Quality Approved; no Critical or Important findings. The minor calendar-dependence observation is resolved with a fixed aware clock at the production construction seam, not a mocked consent service or factory. A real independent SQLCipher reader proves the re-signed expiry is valid at stage start and expired at verification time before the production verifier rereads it.

The existing LangChain pending-deprecation warning remains tracked and unsuppressed.

## Fresh root verification

Command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_family_consent_release_runtime.py tests/acceptance/test_release_ceremony_family_actions.py tests/acceptance/test_family_trial.py tests/acceptance/test_release_evidence_gate.py tests/acceptance/test_release_action_approval.py tests/acceptance/test_latency_deviation_approval.py tests/acceptance/test_report_gate.py tests/acceptance/test_p1r0_approval.py -q --tb=short
```

Final result after the clock refinement: **158 passed, 1 existing warning in 26.74s**, exit0.
The previous frozen-v1 run passed158 in26.99s. An earlier mistyped test_p1r0.py command exited4 with no tests and was immediately corrected; it is not a passing run or a product failure.

All three scoped Python files passed Ruff check, Ruff format check, py_compile and git diff --check after the final refinement.

Strict script mypy remains **not green**. With explicit source MYPYPATH and --follow-imports=silent, it reports exactly five pre-existing unrelated diagnostics, down from the recorded eight-error baseline:
- line693: latency_receipt_verifier object versus protocol.
- line696: family_review_receipt_verifier object versus protocol.
- lines1327/1329/1330: object.expires_at/candidate_version/candidate_commit.
No new diagnostics; the three touched family-consent errors are gone. The unused LocalAuthentication config note remains. No suppression or broad typing rewrite was introduced.

The implementer captured RED before the production change (the later real-SQLCipher call failed), then GREEN. Its exact chronology is in family-consent-runtime-report.md; root separately verified the final frozen result, not a reconstructed RED run.

Combined with the non-overlapping final447 Task1 storage tests, these two repairs have **605 distinct scoped passing cases**, not a whole-repository or actual end-to-end release claim.

## Preservation

All17 accepted Task1 source/test/package hashes remain exactly equal to child-trial-storage-checkpoint.md. The original93-file dirty-work audit still has82 byte-identical files and only the11 already-authorized Task1 head/package/fixture consumers changed. Task2's two previously clean files and one new integration test account for its implementation diff; no accepted recovery/browser work changed.

Historical0015 remains ae2b16c3c6bab561f4fce10ce5f44705e8528192f59563092b40797989fc3ee4. Tracked migrations0001-0014 have no diff. Index empty, HEAD unchanged. No installs/new venv, external network, real data/secrets, Keychain/providers/models/camera/hardware, staging, commits, deployment or activation.

Final scoped SHA256:

```text
4e3fccd58d2f0a2d76d115cf2b48fc35fd71d4df20a0a80cefc8ddcb30820c3c  scripts/release_ceremony_composition.py
4c4f9df13c469601035a9ad5ebd66f24911fc416a60a6b7ea92601c6bf0f5cbf  tests/acceptance/test_release_ceremony_family_actions.py
a52b52ebbcb1e74c4229707a0e9c7b962d2ed8e0b521e4053009bcbb73de0cc0  tests/integration/storage/test_family_consent_release_runtime.py
```

The first two hashes match frozen v1 exactly; only the reviewed new integration test changed in v2.

## Evidence and next work

All names below are under .superpowers/sdd:
- family-consent-runtime-brief.md and family-consent-runtime-report.md.
- family-consent-runtime-review-v1.diff and family-consent-runtime-review-v2-increment.diff.
- family-consent-runtime-review-report-v1.md and -v2.md.
- family-consent-mypy-baseline.txt.
- child-trial-storage-checkpoint.md and child-trial-wheel-verification.md (Task1 authority).
- p1r0-verifier-loop-boundary-audit.md.
- child-trial-export-entrypoint-audit.md.

A separate pre-existing integration gap is source-confirmed: async approve_p1r0 directly calls synchronous evidence verification, which can enter these Runner-based dependencies inside a running loop. The158 tests do not prove that full real-SQLCipher approval path. Next work is a synthetic dynamic reproduction and separate reviewed ownership/cancellation-safe plan; do not remove the family verifier guard or use an abandoned worker. No repair of that boundary is claimed here.

Missing child-trial receipt-export CLI contract inputs, console visibility, face retention/model/camera contracts, browser recovery and public owner recovery remain open; pending user choices are not approval. Keep the overall goal active. Do not reimplement either accepted repair.
