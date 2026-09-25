# Search Status repository read foundation — implementation brief

2026-09-23. Implement the genuine installation/read portion of accepted Task 3.
This is a staged part of the same repository and final delivery, not an alternate
endpoint or a permanent unavailable mode. Private ownership, all CAS/source
writers, removal/recovery, Gate B and owner integration remain required before
production activation or full Task 3 acceptance.

## Required inputs and current facts

Read accepted `search-status-task3-repository-blueprint.md` sections 2–6, the
selection/state-invariant paragraphs of section 10, and
`search-status-task3-design-acceptance.md`. The complete blueprint governs later
writer integration but this task does not implement its mutation methods.
Read the actual migration `0023_search_status_lifecycle.py`; its sole revision is
`0023_search_status_lifecycle`, not the blueprint's historical proposed name.
Read the complete prepared `test_search_status_persistence.py`, including its
coverage-supplement report. Use current source over historical line numbers.

The authentic synchronous source verifiers now exist in services/search/receipts.py:

```
verify_search_accounting_in_uow(uow, *, reservation_id, household_id, turn_id,
                                route, budget_evidence, now)
verify_persisted_search_receipt_in_uow(uow, *, route, budget_evidence, now)
```

Read their exact result/error contract in
`search-status-accounting-verifier-implementation-report.md` and actual source.
Root has freshly verified 1029 affected tests plus Ruff/format/mypy; independent
source review is running. Those source files are frozen and not yours to change.
Report a necessary interface correction to root rather than modifying them.

## Ownership and authority

