# Receipt completion owner/producer source review

2026-09-24. Independent source review of ROOT-applied production changes in
`status_writes.py`, `receipts.py`, `operation_handoff.py`, and `workflow.py`.
The reviewer did not author their witness/native-shell implementation plans or
apply their production edits. This review does not independently review the
reviewer's earlier native-test-plan correction.

## Disposition

No concrete P1 or P2 finding identified in these four production diffs and their
relevant native/owner/adapter context. The changes conform to the bounded live-only
receipt completion design at the exact source identities below. No unrelated
changes were found in these four files relative to their saved beforeimages;
the additional differences from the selected plan snippets are formatting.

This is source acceptance for the four-file ownership/producer slice, not a claim
of runtime GREEN, comprehensive repository/test review, whole-product completion,
or release of unsupported persisted/historical replacement. ROOT owns runtime
qualification and the independent repository/test slices.

## Reviewed behavior and source anchors

- Genuine witness origin: `receipts.py:1084–1107` still claims the actual original,
  checks receipt absence, rebuilds under existing signing/route/settlement checks,
  inserts the genuine receipt, and binds its candidate before recording the
  canonical-byte fingerprint. Source search confirms this is the only production
  call site of the worker recording hook. Its `run_sync` result remains primitive
  receipt bytes, not either witness dataclass. The 32,768-byte fingerprint bound
  matches the existing receipt bound.
- Witness authority: `status_writes.py:1749–1882` requires the already-claimed exact
  permit/original transaction, body receipt event/input and existing genuine
  candidate. The immutable proof retains issuer/process/owner/key/turn/original
  session/source/phase/binding revision and a domain-separated fixed-size digest,
  not the receipt input, task, original or lease. Receipt reuse checks the exact
  live start/permit/cursor bindings. This is trusted private production provenance;
  it is not a claim of resistance to arbitrary mutation by trusted in-process code.
- Promotion and clearing: `status_writes.py:1885–1995` stages proof on the attempt
  and promotes only on committed/full-exit acknowledgment of the bound original.
  Affirmative rollback clears the failed staged proof but preserves a previously
  promoted receipt proof. UNKNOWN/incomplete acknowledgment cannot advance cursor,
  mint predecessor or clear the pending original. Completion saves only the
  immutable receipt witness and final cursor, then clears weak finishing owner,
  start/live cursor/live proof/finish permit/acknowledged permit and pending fields.
  The existing native original reports `exit_complete` only after terminal owner,
  lock and result-source release (`async_unit_of_work.py:278–303`); no test-side
  teardown is relied upon for that implication.
- Adjacent-only lifecycle: `status_writes.py:1263–1330` captures the immediately
  preceding matching-household completion proof in the genuine new start permit,
  consumes the old slot proof, and discards it for a different household. The
  unchanged affirmative rollback retry reuses that exact start permit. There is
  no household map or SQL reconstruction path. A predecessor contains no prior
  start permit, so this introduces no unbounded predecessor chain. The repository
  accesses the proof after claim and compares reopened canonical bytes; that
  integration was spot-checked, not substituted for its independent review.
- One-shot finishing task: `operation_handoff.py:878–909` retains its existing
  real lease finish followed immediately by weak finishing-owner sealing, without
  an intervening await. `_complete_receipt` at `:669–755` validates that exact
  finishing owner/permit/unbound attempt before constructing an original. It
  binds, runs, commits, exits/recovers and acknowledges inline in that same task.
  Neither completion call site creates a new owner/task or refinish path.
- Answer separation: `workflow.py:1353–1385` keeps pre-finish body errors on the
  existing `failed` path while handling finish/completion errors separately. It
  returns the answer only after awaited completion; post-finish failures preserve
  their primary even if coverage reporting fails and never call `failed` after
  the lease has been released.
- Lexical native ownership: `operation_handoff.py:494–755` retains each actual
  factory original. Entered originals receive lexical exit; a lost entry return
  or incomplete exit receives actual same-original recovery. Only bound originals
  receive acknowledgment. The first primary survives exit/recovery/ack secondary
  failures, including cancellation delivered after a real commit. An affirmative
  committed ack may retire state while the original delivery error still propagates.
  Factory/native failures have no automatic retry loop.
