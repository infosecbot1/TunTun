# Receipt completion core plan independent source review

2026-09-24. Review of the binding adjudication and all four complete component plans against current source. No production/test edits, imports, runtime, tests, collection, lint, Git, native activity or network were performed. Only this review artifact is owned by this task.

## Disposition

One concrete P2 was reported promptly and ROOT corrected it in the plans during this review. The correction was independently reread and closes that finding. No remaining P1/P2 defect was identified in the reviewed core implementation text. This is **not coherent implementation-plan acceptance or permission to claim completion**: ROOT's independently owned genuine native-fault, cause-interleaving, adjacent/restart/interleaved and CAS test definitions were pending dependencies, not part of the four reviewed plans. Their explicit contracts below still require review and subsequent ROOT-only RED/GREEN evidence.

The bounded live-only design is consistent with the adjudication. It does not solve historical/restart adoption or X→Y→X replacement and must not be represented as general product completion.

## Reviewed identities

Complete plan bytes at the final review checkpoint:

```text
4b094dec81fd0e78c5813c7bc034704e675572d364372331f8a32c3ccce7e169  search-receipt-completion-root-design-adjudication.md
121d994eac5f35e08fa82744544ee29acc536e41878e9fd72038540225b4dc67  search-receipt-completion-witness-plan.md
cbe946378fbcd42c44dfa64831845f1ab27713f5f7f5957e14d1090d86a372f9  search-receipt-completion-native-shells-plan.md
ece48423245053ed19afc2b99706c5c50c49d97402cb6b9e119dc21fbb1434f7  search-receipt-completion-repository-plan.md
c6911ad06816e1f860993b4b98e275cf330a3c83e0c6c7488fe4dd9a33e19d51  search-receipt-completion-answer-migration-plan.md
```

All current implementation target hashes matched their stated beforeimages:

```text
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  services/search/status_writes.py
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c  services/search/receipts.py
14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc  services/search/operation_handoff.py
7103be636da227086f05171251fa655b2ad4fea7940192e65212f630e64a75de  services/search/workflow.py
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  adapters/sqlcipher/search_status_repository.py
a30d7007e054ae498408aa4f833e4f5b3486167d39eeaa54e12607be2507de8a  tests/integration/search/test_search_status_answer_path.py
2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934  tests/fixtures/search_answer_direct_capture_probe.py
348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25  tests/integration/search/test_search_receipts.py
```

Service/adapter paths above are relative to `apps/core/src/tuntun_core/`; all other paths are relative to this worktree. Plans are under `.superpowers/sdd/`.

## P2 resolved: retired-slot pending assertions reject successful completion

Original proposed `_read_completed_answer`, `_check_completed_finish` and ordinary-close terminal assertions called `bridge._pending(slot)` after requiring `slot.retired`. Current `status_writes.py:1307–1309` makes `_current` reject any retired slot; `_pending` calls `_current` unconditionally. Consequently an otherwise correct successful completion would fail the new answer observer/read or ordinary-close test. In the observer this would additionally turn the successful acknowledgment into an apparent completion error.

ROOT removed only those invalid postretirement calls. The final plans retain exact `slot.attempt is None`, `slot.route_removal is None`, cleared start/cursor/finish owner/token, committed acknowledgment and real completion-settlement assertions. The original `_current` rejection and production APIs remain untouched. The sole remaining `_pending(slot)` spelling in the answer plan is the quoted historical inverse validator, where the original slot was nonretired. Independently verified on shell `cbe94637` and answer `c6911ad0`; **closed**.

The newly explicit `selected.operation_key is not None` assertion in the answer read is consistent with real admission-sequence evidence. The shell's `cleanup.setup_error is None` guards before cause persistence preserve the failed-setup path rather than promoting it into successful completion.

## Exact source and interface assessment

