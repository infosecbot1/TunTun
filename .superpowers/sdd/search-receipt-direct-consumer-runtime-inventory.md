# Additional direct receipt-helper consumers — runtime inventory

ROOT, 2026-09-24. Source-only inventory search-receipt-plumbing-remaining-coverage.md identified fifteen additional direct consumer modules beyond the accepted 398 cases/15 modules. This records actual bounded execution before the borrowed helper append. A passing subset is not whole-module qualification.

| Additional module | Actual coverage/result | Remaining |
| --- | --- | --- |
| unit/budget/test_boundaries.py | Both affected functions: 2 passed | Other unit functions outside this direct-helper smoke |
| search/test_search_budget.py | Affected call-count function: 1 passed | Other module functions |
| search/test_search_durable_subject_routes.py | Complete: 3 passed | None in this module at this checkpoint |
| search/test_search_durable_subject_projections.py | Complete: 12 passed | None in this module at this checkpoint |
| search/test_search_status_route_policy.py | Complete: 16 passed, 5 failed + 5 teardown errors | Four pending status-original lanes; one actual closed-owner/native safety lane |
| search/test_search_route_persistence.py | Complete: 4 passed, 3 failed + 3 teardown errors | Both unsent parameters and in-flight positive cleanup |
| search/test_search_owned_route_entry_faults.py | Complete: 7 passed, 11 failed + 11 teardown errors | Factory/constructor/partial/UNKNOWN and seven destructive-stage cases |
| search/test_search_owned_route_empty_released.py | Complete: 7 failed + 7 teardown errors | Five positive empty/released parameters and two orphan-receipt denial parameters |
| search/test_search_accounting_verification.py | All 18 functions/every parameter in three selections: 2 + 48 + 59 = 109 passed | None in this module at this checkpoint |
| search/test_search_status_receipt_codec.py | All nine functions/every parameter: 79 passed | None in this module at this checkpoint |
| search/test_search_status_receipt_integrity.py | Complete: 12 passed | None in this module at this checkpoint |
| search/test_search_status_receipt_financial_drift.py | Complete: 8 passed | None in this module at this checkpoint |
| search/test_search_status_receipt_shells.py | Complete: 13 passed | None in this module at this checkpoint |
| data_lifecycle/test_profile_search_integrity.py | Complete: 20 passed | None in this module at this checkpoint |
| search/test_search_receipts.py | Before repair complete: 1 passed, 9 failed before subject admission | Receipt-only capture repair in progress; ordinary-close terminal authority still fails after valid capture |

Eight complete additional modules contribute 256 passes. Together with the earlier complete fifteen (398), this is 654 across 23 complete modules. The earlier four selected cases in the three still-partial/failed modules give the historical scoped658 checkpoint. Other passed cases in mixed-result modules are deliberately separate; no aggregate implies whole-project acceptance.

There are 35 unique failing cases across the five fully executed mixed/failed modules above. Teardown errors are not additional test cases. They are separate from the five historical borrowed-native positive-cleanup failures. This is not an exhaustive full-project failure inventory and does not establish that every failure shares a cause.

## Source/evidence

- search-receipt-default-smoke-terminal.json / source manifest
- search-receipt-integrity-financial-terminal.json / source manifest
- search-receipt-codec-terminal.json / source manifest
- search-receipt-shell-profile-terminal.json / source manifest
- search-receipts-downstream-baseline-terminal.json / source manifest
- search-route-cleanup-direct-baseline-terminal.json / source manifest
- search-policy-accounting-compatibility-terminal.json / source manifest
- search-accounting-entry-compatibility-terminal.json / source manifest

All source checks matched their respective pre-run manifests. Existing warnings were reported, not suppressed. Every command used the existing interpreter and bounded synthetic SQLCipher scratch policy, with no dropped parameters. All inventory sessions are terminal.

## Subsequent changes invalidate a blanket current-source claim

ROOT then opted only ordinary receipts into the existing captured answer context. The genuine reopen target passed (aad7a8, 1 passed); both ordinary-close parameters reached actual close and failed search_status_pending_recovery (34214e, 2 failed + 2 teardown errors), retaining real safety refusal and unchanged success/finally assertions. Independent review requires two exceptional-path fixes before adapter acceptance. Raw/diff/report evidence is under search-answer-receipt-capture-* and search-answer-receipt-positive-close-terminal.json.

Borrowed helper append is separately in progress after genuine test-body missing-API RED17f7f7. The prior source checkpoint is historical until final helper/adapter hashes and regression gates are rerun. No production terminal completion, full persisted authentication, Gate B/D design approval, original five-caller activation or full Phase1/home readiness is asserted.
