# Bulk timeout — source diagnosis and conditional boundaries

Scope: source-only diagnosis. ROOT reports focused5 result **3 timeouts / 2 passes**, terminal process `e47c80`, exit1, summary `dfae14` (49.98s), no teardown errors. This report does not independently claim those runtime observations or identify the timed-out operation before ROOT's scalar phase evidence arrives. Current inspected bulk source: `1ada4e4df7a1c19e77d06bc99d10124f22bb971dc6a398efd02b188dbee6044e`.

Read systematic-debugging skill fully; applying evidence-before-fix. No Python/imports/statics/native/source/Git activity; this Markdown is the only write.

## What source establishes

The two stage-one cases use one source SELECT and **one unsigned executemany** for4095/4096 marker0 clones. Their data path is not representative of the other bulk cases.

Cumulative setup calls `_clone_signed_action`1025 times and signs1023 decisions. Each clone rebuilds request metadata, inserts action row, constructs a real signer/sealed request, then inserts evidence. Counting unchanged helper calls gives **6153 SQL executions** in that atomic callback:2050 clone INSERTs +4092 challenge/grant/claim/decision INSERTs +10 irrelevant support INSERTs +1 source SELECT.

Duplicate-page setup clones3710 requests and signs128 decisions, with deterministic128 enrollment results. Its atomic callback performs **7935 SQL executions**:7420 clone INSERTs +512 enrollment/receipt/decision/action-update statements +2 challenge/grant INSERTs +1 source SELECT. These counts identify materially different candidate work, not measured blame.

The reader is another plausible boundary: thousands of rows undergo strict scalar/type/UUID/time reconstruction, signed request/decision authentication in `approval_history_support_selection`, bounded128-ID support SQL, and—cumulative only—full normalization/authentication again in final verification. Duplicate-page intentionally stops at selector/support and still authenticates3839 envelopes. None of these costs can be skipped or replaced in the existing task.

## Interpret the planned diagnostics narrowly

ROOT's planned once-only False+duplicate run with scalar marks before/after setup/read is appropriate. Use monotonic elapsed scalars and phase names only; do not log payloads, SQL row content, keys or models. Marks after `_canonical_sql(..., commit=True)` prove the awaited commit and owned release completed, while a callback-end mark alone does not.

- No after-setup mark: timeout could be callback, commit, or owned exit. A marker at callback end can distinguish callback completion from later commit/release, if the first pass leaves that genuinely unresolved.
- After-setup but no after-read mark: focus later investigation on the real loader/normalizer/authenticator/support/final-verifier/rollback sequence. A before/after reader pair alone does not identify one sub-operation.
- Both setup and first read finish but later phase times out: inspect the cumulative extra-receipt second read or duplicate insert129/second selection independently.
- A callback-end mark appearing after cancellation shows draining progress, not success or a committed setup.

The original10 seconds cover the **whole canonical exercise**, including composition, staging, seed and reads. Thus a timeout during read can reflect accumulated elapsed time rather than a read taking10 seconds itself. Pure synchronous selection/authentication runs between awaits on the event loop; it may delay delivery of the timeout. Do not infer operation duration from total pytest time or timeout location alone.

## Settlement facts

`_canonical_await` waits10 seconds, raises the named timeout, then `_settle_worker` cancels an unfinished worker, waits its separate existing10-second window, requires every worker-owned original terminal, and unregisters the worker. `run_sync` uses `_terminal_call`, which shields/drains the actual executor call and defers cancellation. Cancellation is therefore not an interrupt of native SQL; a timed-out bulk callback may continue before rollback/release.

ROOT's reported absence of teardown errors is relevant release evidence, not proof the callback committed or that a timeout assertion is acceptable. Never overlap a successor native run before actual settlement proof.

## Conditional alternatives; no repair approved here

Only if measurements show **aggregate exercise elapsed** is the issue while each required existing complete transaction/read comfortably fits its unchanged bound, a separately reviewed finite phase schedule could divide at already-completed original boundaries: composition/public staging; entire atomic seed+commit+release; complete original read+rollback+release; then any original second mutation and complete final read. Every worker must settle before the next; retain the same factory, graph, seed values, counts, SQL, signatures and oracles. This is not the currently approved one-exercise implementation and requires ROOT's explicit exact review before any source change.

If the atomic bulk callback or a single required read itself exhausts the cap, dividing around it does not solve that operation. Splitting the seed into chunked commits changes atomic semantics; splitting evidence and support reads across UoWs changes the consistent read boundary. Neither is permitted. Moving signing/verification or setup outside tracked custody, pre-generating fake signed results, bypassing immutable checks, shortening counts, extending deadlines or automatic retries is also outside scope.

Await measured phases before selecting either route. No speculative optimization, new timeout, new native owner or execution request is proposed.