- Producer origin: current `ControlledSearchReceiptStore.record.write` claims the actual permit, rejects prior receipt existence, rebuilds from the sealed input and actual route/settlement, inserts the canonical receipt and binds the repository candidate. The proposed sole staging hook follows those real operations and hashes the returned canonical bytes. It does not accept a SQL read or a prepared expected receipt as producer authority. Its 32,768-byte bound matches `_RECEIPT_MAX_BYTES`.
- Bridge lifecycle: the added witness fields do not alter `_Cursor`/`_Candidate` positional layouts used by route removal. The witness accessor reuses actual claimed-original validation and exact live cursor/permit/owner/process/session/source bindings. `_ack` promotes only inside the existing committed and full-exit branch; later close/completion acknowledgment checks the old cursor before advancing it. Rollback clears the attempt's staged proof, later rollback preserves the previously promoted proof, and unresolved outcomes retain the attempt/original. Completion captures the final completed cursor before retirement clears live state.
- Adjacent proof: genuine `_begin` pins only the immediately preceding matching-household proof, then consumes the old slot's copy. The same immutable start retains that proof across affirmative rollback. Different-household begin discards it, and a new bridge has none. The retained witness contains UUIDs, source IDs, phase/revisions and a fixed-size digest, not a raw receipt, original, lease or task. A's nonce is not incorrectly compared to B's nonce.
- Repository APIs: current `transition_in_uow` already claims before the proposed close splice. `_write_receipt_progress` correctly requires that existing claim instead of claiming twice; the new standalone completion entry claims once. `SearchStatusEvidence.receipt_occurred_at`, route `session_id`, and authenticated subject binding `process_epoch` exist with the expected meanings. Current index has no cleanup column; the plan correctly changes cleanup only in current and revision in both copies.
- Proof before mutation: `_household` checks pointer/current/index agreement and subject ownership; `_prove` reopens route, financial and receipt sources. The added proof then requires original session/process, complete source equality, canonical receipt metadata and a constant-time comparison to the genuine fingerprint. Neither receipt-progress CAS is attempted before those checks. Both rows are rechecked after the writes before candidate publication. Existing rowcount enforcement remains authoritative.
- Replacement: A's current key/revision/phase/receipt/source proof, completed cursor, exact watermark and admission timing are checked before deletion. Existing operation/turn uniqueness and retained-index proofs remain. Only A's current summary is deleted; B's authenticated sidecar/current and the exact old-pointer/watermark CAS share the same original. A's retained index, route, receipt, accounting and subject are preserved. SQL-only cleanup cannot unlock replacement when the pinned predecessor is absent.
- Native ownership: the lexical completion shell starts with actual finishing-task ownership and the exact finish return. Binding and acknowledgment use the same existing task checks. Worker callbacks return primitive `None`; witness objects do not cross the native result boundary. The shell attempts real lexical exit and, if still incomplete, real `aclose`, then acknowledgment. Factory/entry failures do not fabricate a bound original. The first actual error remains primary even if commit succeeded and acknowledgment retires the slot.
- Cause races: the unbound supersession branch retains the actual selected attempt and requires its genuine revocation plus newer cause state and unchanged cursor. The bound preclaim branch recognizes only the exact `_CleanupCloseSuperseded` subtype from the authenticated worker classification, followed by genuine rollback/full exit and rolled-back acknowledgment. Postclaim changes are not revoked: the original generation can commit, then the loop selects the new generation from the advanced cursor. Other native errors remain errors. Causes and scope keys are finite; duplicate reasons do not generate repeated writes. No await separates final finish readiness from actual lease finish.
- Resource and error behavior: the proposed cleanup keeps `close_owned_turn`, route-before-citation ordering, producer quiescence and existing finite scope bookkeeping. Citation release is still attempted after route/close failure. Applied scopes are added only after success, and new same-scope causes are persisted without manufacturing another resource scope. Postfinish errors do not call `failed` on a missing lease. Fault-reporting errors are attached without replacing the original primary.

These conclusions are source reasoning, not runtime proof of any interleaving or native boundary.

## Test migration and remaining acceptance dependencies

