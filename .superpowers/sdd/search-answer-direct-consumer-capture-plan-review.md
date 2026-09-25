# Direct answer consumers — independent plan review

## Spec verdict: approve extraction design; revise before full caller release

One actionable release-contract gap remains. No source was changed or runtime executed by this reviewer.

### P2 — Specify nine fixed native-finalization contracts before containment implementation

Plan lines 60–68 correctly distinguish body success from finalization and prohibit accepting success or arbitrary errors. However, lines 66–74 defer each exact finalization expectation until qualification without defining a separate freeze/review release between observation and implementing all nine acceptance paths. The admission baseline proves none of those downstream outcomes. As written, this is sufficient for extraction-only preparation, not an unqualified six-path caller release.

Add a compact nine-entry scenario table (common contracts may be referenced) before releasing child acceptance logic. Each entry must specify:

- The final original-body assertion checkpoint, expected primary type/args where applicable, and whether that primary was already caught by the original body. A finalizer exception cannot stand in for reaching this checkpoint.
- Whether `_request` must have produced a cleanup; exact cleanup owner identity, started/setup-error state, terminal/non-cancelled state, and returned `_Result.error` type/args/identity or explicit absence. Preserve settlement state and identity where native `_wait` has settled it. A task returning `_Result(error)` is not a task raising that error.
- Exact capture finish task identity and native outcome: done/result or done/exception with exact type/args and identity relationship to the escaped fixture error. A source-predicted timeout must be a distinct expected pending contract, not accepted interchangeably with an immediate native exception.
- Ordered error custody: distinguish the original body primary, `_NoResources` error, native manager-finish error, and observer-check error; identify the exact first database-held error that the real finalizer must raise. Require expected body-release/session-finished state, held or removed capture custody, manager/coordinator/tracker state, and setup/operation/local originals without conflating inventories.
- For each positive branch, the actual receipt decision/cursor plus the same pending finish permit/attempt and its genuine original/settlement state after body completion. No added close, fake completion or ordinary-close denial.

These are source-backed distinctions, not hypothetical style concerns: `_OperationHandoff._capture` returns `_Result(error)` while `_wait` settles/raises it (`operation_handoff.py:712–776`); `finish` clears the cleanup handle (`:578–608`); the accepted capture retains/reads a separate finish task before recording its error (`search_subject_capture.py:304–376`); and the extracted observer's finally may then append the cleanup-result error without replacing the escaped primary (`test_search_status_answer_shells.py:61–187`). Thus “the cleanup failed” does not uniquely identify the required error or custody order.

If a native outcome remains genuinely uncertain, explicitly release only the representative, strictly asserted qualification case with a source-predicted contract. ROOT runs it; an unexpected result stops implementation for a revised source-backed contract and independent review. Freeze the resulting scenario table before implementing the remaining cases. Do not add a runtime-selected success/error branch. This clarifies the staged intent already present in the plan rather than authorizing broader exploratory acceptance.

## Quality verdict: extraction/topology sound; same release gap must close

The six-path scope is coherent and bounded. The proposed observation module removes the actual answer-shell → answer-path `_ReceiptFactory` cycle; requiring `orchestrators` preserves each target's own dispatch/validation/receipt/component graph. A standard-library-only launcher with child-only imports and an explicit mapping prevents a reverse target-module import cycle. The existing receipt fault probe uses its `shells` alias only for `_observe_answer_capture`; retargeting that alias to the new implementation module is the correct live-global seam. Re-export patching alone would not qualify extraction, and the plan correctly rejects it.

All nine selectors and branch IDs are enumerated. The planned private helper moves preserve full lexical body assertions, local counters, original monkeypatch scope and captured-context identity; the six default function bodies remain unchanged. Those defaults include real redaction writes and independent session finish, not only constructor tests. The positive receipt three assert actual returned outcomes, persisted receipts and incomplete cleanup/pending finish, not ordinary-close success. The two separate ordinary-close requirements remain unaltered and unaccepted.

The extraction-first exception4/non-close8/default gates are appropriate; all six paths need complete beforeimage review after implementation, including the observer's mechanical move and explicit orchestrator forwarding. Exact original-node and full-module gates remain necessary after representative qualification. No other actionable plan gap or import mismatch found. This report approves neither source activation nor Gate B/D.

## Reviewed evidence

Read the plan/inventory, raw ROOT baseline, both start-reaching caller bodies and related component/default boundaries, accepted answer fixture/observer, existing four-fault observer seam, and native handoff/manager/coordinator lifecycle source. ROOT's saved `8be8ce` output is 9 failed / 6 passed in 10.35s; each failing selector reaches genuine `search_subject_binding_required`, not collection failure. No downstream finalization result is inferred from it.

Independently checked SHA-256 values:

- Plan: `7b7116c6b3c96661b5111f9598de09885923b10bfba3599c50870ea2680e4893`.
- Inventory: `dc542ef424d7ce30840e424fd66e265eec753e710b2f97c648e9a712c734349a`.
- Answer-path source: `88f6f089faaf922d44730a71a291782e5229b9702d2bf389e8b0fd57433d93ab`.
- Answer-components source: `50acf7e950059475ecb3932feedcd95c836baab118614ca9fc92494b59965e07`.

Only this report was written. No runtime, imports, lint/format, Git, network, production/helper/caller edits or installed-state action.
