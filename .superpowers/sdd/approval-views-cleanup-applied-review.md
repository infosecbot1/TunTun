# Applied cleanup failure/cancellation review

**SPEC ACCEPT; QUALITY ACCEPT. No blocking applied-source findings.** Scope is
the three cleanup wrapper cases only. Native execution and complete fixture
teardown remain separate gates; no native result is claimed here.

Confirmed current views `dc4914c9…` and frozen `cleanup-before.py` `ee697c28…`.
Read the complete applied diff and independently compared both entire source
texts using JavaScript. Prefix/suffix outside the complete decorated target are
identical after normalizing only the trailing blank-line separator. The applied
target exactly equals accepted proposal `9bd25842…` except its formatter-only
join of the conditional expression's `else`/`and` lines. No import, neighboring
definition or shared helper change was hidden in application. Support and
custody hashes remain their accepted `17f33038…` and `329785fb…` pins.

The original injection/patch prefix is literally identical (1,392 characters):
ordered rollback/exit/cancel cases, both entered markers, original error text,
same-task cancellation rescue and exact diagnostic note remain. Rollback still
fails before the reader's explicit async rollback, with genuine context exit
delegating its independent synchronous rollback/close path; exit failure still
follows genuine exit. Cancel still makes one argument-free request and releases
the gate immediately. Normal nonpropagating completion observation precedes
single settlement; the helper does not manufacture the expected outcome.

The applied reader reducer includes the accepted correction: only an operation
RuntimeError with the exact sole gate-message argument is expected in the
rollback/exit branches. Wrong args/message, including a misleading matching
note, remain unexpected O ahead of S; C keeps precedence. Expected operation
errors cannot hide controller or settlement failure. This narrow classifier is
not falsely described as equivalent to pytest's note-aware regex: the original
final matcher remains unchanged, and actual error identity is asserted.

The cancel-only acquisition probe is separately tracked and created after the
reader outcome/release checks. It allocates/closes its own `owner_original` on
its own task and proves rolled-back/exit-complete/terminal-release state. Its
unchanged two-second `wait_for` targets the registered probe. Reader and probe
each release before one settlement, capture results only when done, and use
separate C/O/S slots/reducers; the probe has no expected-error exemption. The
entered wait remains two seconds and the outer canonical helper is unchanged.
No gather, `_finish_pending_tasks`, foreign original close, direct engine/DB
access or timeout expansion was added.

Read `verify-cleanup.py` and saved static evidence: RED `c2a0f0` rejects the old
fixture; initial `93548c` passes exact AST/Ruff checks but requests only the
condition-line join and blank line; GREEN `8dc8d3`, exit 0, reports exact proposal,
unchanged neighbors, successful Ruff checks and already-formatted source pinned
to `dc4914c9…`. The verifier checks original wrappers/decorators/error assertions/
cancel call, both two-second waits, probe rollback body and owned wrapper,
tracked/settled/canonical call counts, forbidden operations and other top-level
AST nodes. These are inspected ROOT-run results, not checks rerun by this reviewer.

Read the independent whole-exercise model review `7f417242…` and preserved
amended-run artifact `2c8dce80…`: revised model `0718f0d5…`, unchanged proposal
`9bd25842…`, terminal `e2b61e` exit 0 and 39 reported cases, including the amended
S-identity/C-note retention assertions. Its synthetic UoW/reader/proof seams,
injected faults, no outer-canonical coverage and no native cleanup proof remain
explicit limits. This applied review does not replace that model review or
convert the model into production/fixture-teardown evidence.

## Pins

```text
dc4914c94a345024617778d6c6b10cbad21b310c01877592dd622cf28d53cc97  tests/integration/storage/test_owner_approval_views.py
ee697c28598768d7895392f995a81a2505595b914204c7d8a1b5b04a3bcaadf6  /private/tmp/tuntun-views-concurrency.dzudZp/cleanup-before.py
9bd25842649c3703f4f2e62b399e2a3c4c3eff71dd00525900f8df639f8e6388  .superpowers/sdd/approval-views-cleanup-failure-cancellation-proposal.md
4157fde3941eecd58cc55e57aabf3bdc4277098231d0834005177c81b336a274  .superpowers/sdd/approval-views-cleanup-applied.diff
b16d98ade4303be8e67f46ae948b8600cde8f254122fe1cc4cc3060d0f492333  .superpowers/sdd/approval-views-cleanup-static.json
add1ec6f52627018b4f6638daf0703fe0edb2d23011e5676493b78d2982e6991  /private/tmp/tuntun-views-concurrency.dzudZp/verify-cleanup.py
7f41724251088cc72622869a681556093eccf22b7b809722152273c019a4d400  .superpowers/sdd/approval-views-cleanup-model-review.md
2c8dce80de02f4db2329e26f2bb543aa44f7dce68f663086327ede625b58624c  .superpowers/sdd/approval-views-cleanup-model39-retention.json
0718f0d5b877b4e11322350944611da1621ef83cd1a1b19f666dc167b752b8ce  /private/tmp/tuntun-views-concurrency.dzudZp/model-cleanup.py
```

Only shell/JavaScript source, artifact, text and hash reads plus this Markdown
write. No source edit, Python/import/static/model/native/test/Git/network/
installed execution; no broader concurrency or home-protocol acceptance.

## Separate native evidence and current-pin audit

**PASS for the saved seven-selector run and its 103-file manifest.** This
supersedes the earlier native-pending statement only for this bounded selection.
The pre-addendum applied-review SHA-256 was
`cc537f00393d48928aacdc5ca4c4198fc2a496cfd87efddd1a7b8f805fd21b10`.

Read the complete `approval-views-cleanup-native7.json`: session `97311`, progress
`9052de` (seven dots), then actual terminal `d7bfef`, exit 0, **7 passed, 2
warnings in 7.86 s**. Progress was not mistaken for terminal/teardown evidence.
The seven explicit unique selectors are the rollback/exit/cancel cleanup cases
plus four previously accepted revocation/composition controls. Those repeated
controls are not four additional unique cases in a cumulative count. No full
module, combined historical suite or home-play result follows from this batch.

The saved record pins views `dc4914c9…`; its command uses the existing 180-second
child wait and exceptional group-kill/10-second reap fallback, private `cleanup7` basetemp,
and no bytecode/cache writes. Its 512-MiB available-space preflight is not a hard
scratch quota. The two warnings remain the known LangChain `allowed_objects`
pending deprecation and already-imported `tests.owner_lockout_support` pytest
assertion-rewrite warning.

Independently parsed the complete final manifest and freshly rehashed every
listed current file: **103 matches, zero missing/drift** at audit time. Both
before/after key sets contain the same 103 paths. Their only delta is views
`ee697c28… → dc4914c9…`; all other 102 entries are identical, matching the
manifest's stated delta. ROOT was notified immediately after this check that
the source freeze was no longer needed for this audit. This is point-in-time
source evidence, not a guarantee about later edits.

```text
f93f4c7d6e743cc7f8067093d288f0532f3a2f965a18dcf933125c2f1e68019c  .superpowers/sdd/approval-views-cleanup-native7.json
2d8fc68f1fc37e364d7c9e44d40c69f36b3661066262cfd4fe4fe7c520b39518  .superpowers/sdd/approval-views-cleanup-final103.json
```

This addendum used only shell reads, SHA-256 checks, JavaScript artifact parsing
and Markdown editing; no Python/import/static/model/native/test/Git/network/
installed execution and no application-source change.
