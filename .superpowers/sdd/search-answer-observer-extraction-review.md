# Answer observer extraction — independent source review

## Spec verdict: PASS for extraction-only scope

Read the entire new observation fixture and complete two-file diffs against `.superpowers/sdd/answer-direct-capture-before/`, plus the handoff and caller/import context. No actionable finding.

The four functions were moved without behavioral changes except the required `orchestrators` keyword forwarded to the accepted `answer_fixture`. Answer-shell supplies its exact prior `lambda f: _ReceiptFactory(f, "answer")`. `_case` retains its unprepared default, context selection, counted-original drain and primary handling; all test bodies are unchanged by the full diff.

The new fixture retains initialization before observer installation, exact observation-error identity, first-error retention, opaque primary notes, the same setup/operation separation and sole operation-original appender, passive entry multiplicity checks, and original `_request` delegation/task retention before caller wait. Its final check still observes actual cleanup owner results and preserves an already-escaping primary. No identity, task-result, SQL, native cleanup or custody assertion was weakened.

The fault probe's sole delta retargets its `shells` module alias to `tests.fixtures.search_answer_capture_observation`. Both its read of `_observe_answer_capture` and its scoped patch therefore address the live global used by the moved wrapper. It does not patch a stale answer-shell re-export. All four scenarios and their assertions are otherwise byte-identical to the beforeimage.

## Quality verdict: PASS

The extracted module imports native types and the accepted fixture, not either target answer test module or answer-shell. Existing answer-fixture dependencies are unchanged. Answer-shell retains its receipt-factory dependency, while the new observer no longer depends on it; no new reverse import edge/cycle was introduced. Explicit orchestrator forwarding provides the intended reuse seam without copying recently qualified exception/custody logic.

This verdict covers only the three frozen paths. The direct nine-caller migration and new child acceptance remain unreleased under the prior plan-review hold: exact per-scenario native outcome/error-order/custody contracts and the representative qualification checkpoint are still required. No Gate B/D or ordinary-close acceptance is implied.

## Evidence and hashes

Source-only review: no imports, runtime, lint/format, Git, network, or source edits. ROOT reports extraction lint/format `77fd71` passing; the extraction runtime gates were ROOT-owned and pending when this review was written.

Independently checked reviewed SHA-256:

- `tests/fixtures/search_answer_capture_observation.py`: `580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880`.
- `tests/integration/search/test_search_status_answer_shells.py`: `748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff`.
- `tests/fixtures/search_answer_receipt_capture_fault_probe.py`: `76aa987940b9161a88606e4995e05e09f24b76f79af02a926aa8a704306457d2`.

Beforeimages independently match shell `79164d73008a9effb946caa39e60608e6bbc9e6eac2f6f78dd5452cbfc8e94b2` and probe `37d97e3e3364265002975275364f1dd77db03ee197cb0124ce9982da2233c031`. Also checked the handoff's six protected guards: accepted answer fixture, subject capture helper, receipts, fault parent, direct answer-path and answer-components sources all retain the stated hashes.

Only this review report was written.
