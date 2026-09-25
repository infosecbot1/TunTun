# Final direct-answer bodies migration: source freeze

Implemented only the two released integration modules after reading the complete final migration brief and the preceding representative requirements. ROOT separately owns the probe expansion. No runtime, imports, collection, tests, lint, formatting commands, Git or database operations were performed. Historical representative GREEN is not a claim about this final migration.

## Frozen owned source

| Path | Lines | SHA-256 |
| --- | --- | --- |
| `tests/integration/search/test_search_status_answer_path.py` | 632 | `a30d7007e054ae498408aa4f833e4f5b3486167d39eeaa54e12607be2507de8a` |
| `tests/integration/search/test_search_status_answer_components.py` | 601 | `db705af0a99ce1e0e5a9485bab7cfc3ac41001c052a6ced28e7a0f7959fe7787` |

Immediate beforeimages matched the representative freeze: answer-path `738dd9079bdc8d7493adb5bac6029faf8b40f30fb04c5dd53834948664a0bb9e`; components `6c84d746bbdb1de9836a8fb12162d2709d086e8073d3baf480203e04755dbf04`. Full diffs were inspected against `answer-direct-representative-before/`.

## Exact final topology

All seven original start-reaching public functions now accept only `tmp_path`, except the receipt parent accepts `(tmp_path, branch)` and retains the exact original three-ID parameter decorator. Parent bodies do only the agreed `run_capture_child` invocation:

| Parent | Scenario |
| --- | --- |
| `test_actual_dispatch_requires_acknowledged_first_pass` | `dispatch` |
| `test_all_actual_two_pass_branches_forward_owned_receipt` | unchanged `branch`: `answer`, `no_sources`, `bad_citation` |
| `test_actual_source_validation_requires_settled_committed_ack` | `validation` |
| `test_close_after_validation_commit_prevents_first_resolution` | `validation_close` |
| `test_close_during_rejected_source_prevents_next_resolution` | `rejected_close` |
| `test_actual_factory_preserves_shared_status_receipt_and_attempt_graph` | `factory_plan` |
| `test_unregistered_real_registry_stops_actual_factory_before_reasoning` | `unregistered` |

Removed all four `test_capture_qualification_*` nodes. Static source inspection shows the original 13 public names and receipt's three parameter IDs, corresponding to the intended original 15 identities; actual collection remains ROOT's verification responsibility. No migrated parent retains native database/catalog/clock/evidence/monkeypatch fixture arguments.

## New bodies and preserved contracts

Factored exactly three new private helpers with the brief's exact APIs:

- `_run_actual_source_validation_requires_settled_committed_ack`
- `_run_close_during_rejected_source_prevents_next_resolution`
- `_run_unregistered_real_registry_stops_actual_factory_before_reasoning`

Each retains keyword-only `subject_mode="unprepared", capture_evidence=None`, the reviewed original/captured fixture selection, and exact captured provider context rather than any copied binding/context. Unregistered explicitly forwards mode to the unchanged shared planning helper. Existing primary exception scopes remain; `as stopped` was added only to the previously unbound rejected-close and unregistered exception contexts to retain exact P.

Every original assertion and lexical patch/order is preserved, including source validation's signed accounting read and acknowledgment IDs, rejected-close's exact one-resolver outcome/phase, and unregistered's exact real registry denial and empty redaction rows. No extra SQL, request, close, observer or original/task appender was added. At actual fixture yield each new helper stores the fixture before its first body await; after all original assertions it stores primary, `local_originals=None`, record, slot, body phase/cursor, finish permit/attempt/settlement and `body_complete=True` last.

Read-only textual comparisons against the representative source confirmed unchanged complete bodies (excluding separating trailing whitespace) for:

- All six non-start tests, including the independent native-session attempt case.
- All four existing representative private helpers and their evidence logic.
- `_planned_and_citations`, including its default-unprepared mode.

The validation-close existing helper remains the only helper retaining a test-local original list. Positive receipt decision/cursor/pending-finish assertions and the F/S cleanup contracts were not changed. The child probe's native outcome qualification remains ROOT-owned.

## Rechecked protected guards

| Path | Unchanged SHA-256 |
| --- | --- |
| `tests/fixtures/search_answer_capture_observation.py` | `580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880` |
| `tests/integration/search/test_search_status_answer_shells.py` | `748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff` |
| `tests/fixtures/search_answer_receipt_capture_fault_probe.py` | `76aa987940b9161a88606e4995e05e09f24b76f79af02a926aa8a704306457d2` |
| `tests/fixtures/search_answer_path.py` | `28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754` |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |

No interface concern identified. Both owned sources are frozen. ROOT may perform serial five-new-case qualification, full original-15 verification and independent whole-three-path review after its probe also freezes. Unexpected native outcomes remain stop/review conditions, not grounds to broaden F/S. No project completion or Gate B/D assertion follows from this source handoff.