Worktree:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Create ONLY production file:
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`.
Modify ONLY test:
`tests/integration/search/test_search_status_persistence.py`.
Own before-images, scoped patch, hashes and report with prefix
`.superpowers/sdd/search-status-repository-read-foundation-`.
All writes use apply_patch; capture exact test before-image before edits.

No migration, existing verifier, private bridge/handoff, budget/writer,
bootstrap, API/UI or dependency edits. No Git writes, staging/commit/PR,
worktree creation, installs, uv run, external access, listeners, browser,
SSH/VPN/Reachy/providers/native capture/installed data/credentials/commissioning.
No child agents. Preserve unrelated dirty work.

Runtime is allowed ONLY after explicit root handoff. Then use existing .venv
and private synthetic SQLCipher fixtures, one process at a time. Report live
handles and terminal outcomes; re-poll the same handle after observation timeout.
Root and all other agents remain source-only while you own this lane.

## Exact deliverable

Implement in this file:

```
LegacySearchRouteKey
SearchStatusEvidence
SearchStatusSourceUnavailable
SearchStatusWriteConflict
SqlSearchStatusRepository(*, budget_evidence, clock)
SqlSearchStatusRepository.install_legacy_index_in_uow(uow) -> None
SqlSearchStatusRepository.select_in_uow(uow, *, household_id) -> SearchStatusEvidence | None
```

Use all exact evidence fields/closed reasons and null discrimination in blueprint
section 3; no financial amounts, content, commitments, mutable rows or private
capabilities in evidence. Exact non-nil UUIDs, exact bounded ints/bools, canonical
UTC times and closed phases. Reuse actual SearchOperationKey/phase contract.
The synchronous source boundary validates all returned primitives/relations;
constructors alone do not establish source authenticity.

Do not create fake start/transition/bind methods, permissive ownership placeholders,
or generic callbacks representing future authority. Those methods will be added
to this same repository with real private permits in the following integration.
Do not activate installation from production startup before all real writers and
owners are instrumented. In tests, the caller owns the installation barrier and
one original UoW/commit, using authentic pre-upgrade source construction.

## Installer requirements

- Exact schema/version/writer-protocol/baseline marker; missing marker is damage.
  Incomplete must have NULL counts and no committed partial index/current or
  allocated watermark. No clearing or resuming partial committed installation.
- One caller transaction; never commit/rollback/open another UoW from repository.
  Route and receipt streams independently use 256-row binary keyset pages,
  initial cursor '', advance to last fully processed key, no OFFSET/unbounded
  fetchall. The GLOB prefixes include malformed suffixes.
- Exact canonical full key and bounded canonical payload: route 65,536 bytes,
  receipt 32,768 bytes. Validate every candidate, including alias/miskeyed/orphan
  records, rather than filtering corruption before counting.
- Exhaust routes, verify real accounting in the same UoW, insert legacy index
  at original route-issued time/revision 0 with NULL operation/phase/validation.
  Do not attach a receipt during this route pass: the independent receipt pass
  authenticates and attaches each actual receipt to its exact indexed route.
- Exhaust receipts independently, verify complete route/accounting/receipt
  binding through real source functions. Reject unsupported controlled/multipass
  forms explicitly. Orphan/duplicate/mismatched receipt aborts the installation.
- Reverse bounded index scan reopens each exact source and receipt relationship.
  Exact bidirectional source/index agreement, not just equal counts. Fresh
  installation must contain no new operation annotation.
- Complete marker/counts only after both streams and reverse verification.
  Every tentative row rolls back on interruption. Do not swallow actual injected
  SQL write failures; caller-owned rollback remains testable.
- Existing complete marker triggers validation only: no source/index repair,
  sequence reset or legacy relabeling. Validate existing new annotations and
  current pointers according to their shape/source contracts. Installation
  counts are historical installation counts, NOT mutable lifetime totals; do
  not reject legitimate later removals merely because current counts differ.

## Read selection requirements

- Exact non-nil household input, complete coverage, trusted clock sampled once.
  Content-free typed translation of source errors; never catch failures as None.
- Validate household watermark/current-pointer agreement, int64 bounds, exact
  UUID BLOBs/times/state and current/index agreement. A missing pointer target
  or conflicting copy fails even when a different route might otherwise win.
- Greatest new admission sequence outranks all legacy issue times. Collapse a
  current+retained-index copy only when exact key/revision/phase/validation/source
  pointers agree. Retained/current sequences cannot exceed the watermark.
- With no new candidate, choose legacy greatest canonical issued_at then UUID
  bytes. Never use updated_at, receipt time or settlement order.
- Reopen selected exact real route/reservation/call/ledger/receipt sources using
  the existing verifiers. Check selected turn's exact receipt key against the
  index pointer even when the pointer is NULL: an unexpected receipt is damage,
  not permission for read-time index installation or first bind.
- No older receipt may be attached to a newer no-receipt operation. Evidence
  uses source-defined times; receipt occurrence equals verified settlement time.
  Legacy phase/validation/admission fields stay NULL. Current new evidence has
  real admission/transition times; retained new route-only evidence has neither.
- Validate the closed state/source combinations in blueprint section 10.3.
  Genuine pending active data is not treated as zero-cost terminal completion.
  Gate B-dependent terminal source cannot be guessed from a phase/disposition;
  missing approved proof remains typed unavailable/pending. Audit ID/time stay
  NULL under the current enforced-null schema.
- Return None only for proven empty coverage/pointers/index for this household.
  Retained empty watermark is allowed and never reset. No writes, repairs,
  commits, provider calls, audit generation, process publication or full-history
  scan from select. Startup installer owns exhaustive scans.

## TDD, marshalling and evidence

- [ ] Capture exact prepared test before-image (currently SHA256
  0f1c4bd8b50c5949cc2474291b3c0a4471555fcce42e5c78ad61da9f1fddea5a).
- [ ] Initially missing import is only a prerequisite failure. Stage a minimal
  callable closed boundary and run the genuine empty/known-receipt source cases
  to demonstrate behavioral RED before implementing installation/selection.
- [ ] Preserve every existing semantic assertion. Prepared fixtures may contain
  never-executed mistakes: diagnose concrete failure and make narrow corrections,
  do not weaken outcomes, source authenticity, paging or rollback assertions.
- [ ] Async run_sync passes the actual sync UoW to callback but restricts RESULT
  transport. It detaches eligible dataclasses and rejects custom __post_init__.
  SearchOperationKey has __post_init__. If observed in this suite, fix the test
  adapter at `_select`: validate exact dataclass/frozen/value shapes inside the
  worker, return explicit primitive tuples, then reconstruct validated evidence
  outside run_sync. Preserve all original equality/source assertions. Do NOT
  weaken UoW/facade, modify SearchOperationKey or return unsafe object handles.
- [ ] Run all 21 currently prepared cases. They use genuine pre-upgrade reserve,
  route, provider finish, settlement and receipt producers, including 257-page
  sources and injected write failures. No fabricated positive financial rows.
- [ ] Add targeted cases needed for exact primitive/source/error validation and
  pure read behavior. New-operation positive integration requires forthcoming
  actual permit/CAS/source writers: record that remaining evidence obligation,
  do not fabricate new happy-path SQL rows and claim producer proof. Implement
  the specified new-state read/validation logic, not a permanent unavailable
  shortcut; later actual writer tests must exercise it before Task 3 acceptance.
- [ ] Final command:
  `.venv/bin/pytest -q tests/integration/search/test_search_status_persistence.py --tb=short`
  plus affected verifier/receipt/route persistence regression, Ruff check/format
  for two owned files, source-aware mypy for the new production module.
- [ ] Self-review all requirements, freeze exact dirty-before/final test delta
  and new source, hashes and report; explicitly return sole runtime to root.

Report `.superpowers/sdd/search-status-repository-read-foundation-implementation-report.md`.
Include commands, real RED/GREEN/fixture failures, terminal handles, exact owned
files/hashes/delta, complete-marker behavior, boundedness, marshalling treatment,
new-operation coverage limitations and next integration requirements. Return
DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT/BLOCKED concisely. No whole Task 3, home or
Phase 1 completion claim; full commissioned objective remains intact.
