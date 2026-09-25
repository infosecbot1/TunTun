# Overview Task 2 independent review v1

## Verdict

- Spec: production reader complies with the bounded design; test cleanup requirement needs the small correction M1 below before unconditional Task 2 acceptance.
- Quality: production approved; test-quality approval pending M1. No Critical or Important production findings.
- Bounded increment: suitable to proceed after M1 and root's deferred shared snapshot/reader/consent gate. This is not connected HTTP/assembly acceptance or Phase 1 completion.

## Minor M1 — failure paths must retain deterministic test cleanup

`tests/integration/storage/test_owner_overview_views.py:602–607`: the worker gate raises on timeout before invoking the original synchronous `UnitOfWork.__exit__`. Consequently an overloaded/failing test can leave the SQL connection open and writer ownership retained, even though its outer finally releases the event and joins the completed reader task. A completed task cannot retry that skipped cleanup. Guarantee the real exit executes even when the gate times out, while preserving the timeout failure; keep the synthetic post-cleanup error after actual exit.

Evidence from a narrowly justified unchanged-source check: `unit_of_work.py:138–161,171–181` closes the connection in `_terminate`, called by the real exit; `async_unit_of_work.py:257–260,277–300` deliberately refuses ownership release while that synchronous UoW remains open. Thus this is a concrete cleanup defect in the test wrapper, not a request to weaken production ownership.

Also put owned task creation under its protecting try/finally, as explicitly required by the brief: test lines `420–421`, `557–569`, and `613–614`. The lock-holder case additionally executes monkeypatch setup between creation and the try. Use nullable owned handles and release/cancel/join only actually created tasks. The adjacent creation/try cases have no normal await gap, but do not meet the literal ownership requirement; one bounded cleanup correction can cover all three.

Suggested validation: the focused rollback-cleanup, actual-lock-wait, and actual-worker-exit tests, plus scoped Ruff/format. Do not repeat the already-passed broad suite solely for this review; root owns the final integration gate.

## Reviewed behavior

Read the Task 2 brief, author report, formal Overview design, and exact two-new-file review packet (not a HEAD diff). The reader uses the actual authority twice in one rollback-only UoW, validates independent exact context/household and factory binding, assesses every applicable purpose of every active subject, and rejects corrupt evidence even after attention is established. Retained inactive subjects affect total but not consent assessment. Preparation and consent boundaries, monotonic UTC time, session windows, and unchanged context are checked through full cleanup; final reconstruction is synchronous. No new authority, writes, decryption, route/schema changes, or claim of atomicity through later route/network awaits was found.

Named additional unchanged-source check: `services/identity/consent.py:165–205`, to determine whether calling `ConsentLatestAssessment.__post_init__` already rejects unknown states and incoherent receipts/boundaries. It does; absence of a second explicit six-state membership check in the reader is not a defect. No broad unchanged-source audit was performed; the first attempted consent path was absent and was resolved to this actual file.

The tests use actual metadata authority and signed consent fixtures, cover all six consent states and the complete owner/adult/child applicability matrix, exact context/scope/authority failures, no-write/no-decryption traps, and lock/terminal-auth/rollback/worker-exit timing. The accepted snapshot pending/expired revoked-terminal-claim correction is not reopened here. The changing Task 1 test file was not inspected.

## Evidence and limits

- Author reports behavioral RED at the minimal unimplemented seam, then final reader+consent command: 117 passed, one existing LangGraph pending-deprecation warning (terminal `d28c41`, session `85338`). Earlier integration fixture failures and the non-final intermediate run are explicitly separated in the report.
- Author reports scoped Ruff, format, and two-source strict mypy success; mypy's unused configuration-section note is informational. These are reported evidence, not independently rerun results.
- Reviewed final reported reader hash: `4891501277097912a1bc08bded37945be332a756ccd3c6c572b4555198e5009e`; test hash: `95e97aa61f15f451160ed6b1b26ea062e296439d21190ba20ceee70050a98c54`. Root independently checks final hashes and integration.
- No tests, installs, network/live actions, Git writes, or source/test edits were performed in this review. Only this report was written.
- Cannot yet verify shared three-module integration or Task 3 connected binding/HTTP behavior; both are explicitly outside this completed packet's evidence. No further public-contract or product-policy decision is required by the reviewed Task 2 reader.

## M1 closure — exact v2 corrective packet

Read the appended M1 author report and the complete `owner-overview-read-task-2-review-v2.diff` supplied by root (packet identifier `611e03d5`). M1 is closed. All three owned-task creation sites now execute inside their protecting try/finally, with nullable handles and cleanup restricted to actually created tasks. The worker gate catches signaling/wait failures, calls the original synchronous exit, and re-raises the original gate failure; a secondary cleanup exception is retained as a note. Normal execution invokes real exit once before the synthetic post-cleanup failure. Thus the gate timeout no longer bypasses actual cleanup, without concealing its failure.

Final verdict: **Spec Compliant / Quality Approved** for Task 2. No remaining findings in the bounded reviewed increment. Reader production remains unchanged at `4891501277097912a1bc08bded37945be332a756ccd3c6c572b4555198e5009e`; corrected test hash supplied and verified by root is `f28403cba44e3bbe740a218b7a3b8f7dec3896800f11f9937408bf8f1deda5da`, replacing v1's `95e97aa6…`.

Correction evidence reported by author: focused rollback/lock-wait/worker-exit command completed with 9 passed, 66 deselected, one existing LangGraph warning (session `23314`, terminal `83ebfd`); scoped Ruff and format passed (`02e5ce`, `0f3fc9`). No duplicate tests or additional source checks were necessary for this exact correction review. Root's shared four-module integration gate remains pending Task 1 test freeze; connected Task 3 and installed assembly remain outside this approval. Only this review report was changed.
