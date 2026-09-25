# Receipt completion — ROOT live-proof design adjudication

2026-09-24. Design direction only under the user's delegated minor internal
changes; no Python source or further runtime release. No durable schema,
key/version/legacy/audit policy, one-household restriction, or public API choice.

ROOT fully read currentmapbc00b2be (01275a), proofassessment0a5ec519 (6c8584),
oldmapee11be15 (688af7), full1160-line repository blueprint and729-line bridge
contract plus accepted adjudication. Native spot-checks484865/dd9cea/4c6d32
confirm the actual receipt input is discarded and retirement clears cursor.
Fresh ordinary-close2 REDfc14636d confirms both real completion failures.

## Selected bounded direction for the next implementation plan

1. Keep the required coherent receipt-only chain: genuine normal answer and live
   ordinary close, receipt-preserving close CAS, actual one-shot successful finish,
   same-task completion commit/full-exit/ack, and adjacent same-household A-to-B.
   Existing constructor factory/repository wiring is preserved, not rebuilt.
2. Add a private fixed-size canonical receipt fingerprint with genuine producer
   provenance. Derive it only from the complete receipt the real store rebuilds
   and inserts under its sealed-input/root/settlement checks; bind to the actual
   claimed original and promote only on committed/full-exit acknowledgment.
   Prefer a domain-separated SHA-256 fingerprint rather than retaining excerpts,
   answer, signing root or the full old permit. A caller/SQL-derived hash is not
   authority. Exact owner/process/key/source/phase/revision bindings remain required.
3. Carry that immutable equality witness through actual close/completion. Each
   native writer reopens canonical receipt and all existing subject/route/finance/
   current/index proofs and compares the original fingerprint before any mutation.
   Never refresh from SQL, clear pending UNKNOWN, or weaken actual finish/task/
   cause-generation checks. This is same-process producer equality, not a new
   persisted signature or complete historical authentication claim.
4. Completion acknowledgment may retain one minimized adjacent predecessor proof,
   without old task/UoW/lease/raw input. Genuine next start captures it before slot
   replacement; compare exact A final revision/source/receipt and watermark/pointer,
   retain A route/index/receipt/accounting/subject sidecar, allocate sequence+1.
   Pin same proof through affirmative start rollback; unresolved start stays held.
5. Scope limits are explicit: empty household may start normally. Adjacent A(X)
   to B(X) may replace proved A. A(X)->B(Y)->C(X) cannot reconstruct discarded A
   proof or use B proof for X; C replacement fails closed. Restart/historical rows
   similarly cannot acquire this volatile witness. No unbounded household map,
   single-household assumption, SQL-only fallback or broad product-completion claim.
   This is an incremental live-only capability; general persisted replacement
   remains separate held integration, not quietly declared solved.
6. Keep new lexical close/completion shells private to the existing handoff, with
   workflow awaiting completion in the SAME designated finishing task. No generic
   callback broker, new task/lease, or optional production writer. A post-finish
   failure preserves its primary and pending original; never call failed with no
   lease or convert it to answer success. Exact mechanics require full source plan.
7. No new automatic retry policy for arbitrary native failure. Existing explicit
   same-owner affirmative-rollback capability remains. Finite processing of actual
   new cause generations is part of owned cleanup, with distinct pre-/post-claim
   paths, no token refresh, and no repeat of already successful unchanged scope.
   Unsupported/unresolved work remains pending.
8. Deliberately migrate all three answer/no_sources/bad_citation staging-success
   contracts and their separate validator to positive completion/retirement.
   Preserve unrelated negative domains, default unprepared behavior and real
   capture custody; no blanket optional not-retired check. Ordinary-close2 stays
   positive. Required acceptance also covers real SQL CAS/native fault boundaries,
   actual cause interleavings, wrong/dead finishing owner, source tampering,
   adjacent reuse and interleaved/restart fail-closed boundaries.

## Next gate

Prepare one complete bounded implementation plan with exact path ownership,
private witness lifecycle, native original shell behavior, intentional staging-test
migration, beforeimages and finite positive regression partitions. Independent
review must reconcile this narrow volatile proof with the unchanged wider product
obligations before ROOT releases production edits. Do not call the unchanged73
semantics an oracle for the three intentionally migrated successes; retain its
historical accepted evidence and requalify affected controls on new bytes.

No major approval is inferred. Existing owner-audit-lineage question is still
pending and is not repeated. No installed DB/auth/provider/robot/VPN/network/Git
write/install/deletion. UNKNOWN73 stays accepted; all ROOT runtime terminal.
