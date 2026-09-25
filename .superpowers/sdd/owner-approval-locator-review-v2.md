# Task4B v2 independent corrective review

Spec verdict: **SpecCompliant**. Quality verdict: **QualityApproved**.
I1 and M1 are closed. No new Critical, Important or Minor finding.

Read the complete cumulative v2 packet and appended report against the unchanged brief and v1 findings. Fresh hash check48c4f1 confirms packet `dce8077ec55302fd55fd4019a35ab47d769c3aa2d2590c1a8cdae2e2abffd6d2`, test `d7913082f18df94103ee16591ea6791b307d41cb560561654b237b7baea0f14d`, and unchanged production hashes `c16b2d394ecb7029a42f5f592aa8ecbd10072e45556cf3e58759e3b31c8be9f7` / `79a28a1d8494382c9af3f1ecd72c3dab3ee053a11edf93dc93b50973350f495b`.

## I1 closed — actual resolver-only expiry boundary

Test helper at88–93 owns the real factory UoW and invokes actual resolve_in_uow directly, rolling back in finally. Test464–486 first succeeds before expiry and verifies the authenticated expiry returned. The negative call advances the deterministic clock to the deadline only after awaiting the real profile loader. It no longer invokes mapper, action validator, staging or review; the v1 downstream expired-draft counterexample is eliminated. Existing current admission uses the captured initial instant, while the final new resolver fence reads the advanced clock. No production guard was removed to achieve this specificity, and no fake resolver/authorization was introduced. Closure is based on the inspected direct control flow and positive/negative witness, not a claimed executed production-mutation experiment.

## M1 closed — separate resolution and preparation observations

Test368–408 now watches the exact locator and four approval request/event evidence tables. Real legacy insertion proves locator observation; real SELECT controls exercise every evidence-table filter. After clearing controls, successful actual direct resolution emits no tracked statement. The helper closes/rolls back its owned UoW and event listener removal is protected by finally.

Separate test412–441 retains the no-issue sentinel and absence of locator statements during actual preparation while positively asserting the legitimate action_approval_request_evidence INSERT. It no longer implies that complete preparation is read-only. The appended report accurately separates both claims.

## Regression and evidence limits

The cumulative packet preserves original real-builder approve/reject, legacy, wrong-target-before-body positive controls, scope substitution, current-source/authority denial and malformed-prefix witnesses. Both production files are byte-identical to v1; its positive production assessment remains applicable. No source/import changes, SQL or duplicate tests were performed by this reviewer.

Author final formatted-byte module run68726 reports27 passed/1 inherited warning, with test Ruff/format passing. The unchanged-production full gate previously reported171 passes, including root80964; root strict and scoped lint passed per updated report. Root corrected-module session24003 was live at assignment and is not claimed terminal here. The inherited LangGraph warning remains disclosed. Root final verification/acceptance is separate; this review claims only the bounded Task4B integration, not complete approval GET/history or installed admission.
