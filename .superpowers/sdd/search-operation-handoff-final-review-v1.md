# Controlled search operation handoff — connected final review v1

2026-09-21. Reviewed the final-v2 increment against the complete design and plan,
including Global Constraints, using the requesting-code-review reviewer rubric.
Base and HEAD are `f779ee813929fdcf142d4adc681d2704c83f3a09`; this is an
uncommitted increment against the captured 417-path dirty baseline. The scope is
the 11 frozen files and the actual dependencies needed to assess their connected
behavior, not a re-review or blanket approval of the earlier dirty work.

## Verdict

**Spec: Approved. Quality: Approved. Connected source/offline acceptance: Approved.**
No actionable Critical, Important, or Minor finding remains in this increment.
The implementation preserves the admitted operation through preparation,
reservation, exact-plan cross-task handoff, answer work, and required cleanup.
Successful ownership ends before the actual session finalizer; failed cleanup
remains unhealthy proof. The reviewed evidence supports these bounded claims.
This verdict requests no Git action and makes no deployment or full Phase1 claim.

## Strengths and connected reasoning

- **Admission and producing work:** `apps/core/src/tuntun_core/services/search/workflow.py:810`
  begins ownership before preparation, outside downgrade catches. Its checks at
  lines 835, 887, 955 and 972 fence subsequent stages and publication.
  `apps/core/src/tuntun_core/services/search/operation_handoff.py:114` requires the
  exact SessionAdmission type, matching turn and context session, then the real
  active TurnBinding. Prepared authority and issued routes are bound back to that
  admission at `workflow.py:840` and `:899`. Constructor tracking is mandatory.

- **Exact handoff and bounded retention:** `operation_handoff.py:141` stores the
  identical returned plan, suspends the body and signals quiescence synchronously.
  `:149` rejects copied, stale, foreign, consumed or closing plans before
  resumption; current binding/admission must still agree. `:169` finishes and
  clears the plan, lease, signal and shared-cleanup references. The one terminal
  record rejects same-binding duplicate decisions and admits replacement only
  after the old body ends. Existing lease methods at
  `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:77` and `:83`
  support the same-task linear and distinct-task LangGraph ownership change.

- **Producer versus cleanup ownership:** `operation_handoff.py:180` suspends and
  signals the producer before joining shared cleanup. `:224` installs its closing
  fence and shared record before startup. `:306` performs an early route attempt
  only while production remains active, joins the real signal, adopts the body
  without new-work admission, then attempts final route/citation cleanup and any
  added scope. There is no retained enclosing engine/caller as a synthetic child.
  Narrow and wide requests retain separate first reasons, and scope additions
  during an await are reconsidered before synchronous terminal publication.

- **Failure and factory behavior:** `operation_handoff.py:250` captures cleanup
  BaseException in a benign result; `:45` and `:264` observe base-Future terminal
  state and preserve the first waiter cancellation through repeated cancellation.
  The startup gate permits eager/custom factories without starting effects before
  owner publication. Rejected creation cancels the gate and closes only an
  unstarted wrapper. Failed/prestart startup publishes one fallback driver,
  waits for producer quiescence, settles in finally and preserves failed coverage.
  Owner/fallback self-join rejects. Error aggregation uses base `add_note`.
  Tracker failure is sticky (`operation_lifetime.py:385`), so terminal failed
  cleanup cannot be mistaken for healthy drain.

- **Terminal metadata cleanup:** `operation_handoff.py:192` keeps completed and
  retired closes directly awaited, with both lifecycle attempts and local
  turn/reason arguments. No terminal metadata task/cache or lease revival is
  introduced. The same-facade replacement witness at
  `tests/integration/search/test_search_operation_handoff.py:437` verifies that an
  old direct close cannot mutate the new admitted pending record. Success remains
  citation-inspectable; wide citation cleanup retains existing manager semantics
  at `workflow.py:515`.

- **Production and engines:** `apps/core/src/tuntun_core/bootstrap/container.py:2691`
  resolves the captured real SessionManager's active admission synchronously;
  `:2845` passes the exact core tracker. Runtime type validation makes the typing
  cast no optional tracking escape. The production witness at
  `tests/integration/api/test_guest_bootstrap.py:1383` checks identity and rejects
  unavailable/wrong-turn calls before forbidden leaves. The predicate at
  `apps/core/src/tuntun_core/workflows/langgraph_adapter.py:214` includes a started
  decision only while branch is None, preserving completed no-web/offline behavior.
  Actual nodes at `workflows/nodes.py:188`, linear cleanup at
  `workflows/conversation.py:481`, and ContractConversationWorkflow at
  `workflows/contract_workflow.py:95` and `:139` agree with this ownership model.
  `build_workflow` still routes finalization to the supplied real manager without
  widening its interface. The real two-engine matrix proves body-before-session
  finish, actual citation inspection, cancellation at four stages, and repeated
  waiter cancellation while independent real cleanup is held. Ports.finish is
  not used as a replacement coordinator/session barrier.

