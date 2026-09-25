# Answer observer extraction: source freeze

Extraction-only stage implemented and frozen. No direct caller, new direct child, production, accepted capture helper, or native lifecycle changes. No runtime/import/collection, formatting, linting, or Git operations performed; ROOT owns verification. The pre-refactor four exceptional cases, eight non-close receipts and seven accepted capture/default cases remain historical baseline, not post-extraction proof.

## Frozen Python paths

| Path | SHA-256 |
| --- | --- |
| `tests/fixtures/search_answer_capture_observation.py` (new) | `580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880` |
| `tests/integration/search/test_search_status_answer_shells.py` | `748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff` |
| `tests/fixtures/search_answer_receipt_capture_fault_probe.py` | `76aa987940b9161a88606e4995e05e09f24b76f79af02a926aa8a704306457d2` |

Beforeimages used: `.superpowers/sdd/answer-direct-capture-before/test_search_status_answer_shells.py` (`79164d73008a9effb946caa39e60608e6bbc9e6eac2f6f78dd5452cbfc8e94b2`) and `search_answer_receipt_capture_fault_probe.py` (`37d97e3e3364265002975275364f1dd77db03ee197cb0124ce9982da2233c031`). New observer was absent before the successful patch.

## Exact delta

1. Moved the four contiguous observer functions from answer-shell into the new fixture module: `_observed_answer_fixture`, `_retain_answer_capture_error`, `_observe_answer_capture`, `_check_answer_capture`. Preserved function bodies and ordering, except the wrapper now requires `orchestrators` and forwards it instead of constructing the receipt-specific lambda. New module imports only contextlib, pytest, native types and the accepted `search_answer_path.answer_fixture`; it has no direct integration-module import.
2. Answer-shell imports the wrapper and error retainer, removes no-longer-needed `AsyncUnitOfWorkFactory` and `answer_fixture` imports, and passes the exact original `lambda f: _ReceiptFactory(f, "answer")` from `_case`. Its default-unprepared behavior, context choice, entire counted-drain block and every test body are unchanged.
3. Existing fault probe's `shells` alias now resolves to the new observer module. Its two existing uses therefore still read/patch the actual wrapper global. No fault seam implementation, native error/custody assertion, scenario, child behavior or oracle changed.

Read-only full diff and complete new-module inspection confirmed the bounded extraction. The first patch attempt failed validation atomically; a read-only check confirmed unchanged old hashes and absent new file before the corrected patch was applied. No partial edit from that attempt remained.

## Protected unchanged guards

| Path | SHA-256 after extraction |
| --- | --- |
| `tests/fixtures/search_answer_path.py` | `28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754` |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| `tests/integration/search/test_search_receipts.py` | `348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25` |
| `tests/integration/search/test_search_answer_receipt_capture_faults.py` | `11b98882a50969b931763676ea2dd2aa4329d5555873296af86e2200bf7f8315` |
| `tests/integration/search/test_search_status_answer_path.py` | `88f6f089faaf922d44730a71a291782e5229b9702d2bf389e8b0fd57433d93ab` |
| `tests/integration/search/test_search_status_answer_components.py` | `50acf7e950059475ecb3932feedcd95c836baab118614ca9fc92494b59965e07` |

## Handoff boundary

No source concern identified from this mechanical extraction. ROOT should rerun the existing exception4/non-close receipt8/accepted capture7 refactor gates and independent review against these frozen hashes. Runtime is not claimed. ROOT mechanical formatting may refresh hashes independently.

The full direct-caller stage remains unreleased. Its exact nine-entry native outcome/error-order/state table and representative qualification → freeze/review gate are separate planning work; nothing in this extraction changes the Gate B/D dependency or authorizes a success-or-error acceptance branch, cleanup proof, reset, or caller activation.
