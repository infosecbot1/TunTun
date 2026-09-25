# Global privacy reconciliation design preparation

2026-09-21. DESIGN ONLY. Wrote only the requested spec, plan and this report with
apply_patch. No source/test edits, test execution, Git writes, dependency changes,
network, live providers/hardware, installed database or credential access.

Read brainstorming and writing-plans skills and all five selected design inputs;
validated actual worker, tracker, manager/coordinator, Guard/reconciler, SQL factory,
production builder and fixture/probe interfaces. User/root selected design and
preapproval replace the skills' repeated approval/commit suggestions. The skills
inform documented interfaces, disjoint ownership and RED/GREEN/review gates.

Deliverables:

- `docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md`
- `docs/superpowers/plans/2026-09-21-global-privacy-reconciliation.md`

Six independently reviewable tasks: composition proof; physical transport owners;
all-open accounting; actual worker/fixtures; production/probe wiring; root connected
runtime and SQL lifetime verification. Tasks 2–4 have disjoint files after Task 1.
The test support builds exact native Core owners independently of the worker, so
its focused tests do not depend on Task 5 production-builder migration.

Resolved conflicts: selected required scope keyword supersedes earlier unscoped
budget signatures and ContextVar candidate; independent waits supersede shared-task
wording. Root selected removal of internal prebuilt transport/budget build inputs,
because their required boundary is created inside build; all inrepo callers include
the additional packages/testing privacy_supervisor_probe. Legacy budget claim API
stays intact but cannot provide global proof. No native/public BudgetPort expansion.

Root acceptance of frozen observe_closed prerequisite remains HELD for unexplained
unchanged search cancellation timeout. This prep neither accepts that prerequisite
nor implements/enables global integration nor completes Phase 1. No unresolved
policy choice is intentionally delegated; exact new private interfaces and future
test helpers are proposals, not claims they already exist.

Root sequencing clarification: individual engineering tasks can be authorized
against the frozen independently reviewed proof after its separate test-cleanup
fix freezes. Historical search timing acceptance/risk remains held/open for final
qualification; no retrospective trace is fabricated or required before independent
work. Root self-review corrected factory/UoW read spelling, distinguished component
ACK from physical coordinator stop failure, and scoped SQL checks to reservation
selection callbacks plus postmutation/precommit/postcommit validation under the
existing writer lock. No proxy of every internal Guard query is proposed.

Static self-review checks requirement coverage, contradictory source notes,
interfaces, ownership overlap, no fabricated execution evidence and no Git actions.
Verified ProviderCallRepository.uow_factory, the actual reservation selector
columns and BudgetTurnBindingV1 fields. Baseline instructions allow assigned dirty
source overlaps while preserving all others; root owns the fresh
global-privacy-baseline.sha256 after separate cleanup freeze, without overwriting
the existing 426-path manifest. No baseline was written by this design task.
Read commands finished; no test/diagnostic process or owned live handle was started.
