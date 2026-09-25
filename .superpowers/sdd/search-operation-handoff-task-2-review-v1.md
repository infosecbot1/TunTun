# Task 2 independent review v1

## Spec Compliance

- ❌ Issues found: the new engine harness enlarges the real coordinator's tracked join deadline to 5 seconds (`tests/integration/search/test_search_operation_engine_handoff.py:152`), whereas the existing default is 1 second (`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:271`). This conflicts with the explicit no-deadline-extension constraint. Root confirmed no test-only exception was approved. The production default itself is unchanged.
- ✅ The production constructor passes the exact shared tracker and captures the existing SessionManager in the requested synchronous resolver (`apps/core/src/tuntun_core/bootstrap/container.py:2691`, `:2845`). The composition witness asserts tracker/admission identity, denies missing/wrong-turn calls through actual decide, and retains the empty secret-read assertion (`tests/integration/api/test_guest_bootstrap.py:1384`, `:1397`, `:1401`, `:1406`).
- ✅ LangGraph ownership is exactly published controlled plan OR started decision with branch None (`apps/core/src/tuntun_core/workflows/langgraph_adapter.py:219`). Its explicit-cancel witness holds prepare independently and requires close plus both callers to stay pending; no-web/offline controls use actual completed branches and assert zero close calls (`tests/integration/search/test_search_operation_engine_handoff.py:313`, `:339`, `:403`, `:440`).
- ✅ Both engine kinds use actual build_workflow, facade, orchestrator, tracker, coordinator, manager, bounded audio, and persistent audio claims (`tests/integration/search/test_search_operation_engine_handoff.py:106`, `:139`, `:194`, `:222`). Success observes real lease finish before actual manager.finish, real citation IDs/marker paths, retained inspection, later dismissal without another lease finish, closed audio, and idle/untracked terminal state (`:239`, `:260`, `:285`, `:288`, `:296`, `:303`).
- ✅ Both engines cover session cancellation in prepare, pending-plan consumption, search, and receipt work, plus repeated wrapper cancellation while independent real route cleanup is held (`tests/integration/search/test_search_operation_engine_handoff.py:360`, `:389`, `:458`, `:490`). Forwarders delegate to originals; pending plans are not fabricated; teardown releases independent gates and gathers owned callers (`:249`, `:352`, `:398`, `:502`).
- ⚠️ Cross-task acceptance remains root-owned: exact constructor type enforcement, private lifecycle admission/lease/fault behavior, direct producer-drain proof, both legacy direct constructors, terminal-close/replacement overlap, real late SQL reservation reconciliation, full baseline preservation, and connected gates are not established by this task diff. The synthetic policy and empty route database in this engine harness deliberately do not prove reservation/consent/transport or outbox-worker drain (`tests/integration/search/test_search_operation_engine_handoff.py:158`, `:167`, `:185`; `.superpowers/sdd/search-operation-handoff-task-2-report.md:134`).

## Strengths

- Production changes are narrowly scoped to dependency injection and the existing private ownership predicate; neither build_workflow's interface nor graph schema is modified (`apps/core/src/tuntun_core/bootstrap/container.py:2691`, `:2845`; `apps/core/src/tuntun_core/workflows/langgraph_adapter.py:219`).
- Success assertions exercise issued citations through the real registry and synthetic pinned HEAD after session completion, then demonstrate dismissal by explicit close (`tests/integration/search/test_search_operation_engine_handoff.py:288`, `:296`, `:303`). This supports the actual user-visible citation lifetime rather than only checking a fake close call.
- Explicit cancellation cannot release its own producer gate, and repeated cancellation cannot bypass held cleanup (`tests/integration/search/test_search_operation_engine_handoff.py:325`, `:341`, `:471`, `:492`). These are useful ownership witnesses through the real public wrapper.

## Issues

### Critical

- None found in the task diff.

### Important

- `tests/integration/search/test_search_operation_engine_handoff.py:152`: remove `tracked_join_timeout=5.0` and use the unchanged coordinator default. The current acceptance matrix grants cleanup five times the normal join budget, so its reported success does not establish the required behavior under the existing deadline. This is a test configuration/spec defect, not a production default regression. Root confirmed this correction should also be applied to the separate SQL witness, followed by its covering selection and connected gate under unchanged defaults. Existing default evidence: `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:271`.

### Minor

- `.superpowers/sdd/search-operation-handoff-task-2-report.md:100`: the reported covering run contains one existing LangChainPendingDeprecationWarning; strict mypy also reports an unused LocalAuthentication config note (`:114`). The requested reviewer rubric treats warning/noise as a finding. Keep these visible in acceptance evidence and separately resolve or narrowly document the existing warning/config maintenance; they are not evidence of a new functional regression or justification for broad suppression.

## Evidence and inspection limits

- Reviewed the complete incremental v1 diff relative to the captured dirty baseline, not a HEAD-only diff. Base and HEAD are reported as `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git commands or writes were performed. Read the brief, report, hashes, selected design, fixture map, root notes, state contract, and superseding terminal-close addendum.
- SHA256 read-only verification matched all four v1 task hashes and both frozen Task1 dependency hashes listed at `.superpowers/sdd/search-operation-handoff-task-2-report.md:122`. No test suites, installs, network, listeners, hardware, providers, credentials, or database operations were run by this reviewer.
- Named outside-diff risk: imported fixture helpers might replace session finalization or perform real external work. Focused helper reads confirmed ports.finish only records media completion (`tests/integration/search/test_search_workflow_branching.py:244`), reasoner/receipt/resolver and HEAD leaves are synthetic (`tests/integration/search/test_two_pass_search.py:140`, `:148`, `:171`; `tests/security/search/test_redirect_gate.py:43`), and completed audio uses a counting synthetic source (`tests/contract/reachy/test_completed_turn_audio.py:31`). Authority and policy helpers intentionally synthesize aligned authority/route inputs (`tests/integration/search/test_controlled_search_workflow_composition.py:136`, `:216`, `:228`).
- Named outside-diff risk: calling the existing builder might still bypass the real wrapper or session owner. Focused inspection of its unchanged body confirmed selection of the actual engine and SessionManager cleanup boundary, passed into ContractConversationWorkflow (`apps/core/src/tuntun_core/bootstrap/container.py:3451`, `:3481`).
- Named outside-diff risk: the explicit timeout override might enlarge the existing deadline. A focused default/use lookup confirmed default 1.0 and that the configured value controls actual tracked joining (`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:271`, `:719`, `:866`).
- Reported RED/GREEN and static outputs are recorded claims, not independently replayed results (`.superpowers/sdd/search-operation-handoff-task-2-report.md:64`, `:100`, `:113`). No additional diagnostic run was necessary to establish the configuration finding. Root is running combined gates and owns the corrected run evidence.

## Assessment

**Task quality: Needs fixes.** The implementation and behavioral witnesses are otherwise appropriately scoped and substantive. Correct the enlarged test deadline and attach covering evidence under the unchanged default before accepting this task; retain the stated cross-task and warning limits.
