# Async repair root verification — interim, not final acceptance

Date: 2026-09-20

The root ran the selected18-file matrix after the three implementation slices
froze. SHA256 values for8 production modules and18 test modules matched before
and after execution.

Result: **248 passed,1 warning in51.37s**. The warning is the pre-existing
LangChainPendingDeprecationWarning about allowed_objects. The selected tests use
synthetic evidence and private temporary SQLCipher databases, not production
systems or an actual release ceremony.

Selection:

```
tests/unit/test_release_async.py
tests/integration/storage/test_release_receipt_async_lifetime.py
tests/integration/storage/test_release_evidence_async_lifetime.py
tests/integration/storage/test_release_mixed_evidence_runtime.py
tests/integration/storage/test_async_p1r0_signed_family.py
tests/integration/storage/test_family_consent_release_runtime.py
tests/acceptance/test_release_action_approval.py
tests/acceptance/test_release_ceremony_family_actions.py
tests/acceptance/test_release_evidence_gate.py
tests/acceptance/test_p1r0_approval.py
tests/acceptance/test_release_async_callers.py
tests/acceptance/test_latency_deviation_approval.py
tests/acceptance/test_family_trial.py
tests/acceptance/test_soak_evidence.py
tests/acceptance/test_soak_thresholds.py
tests/release/test_candidate_assembly.py
tests/release/test_release_gate.py
tests/release/test_no_auto_publication.py
```

Task1 independently approved in async-task-1-review-v2.md. This test run predates
the additional Task2 partial-runtime and Task3 assembly-promotion review fixes;
it must not be used as the final proof for their eventual code. See their v1
review reports and follow-up fix reports. Final verification and integrated
review still required.

Interim prior-dirty preservation:101/103 byte-identical. Only the authorized
scripts/release_ceremony_composition.py and
tests/acceptance/test_release_ceremony_family_actions.py differ. Previously clean
files changed for this repair and new repair files are separately scoped in the
plan. No staging, commit, deployment, release or activation was performed.
