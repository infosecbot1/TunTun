# Receipt completion design — root adjudication

2026-09-23. Adopted small internal design, not implementation/runtime release.
Full Phase 1 remains active; no major pending policy is adopted here.

## Exact adopted design

`docs/superpowers/specs/2026-09-23-search-receipt-completion-design.md`
SHA-256 `ecda7a5f0ca5590f30472cdfa78610451d41334919d072d983c5bfe1ae68f0e9`.
Its opening awaiting-review status is superseded by this separate adjudication;
the exact reviewed document remains unchanged.

Root read the complete 275-line source map e774a3/dcbfe1, verified identity
100254, and independently inspected repository starts/transitions/receipt CAS/
source proofs d92e8f/279f28/21dad5/4ef354/9cfa97/145429, actual handoff/workflow
c1aa91/45792d/f17813, bridge claims/ack/retry/generations
207aa7/fd2657/1b7f85/6e5f16/37c02e, and real native entry/commit/rollback/exit
a5aecf. Accepted blueprint sections 4/6/10 and bridge section 5 were reread;
the initially truncated closed event table was fully reread d1dd69.

Root self-review: complete design readbacks f32545/096df8; no placeholder matches
b2c51d. It covers both receipt outcomes, normal finish and actual live close,
atomic source-backed completion, true same-household replacement, native fault
semantics and all nine source-map test families. No public schema/DTO change.

Independent source/design review by receipt_financial_drift_preparation returned
C0/I0/M0 at that exact hash. It verified relevant current production hashes and
full contract alignment. Its earlier source-map/fixture-guidance authorship is
disclosed; it does not independently approve those artifacts or eventual tests.
bridge_receipt_caller_review independently investigated exact consumer placement
and claim/finish race handling; its specific recommendations informed the design.
Neither reviewer ran code or accepted production readiness.

## Decisions

- Required same native factory and repository go to the existing handoff.
  `_write_receipt_close` and `_write_receipt_completion` are phase-specific
  lexical methods, not injected arbitrary SQL callbacks or a second owner.
- Keep separate body-failure and finish/completion boundaries. A non-null lease
  after finish raises does not prove reusable body authority.
- Introduce only the narrow private `_CleanupCloseSuperseded` claim signal;
  generic PermissionError plus concurrent generation change cannot be swallowed.
  Pre-bind supersession has separate original rollback/exit proof. Bound
  supersession requires exact original rollback/full exit/ack. No cleanup retry
  of the old permit, no automatic finish retry or lost-delivery replay.
- Preserve a private current cleanup bit, not a new index/public field. Prove
  A's exact receipt terminal/completion before B deletes only A's current row,
  retains all history/accounting, and CASes the old pointer/watermark.
- Existing non-receipt/Gate B, ordinary unsent removal, consent parking,
  historical/direct owner, startup and identified-subject work remains required.

The user delegated small design changes without approvals. These choices
implement existing accepted producer contracts and do not need a new user
approval. No major design authorization is inferred. No Git commit is authorized.

## Execution boundary

Use writing-plans next for exact source/test tasks and mandatory constructor
migrations. No new production/test edit has been released by this adjudication.
The previous answer-path writer explicitly returned all-terminal ownership;
root's fresh5911/dbb623 gate is now terminal334pass, and root statics/typing/
manifest checks passed as recorded in search-status-answer-path-root-verification.md.
No runtime remains live; ownership stays with root pending an explicit release.
The previous30 lifecycle and2 unsent-route failures are outstanding obligations,
not waived by adopting this design or by a narrower fresh verification command.

Constructor inventory must include the inherited _ScriptedCleanup sites1091,
1324,1415,1644 (root read d01ba8), as well as graph test's indirect constructor
table508–518 and missing-required-argument matrix449/532 (root read081caa).
These are additional test wiring sites, not optional production dependencies.

Both source-only constructor/fixture investigations are now complete. Root
preserved their exact inputs in search-receipt-completion-planning-inputs.md,
fully readfc929c, with extra source hashes independently matchedad817e.
That file records all11 constructor/configuration sites, genuine bridge
dependency order, both-outcome/A-to-B fixture requirements and native fault
insertion points. Its narrow local close-event protocol avoids a concrete
adapter import and preserves the real repository's broader event signature.
It is planning input, not a substitute for the writing-plans implementation plan.