The answer migration is deliberate and bounded: only captured answer/no_sources/bad_citation successes become real completion/retirement; their separate validator observes one finish/body finish/writer/bind/ack, before/after SQL revisions 6→7, retained source tables, settlement and native release. Original negative bodies retain mandatory nonretirement and held-cleanup checks. The default unprepared branch remains byte-preserved in its own arm. The narrow inverse procedures are adequate to detect unrelated edits; they must actually be executed on review copies by ROOT. Ordinary-close retains source assertions and intentionally changes only terminal cursor expectations to retired slot plus SQL revision 8.

The complete witness module has six test functions and 15 parameterized cases (two decisions): producer promotion/minimization, real receipt rollback/retry, two retained-custody child scenarios, six receipt-integrity cases, wrong finishing task, and completion rollback/same-owner retry. Existing bridge-only candidate probes remain mechanics tests; their unchanged-SQL assertions cannot establish durable completion or reuse.

The following contracts are still **uncovered by complete reviewed executable definitions in these four plans**, even where their prose requires them. ROOT is drafting their independent plan; this list is a dependency hold, not a claim ROOT omitted them permanently:

1. Genuine same-graph A(X)→B(X) start with retained A rows and independent B subject, exact same-start rollback reuse, UNKNOWN B pin/custody, A(X)→B(Y)→C(X) denial, and fresh-bridge/restart/historical denial. Random-household fixtures cannot substitute for adjacency.
2. Both lexical shells' real factory/entry/bind/worker/run_sync/commit/exit/aclose/ack failures, including cancellation before claim and after commit, actual primary/secondary identity, incomplete original recovery by the actual owner, and no test-finalizer recovery mistaken for production behavior.
3. Actual cause arrival before binding, after binding but before claim, after claim, and during route/citation awaits; duplicate causes and new causes within an already-applied scope. Assert exact committed generations/revisions and resource call counts.
4. Real current/index CAS rowcount failures, failure after the first successful CAS, replacement delete/sidecar/current/pointer failure and atomic rollback, tampering before close and replacement, and retained subject/session/time/pointer/watermark mismatches. Completion HMAC tests alone do not cover these boundaries.
5. Genuine completion pending/UNKNOWN/incomplete exit blocking successor B, plus dead finishing owner and unsuccessful finish. The existing dead-owner mechanics selector helps establish ownership but does not alone prove real repository completion and next-admission refusal.

Stage meaningful RED tests before relevant source changes; absent fields/methods may establish initial missing-behavior RED, but environmental/import/setup failures are not acceptance evidence. Preserve UNKNOWN73 historical bytes and qualify only the intentionally changed current semantics with explicit selector identities. Do not broaden the selected live-only policy while resolving tests.

## Handoff

Core source design has no outstanding identified P1/P2 at the hashes above. The initially reported P2 is closed. Full coherent plan acceptance remains held until ROOT's complementary genuine test plan is reviewed; implementation correctness remains unproven until ROOT-only runtime qualification and independent final-source review. No native or product completion is claimed here.

### Explicit test-only staging gate

**Approved for ROOT to stage the proposed 15-case witness test module and obtain the bounded expected RED on unchanged production source. No production implementation is released by this verdict.** The refreshed witness plan `121d994e` corrects the contradictory instruction to install production first; the module code itself is unchanged.

I independently checked its existing imports and helper signatures against source, `_DECISIONS` containing exactly two outcomes, the two valid HMAC fault names, real `_record` forwarding, native factory original capture, fixture unwrapping for child setup, and the exact pending-original finalizer error. The child custody assertions match `search_subject_capture` rejecting a retained bound attempt before body/session release and the database finalizer retaining the same error. The fault wrappers operate on actual worker/driver operations; they do not supply candidates, outcomes or successful cleanup. The wrong-task test rejects before opening a new original and then permits the original finishing task to continue. The same-finisher rollback test explicitly uses the real rolled-back acknowledgment and existing retry before reentering completion. No additional concrete P1/P2 test correctness defect was found by static inspection.

ROOT must classify the observed RED by its actual cause and retain the native terminal/custody evidence. This source-only staging approval does not assert test execution, eventual GREEN, coverage of the outstanding native/reuse plan, or permission to begin production edits.