- **SQL causality:** `tests/integration/search/test_search_operation_budget_drain.py:182`
  gates the actual synchronous commit for the recorded web_search request/attempt.
  Its observation at `:68` spans actual BudgetGuard/UoW exit; `:216` asserts exact
  durable binding, released/finished state, no provider/ledger/route result and
  idempotent reconciliation. The wrapper case at `:282` is correctly identified
  as an existing composition control; the unregistered direct case at `:349`
  prevents that wrapper from masking missing pre-reserve coverage. The connected
  sources agree: BudgetGuard commits inside its UoW (`services/budget/guard.py:248`),
  AsyncUnitOfWork joins its worker despite cancellation
  (`adapters/sqlcipher/async_unit_of_work.py:147` and `:390`), and coordinator drain
  precedes reconciliation (`services/sessions/turn_coordinator.py:716`). The
  route scan at `services/search/route_authorization.py:553` cannot discover a
  reservation committed before any route exists. No outbox-worker completion or
  second reconciler is inferred from route-close return.

## Issues

### Critical

None found.

### Important

None found. The earlier enlarged fixture deadline is corrected in both new
engine/SQL fixtures; their coordinator constructions use the unchanged 1.0-second
default. Independent test wait bounds are not coordinator policy extensions.

### Minor

No new actionable finding. The following evidence limitations remain explicit:

- Historical per-edge RED is absent for some detailed defensive controls, as
  Task1's report states. The amended plan accepts that process exception without
  removing a behavior or claiming an unobserved RED run. The original genuine
  constructor/body and startup-fallback RED stages remain recorded. This is an
  acceptable disclosed process disposition, not additional runtime proof.
- The final gate is not warning-free: root reports the same two baseline
  LangChain/pytest warnings; strict mypy retains its existing unused-config note.
- The deadline-fix report's original XML hash was stale after its second run.
  Its appended chronology identifies the current XML correctly. The fresh root
  v2 result supersedes it for connected acceptance; no conclusion relies on the
  stale hash.

## Independent verification and limits

Read the complete selected spec/plan; the final-v2 incremental packet and current
new-source/test content; Task1–3 reports; deadline-fix report including its appended
clarification; Task1 review v1, Task2/Task3 reviews v2; and root verification.
Selected outside-increment source was inspected for actual lease ownership,
session/coordinator finalization, engine call paths, two-pass citation/receipt
termination, route cleanup, and real budget/UoW cancellation ordering. Prior
review assertions were evaluated against that source and the tests, not treated
as proof by themselves.

Read-only audit command `e88800` completed with exit 0 and independently established:

- All 11 final-v2 manifest SHA256 values match current files.
- 415 of 417 baseline paths remain byte-identical. Only the assigned container
  and guest-bootstrap overlaps differ. Exactly the nine assigned new changed
  paths account for the 426 total; HEAD is unchanged and the index is empty.
- Final v2 JUnit has 647 cases, zero failures/errors/skips, and retains all 366
  exact baseline and all 166 exact deadline-fix `(classname, name)` multiset
  members. Its SHA256 is
  `5ae07a2d36282a4e9b015c2abe2cf48b9d7acb10c65d6fac065541aeabdc6d21`.
  JUnit records 13.266 seconds; root's terminal summary reports 13.55 seconds.
- Current fix XML SHA256 is
  `cad107e0cd903583badd50d36a6b91f13a062b46f25ced8b4a4ba5d2fc0cbf30`.
  The unchanged collection-time `uuid4()` at
  `tests/security/search/test_citation_inspection_api.py:119` explains the reported
  single v1/v2 incidental case-ID variation; exact baseline/fix containment above
  requires no normalization.

No suites or static checks were rerun: no concrete unanswered source doubt
required another diagnostic. Root's fresh 647-pass execution and successful
nine-file Ruff/format, four-source strict mypy and full diffcheck are reported
execution evidence; this review independently inspected artifacts/hashes, not a
second execution. Synthetic tracker(None), provider/reasoner/HEAD leaves and
private temporary SQLCipher fixtures establish source/offline ownership behavior
only. Native admission/reopening, live provider transport, global worker/outbox
privacy, enrollment, home readiness and full Phase1 remain outside this verdict.

## Process status

All reviewer tool/command processes are terminal; no reviewer shell process
remains running. No test, gate, worker or cleanup owner was started by this review. Two
initial read-only discovery commands returned nonzero for missing lookup paths;
the required artifacts/dependencies were subsequently read from their actual
paths. No diagnostic test was run. Only this review artifact was written via
apply_patch. No source/test edits, Git/index/branch mutations, installs, network,
listeners, hardware, provider calls, credentials or installed database access
occurred. Root may close the verified increment's documentation checkboxes and
record this bounded acceptance; the broader goal remains open.