- Narrow cause supersession: `status_writes.py:1688–1746` classifies only the exact
  authentic revoked, unclaimed cleanup-close attempt with a newer genuine cause
  and unchanged cursor. The handoff separately checks its selected attempt and
  requires actual rollback/full exit (and bound acknowledgment where applicable)
  before returning `superseded`. Native errors are not swallowed merely because a
  new cause exists. Claimed work completes its generation, then a new selection
  starts from the advanced cursor; obsolete permits are not refreshed.
- Owned cleanup: `operation_handoff.py:957–977,1086–1172` preserves owned route
  lifecycle before citation release, existing quiescence/drain/resume, successful
  scope accounting and one actual finish. Receipt generation checks follow the
  relevant successful awaits. Already successful same-scope resources are not
  repeated; only actual finite cause/scope additions create more selections.
  Setup/native persistence failures remain failed/pending rather than being
  converted to successful completion. Nonreceipt terminal completion remains
  unsupported rather than being silently adopted.

## Scope and validation limits

Read-only source operations comprised full four-file unified diffs against saved
beforeimages, selected production-plan sections and adjudication, surrounding
owner/ack/retry/cause/producer code, native terminal-release implementation and
repository proof-consumer call sites. All ten supplied beforeimage identities
were recorded; the six outside this four-file slice were not independently
accepted merely by hashing them. No Python imports, runtime, tests, collection,
lint/format, Git, installed-state access, native operation or production/test edit
was performed by this reviewer. Only this Markdown report was written.

Required ROOT qualification remains genuine witness/native/reuse/answer/ordinary
close GREEN and preserved negative controls. Historical UNKNOWN73 remains its
accepted historical checkpoint, not an unchanged oracle for intentionally
migrated successes. Same-process adjacent proof does not authorize restart,
interleaved-household historical replacement or broad durable authentication.

## Exact reviewed identities

Paths beginning `C/` mean `apps/core/src/tuntun_core/services/search/`.
Beforeimages are under `.superpowers/sdd/receipt-completion-before/`.

```text
# Current production reviewed
8efffa756853261ad38fc628d8b9099f061864b41d6a1bfdc055428b44c7a332  C/status_writes.py
814a82b27333a0cabd1596eb21e123bdf77a2389afcc94a167f23484872f34e3  C/receipts.py
7cd170e1b4fa5ef4391930e197d61bd9776349a83ec0a5b510cff3c6ab5d52e9  C/operation_handoff.py
c2a7087b8db94fde9c2dd07da3f33ca57d5260b65805f731920eacdfdd5590cd  C/workflow.py
# Binding plans/adjudication under .superpowers/sdd/
ca5c518f84b99d758121c2af7cf1a58f5ea5e0c94436e514cb0575294f512885  search-receipt-completion-witness-plan.md
cbe946378fbcd42c44dfa64831845f1ab27713f5f7f5957e14d1090d86a372f9  search-receipt-completion-native-shells-plan.md
4b094dec81fd0e78c5813c7bc034704e675572d364372331f8a32c3ccce7e169  search-receipt-completion-root-design-adjudication.md
# Exact ten saved beforeimages
14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc  operation_handoff.py
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c  receipts.py
2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934  search_answer_direct_capture_probe.py
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  search_status_repository.py
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  status_writes.py
348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25  test_search_receipts.py
a30d7007e054ae498408aa4f833e4f5b3486167d39eeaa54e12607be2507de8a  test_search_status_answer_path.py
3e15c6d597b5acd933a7e81a808283adec45cc89496d68e50fd5d55cdc128c51  test_search_status_receipt_signing.py
a4f1a062fc07d8e140cacbb64b9b789103cd38fefafdcc2a33b2af513b388515  test_search_status_validation_transitions.py
7103be636da227086f05171251fa655b2ad4fea7940192e65212f630e64a75de  workflow.py
```
