# Async repair verification matrix

The existing .venv and temporary synthetic databases are the only execution environment.
No real ceremony, provider, device, model, Keychain, publication, dependency install,
commit or network operation is part of this repair.

| Requirement | Coverage |
| --- | --- |
| Serial worker admission, same owner thread, non-abandoning repeated cancellation, shared close | Task1 worker unit tests |
| Real persisted receipt verify/cancel/close, stable loop and thread across sync and async calls | Task1 SQLCipher lifetime tests and existing receipt acceptance tests |
| Explicit owned graph, no borrowed dependency adoption, partial setup ownership, same-thread close | Task2 graph and composition tests |
| Two children, every start/current read repeated, signed trial semantics, revocation before owner/signing | Root test_async_p1r0_signed_family.py |
| Actual latency and adult-review authority reopen, stable read/close loops, persisted mutation rejection | Root test_release_mixed_evidence_runtime.py |
| Real held SQL read cancellation, loop-truthful runtime closure, all-resources cleanup | Task2 family/runtime lifetime tests |
| Default approval, assembly and publication async gate wiring and setup/terminal cleanup | Task3 caller tests |
| Frozen input/snapshot lifetime across async verification | Existing assembly/candidate tests plus Task3 cancellation coverage |
| Existing synchronous family and latency consumers | Existing family/latency/soak acceptance suites |
| Manual publication remains manual | tests/release/test_no_auto_publication.py |
| Prior dirty work retained | Compare full before hashes and exact script/test backups, unchanged HEAD/index |

Final combined test selection (append any task-created caller test file):

```text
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
tests/acceptance/test_latency_deviation_approval.py
tests/acceptance/test_family_trial.py
tests/acceptance/test_soak_evidence.py
tests/acceptance/test_soak_thresholds.py
tests/release/test_candidate_assembly.py
tests/release/test_release_gate.py
tests/release/test_no_auto_publication.py
```

This matrix is a verification plan, not a claim that all cells have passed.
Independent task reviews and final integration review remain gates.
