# Increment A real workflow producer shells — source-only test preparation

2026-09-23. Read this first; it is the complete bounded preparation task.
Work only in this existing isolated worktree. Route implementation is frozen
under independent review; its author remains SOLE Python/SQL runtime owner.

## Scope and ownership

Prepare NEW tests/integration/search/test_search_status_workflow_shell.py plus
.superpowers/sdd/search-status-workflow-shell-preparation-report.md and uniquely
named review patch/hash artifacts. No existing source, test, helper or other
artifact edits. Use apply_patch. No Python, SQL, import, collection, lint/type,
test runtime, child agents, network/install/native/real credential/device activity.
Retain a clear module docstring and __test__ = False; this is NOT import safety.
All source-counted cases are UNEXECUTED until root exact-hash handoff.

This disjoint preparation complements existing held graph16 and start-replay36:
those test graph identity and core read protocol, not actual workflow producer
shells. Do not import either held draft or duplicate their entire matrices.

## Controlling interfaces and reads

Read .superpowers/sdd/search-status-workflow-validation-root-adjudication.md,
search-status-route-workflow-gate-order.md, and preparation report sections2-4/7-8
fully. Read source-writer-interface-report.md section3 and private bridge contract
sections2-4 for same-original semantics. Inspect actual workflow constructor,
decide/_decide and real handoff/bridge/native UoW/source repository methods.
Read existing budget/route shell tests and tests/fixtures/search_status_owned.py
for genuinely owned scratch recipes, but do not copy abbreviated test shells
into expectations of production behavior. The real workflow needs required
uow_factory/status/status_repository; private storage _uow_factory and
_status_repository are root-adopted. Those constructor additions are not yet
implemented; missing APIs are prerequisites, not behavioral RED results.

Adopted shell signatures:
_start_status(self, record, *, ownership: SearchStatusStartPermit) -> None
_enter_decision(self, record) -> None
_read_committed_start(self, record, *, ownership: SearchStatusStartPermit) -> None
All use the real ControlledSearchWorkflow instance and real current handoff/record,
its exact actual bridge, original AsyncUnitOfWorkFactory and status repository.
No object.__new__ workflow, fake permit/owner/UoW/outcome/ack/candidate, positive
seeded status SQL, swapped instance shell or direct repository substitute.
Unrelated decision-only ports may be genuine existing synthetic fixture ports;
no fake terminal/no_web/cleanup success or provider settlement may supply authority.
If a fixture cannot construct these dependencies honestly, report the missing
prerequisite; do not fabricate it.

## Required bounded matrix

1. Actual begin -> workflow _start_status original commit/full exit/ack ->
   _enter_decision independent original commit/full exit/ack produces actual
   started then deciding rows/cursor. Callbacks return None; key does not cross
   worker result boundary. Verify exact original admission/time and one allocation.
2. Exercise real ControlledSearchWorkflow.decide entry ordering through genuine
   start/decision to actual authority-provider.prepare. A bounded observing wrapper
   may call the real producer and record events; no fabricated successful outcome.
   Use deliberate authority failure/raise only after observing both acknowledged
   states; test storage failure does NOT enter authority nor become a no_web result.
   Preserve genuine failed-close behavior; missing full lifecycle proof is not
   replaced by fake successful cleanup. Avoid normal successful finish which needs D.
3. Each write shell: failure before worker, genuine source/CAS failure, cancellation
   after candidate creation before commit (actual rollback), and lost delivery
   after actual commit. Real original outcome/exit + actual bridge cursor are proof;
   callback return/exception type/flags alone are not. Cancellation remains primary.
4. Same-original/same-task partial entry after actual BEGIN with real one-shot
   native cleanup failure; prove later real aclose recovery before primary delivery.
   Entry failure before any bind is unclaimed, never affirmative rollback.
   Partial exit and secondary cleanup/ack failures preserve primary opaquely;
   hostile exception repr/str/add_note must not replace it.
5. Read shell uses genuine committed start and actual verify_started_in_uow in
   read-only original, before/after actual owner lookups, no bind/claim/ack/write.
   Actual read failure, cancellation, partial entry/exit and owner closure during
   read/full exit reject/preserve primary; no mutation or repair. Later valid
   same-operation revision alone must not require last ack = start or SQL refresh.
6. No cross-task record possession grants write/read authority. Rollback can only
   resume same immutable token via real status_retry before escaping public boundary;
   no automatic decide retry or new token/input. Unknown/incomplete remains fenced.

Select compact parametrized cases rather than exhaustive duplicates of native
or bridge tests. Every positive uses real production shell and original; failures
use bounded restored barriers/wrappers around actual operations. No orphan tasks,
unbounded await, private active-task swaps, fabricated cleanup plans or success.
Follow actual existing SQLCipher private fixture and teardown; no installed DB.
If close stays honestly pending, record it and use existing real lifetime-only
teardown; teardown cannot establish durable success.

## Deliverable and report

Complete source draft plus full source-only report: exact source-counted cases,
fixture/proof provenance, API prerequisites and limitations, filenames/hashes,
no-runtime statement. Freeze new-file full-context delta + hash manifest without
changing current route-owned files. Return concise status and artifact paths.
All standing Git stage/commit/merge/push/PR/newworktree/cleanup/processdiscovery/
PIDkill/install/download/sync/external/SSH/VPN/Reachy/installed/Keychain/realcredential
and major-policy holds persist. No GateB/dependency/installed-read decision.
