# Supplemental real receipt gate-lifetime tests

Root-owned test: tests/integration/storage/test_release_mixed_evidence_runtime.py.

- RED: .venv/bin/python -m pytest -q tests/integration/storage/test_release_mixed_evidence_runtime.py — 2 failed with missing scripts.release_evidence_async, the new owned boundary not yet implemented.
- Initial GREEN: same command — 2 passed, 1 existing LangChainPendingDeprecationWarning, 2.02 seconds.
- Both actual persisted latency and adult-family-review receipt chains run under the new async aggregate gate group, with two fresh successful reads and a later real owner-authority deletion rejected. Group construction is lazy and once-only; read loop/thread identities are stable and differ from the async caller. Factory close executes on its read owner loop, loop is closed, factory closed, no active transaction, Runner cleared.
- Signature/measurement semantics unrelated to this ownership boundary are explicit existing gate-fixture doubles. The selected receipt/proposal/claim/passkey chain, SQLCipher transactions and lifecycle are real. This is not full-ceremony or production-readiness proof.
- Ruff check passed; format corrected with formatter. Final combined root verification and independent review remain pending.

## Signed family / actual async approval integration

Additional root test: tests/integration/storage/test_async_p1r0_signed_family.py.

- Original defect RED evidence is the preserved p1r0-loop-boundary-diagnostic-report.md: the actual signed family trial/current consent gate failed inside async approval before any owner action. No production edits were made in that diagnostic turn.
- The new positive regression uses the repaired default approve_p1r0 helper with an owned group, actual signed family trial/schema/signature verification and production SQLCipher current-consent verifier. Two children each receive stage-start and current reads, and another verification repeats all reads on the identical owner loop.
- A real consent revocation causes subsequent approval to fail with guardian_consent; owner-service and signer counters remain unchanged. Factory, transaction and Runner terminal states are asserted after closure.
- Initial command: .venv/bin/python -m pytest -q tests/integration/storage/test_async_p1r0_signed_family.py — 1 passed, 1 existing LangChainPendingDeprecationWarning, 1.78 seconds.
- Security/acceptance/soak semantics and final owner authority service remain explicit synthetic fixtures. This is actual async caller/family boundary proof, not end-to-end production ceremony proof.
- Ruff check passed and formatter applied. Final combined verification pending.

## Actual wrong-loop runtime regression

Root added a production-created _ReleaseRuntime using the private real SQLCipher
fixture. A genuine factory SELECT binds its retained owner loop; closing from a
different live Runner raises without disposing the engine or setting closed.
The retained owner then closes the factory and engine in order; composition's
later sweep does not re-close on the wrong loop or dispose twice.

Command: .venv/bin/python -m pytest -q tests/integration/storage/test_release_mixed_evidence_runtime.py
Result: 3 passed, 1 existing LangChain warning, 2.51 seconds. An ensuing Ruff
SIM117 style observation was fixed without changing the tested lifecycle.
