# Actual search source writers — executable interface refinement

This is a bounded SOURCE-ONLY design task within already accepted Task 3. Do not repeat the existing writer source map or redesign ownership, audit policy, UoW adapters, public observations or phases.

## Objective

Resolve the concrete still-unspecified method signatures and per-call sequence for mandatory real reservation, route and receipt source/status coupling, so implementation can follow without inventing capability plumbing midway. Return executable pseudocode and a minimal exact file/API change map, not a broad audit.

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Own ONLY `.superpowers/sdd/search-status-source-writer-interface-report.md`. Use apply_patch. No production/tests/other artifacts, no children, no Python/import/pytest/Ruff/mypy/SQL/runtime, no Git writes/cleanup/new worktree, dependencies/install/download/network/browser/listener/SSH/VPN/robot/provider/installed database/credential/commissioning. Root and you are source-only; bridge implementer alone owns runtime.

## Accepted constraints and current inputs

Read accepted `.superpowers/sdd/search-status-task3-repository-blueprint.md` sections 4, 6 and 10; `.superpowers/sdd/search-status-private-bridge-execution-contract.md` sections 2–5; and existing `.superpowers/sdd/search-status-writer-current-source-map.md`. The source map predates accepted original-UoW outcomes and accounting/read repository implementations; do not repeat those superseded gaps.

Current real APIs and source:

- `services/budget/guard.py`: reserve(request) generates reservation_id and trusted time before reserve_locked; it owns its outer UoW, canonical reservation and turn binding writes, pricing evidence and denied/allowed outcomes. Non-search categories must remain unchanged.
- `services/search/consent_budget.py`: SearchBudgetService.reserve_one_call delegates guard.reserve with web_search request; no captured mutation ownership today.
- `services/search/mode_policy.py`: owns reservation and actual route construction/persistence order.
- `services/search/route_authorization.py`: persist_issued_in_uow currently takes actual async outer UoW, runs its own callback and has an early existing-source equality branch.
- `bootstrap/container.py`: _SqlSearchRoutePersistence owns the route original UoW and commit.
- `services/search/receipts.py`: record(draft) opens original UoW, does separate route/settlement/insert awaits, and computes receipt_id deterministically with uuid5; result content is authentic signed source. No status owner today.
- `services/search/two_pass.py` and `workflow.py`: actual deciding/answering/validation owners; real _OperationHandoff is being implemented concurrently. Use its accepted contract, not transient source stubs.

The selected repository constructor for the upcoming mutator implementation is required keyword `status=bridge._worker_facet()` alongside budget_evidence/clock. Facet only exposes claim/require_claim/_record_candidate. The actual handoff provides status_start, status_mutation, status_bind_transaction, status_acknowledge and status_retry. Permits cannot contain mutable handles, record/task/lease/UoW/callbacks, content or money. Loop-side actual owner references need not travel into worker callback/results. There is no new lease, separate owner registry, public issuer, result-boolean proof or whole-conversation join.

For each source transaction: actual body captures one immutable permit/key/revision before relevant await; loop-side actual task binds exact entered original UoW; synchronous real source callback claims before its FIRST source write, persists source and repository bind in the same callback, repository continuation uses require_claim and records candidate; commit AND actual exit precede acknowledgment/publication. A known committed result cannot be replayed as first write because cancellation hid the callback return. Rollback retry preserves token and immutable source inputs. Unknown/incomplete remains fenced. Source insertion and CAS must roll back together.

No optional status=None/enabled/no-op production bypass. No Gate B source invention. Source IDs and method parameters are internal minor design choices, not permission to change accepted invariants. If you identify an actual major policy change, report the exact conflict instead of selecting it.

## Concrete questions to settle

1. **ID birth before permit:** bind_reservation permit needs the actual intended reservation UUID, but guard currently generates it internally. Specify who generates/captures it once and how it reaches guard without minting a new ID on rollback retry or weakening non-search reserve. Route UUID already exists at persistence; receipt UUID is deterministic from route. Do not weaken _SourceIds event shapes to work around orchestration.
2. **Original owner across producer APIs:** choose the smallest concrete typed internal arguments/adapter to let the SAME actual task issue/bind/ack via actual handoff/record while service owns its existing UoW. Compare direct explicit actual-owner arguments versus a narrowly bound loop-side service; recommend one. Avoid a generic callback bus, second ownership state machine or externally forgeable context DTO. Specify exact signatures, constructor injection and import boundaries. Public SearchBudgetContext and contract DTO IDs alone are not authority.
3. **Per-source sequencing:** give pseudocode for reserve (including denial), route persistence (including existing-source verification-only branch), receipt record (single final verification+insert+bind callback and known-commit/cancellation result recovery). Show which exact method calls claim versus require_claim, and where original bind/commit/exit/ack happen. No coroutine inside a sync callback and no loop-affine owner access from worker.
4. **Existing legacy evidence tests:** tests/integration/search/test_search_status_persistence.py genuinely constructs sources on migration0022, then migrates and installs coverage. Actual current guard/routes/receipt store provide its financial authenticity. Determine a minimal honest fixture adaptation once production web-search writes require status ownership. No production legacy-mode/optional bypass, invented financial proof, copied legacy writer implementation or fake accounting verifier. A genuine reusable internal source kernel already needed by production/non-search may be exercised directly by the offline pre-barrier fixture if it is not a test-only production API; explain exactly how this preserves authentic source generation and why no uninstrumented production web-search caller survives mandatory composition. If that cannot be achieved without a scope/design conflict, state it concretely.
5. **Focused TDD release map:** list exact new/changed test paths and a short set of genuine source-state assertions: allowed+denied reservation atomic rollback, stale/queued claim before source writes, route early replay with missing index rejected, receipt stale-before/claimed-before-close order, cancelled-after-commit and rollback, immutable exact replay no resurrection. Do not claim these tests are already prepared or run.

## Output

Report at most ~350 lines with recommended exact interface/sequence, brief alternatives/tradeoffs, concrete source citations and the above fixture resolution. Distinguish accepted existing behavior from proposed internal change. No full repository or lifecycle/restart design. Source-only, unexecuted, not implementation acceptance. Return DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT plus report path and the actionable decisions/concerns in under15 lines.
