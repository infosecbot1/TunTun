# Current-process Owner Privacy GET Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete a truthful, current-process owner Privacy GET with exact production binding, terminal owner/source validation and localized seven-effect diagnostics.

**Architecture:** Project the accepted immutable producer snapshot into the unchanged PrivacyView. Prepare an internal one-shot read result, retain ordinary route authentication, then perform a final rollback-only combined owner/exclusivity check and synchronous source validation after all transaction-exit awaits. ProductionContainer supplies the exact installed graph; the existing admin effect list displays bounded localized explanations.

**Tech Stack:** Existing Python 3.12, FastAPI, Pydantic, native privacy atomic extension, SQLCipher adapters and pytest; existing TypeScript, React, react-intl and Vitest. No dependency changes.

## Global Constraints

- Main-agent design/plan self-review completed; implement only assigned tasks after root dispatch.
- Working directory: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- Use docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md; .superpowers/sdd/owner-privacy-final-auth-design.md supplies checked transaction evidence.
- No new public DTO fields, route, schema, dependency, capability or authentication authority.
- Preserve public generation bounds 0..9_007_199_254_740_991 and all accepted validation rules/order/bounds.
- Healthy exact current source only; telemetry faults mean unavailable, never failed_local_authority or invented inactive.
- updated_at comes from producer observed_at; no GET-time observation fabrication, physical/deadline inference or durable history reconstruction.
- Preserve seven canonical CLOSED rows. P1 acknowledged iff all nine valid winning ACK records share the captured current native token; otherwise unverified. All six absent rows are unverified/controller core.
- All reader SQL is rollback-only. Existing request proof/nonce writes and ordinary route authentication commits remain unchanged.
- Finalization runs after rollback AND async UoW exit, with no further await before exact model reconstruction/return.
- Privacy sources are mandatory and issued by actual ProductionContainer accessor; fixture compatibility never weakens exact graph/factory guards.
- Capture new beforecopies for every assigned file; accepted producer container.py is an explicitly authorized overlap with a new baseline.
- Existing dirty changes belong to the user. apply_patch edits only; no Git writes, installs, network, live service, browser or OS-process actions.
- Each task records behavioral RED, GREEN, self-review and separate specification/compliance and code-quality review gates. No tests are claimed by this draft.
- Task 1 and Task 4 may overlap on disjoint files. After interface review, Task 2 and fixture preparation for Task 3 may overlap, but no test reads an actively edited shared file. Task 3 owns container/builders/all shared fixture modules. Root owns final integration.
- Installed create_owner_app caller assembly remains separate unfinished project work; passing these gates does not declare all Phase 1 complete.

---


### Task 1: Pure projection and exact installed source binding

**Files:**

- Create apps/core/src/tuntun_core/api/owner_privacy_projection.py.
- Create apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py.
- Create tests/unit/privacy/test_owner_privacy_projection.py.
- Create tests/unit/api/test_owner_privacy_sources.py.

**Interfaces:**

```python
def project_owner_privacy(snapshot: PrivacyRuntimeObservation) -> PrivacyView:
    """Strict pure projection; invalid or unhealthy observation raises."""

class OwnerPrivacyReadSources:
    @classmethod
    def from_production(cls, production: ProductionContainer,
                        boundary: OwnerApiBoundaryConfig) -> OwnerPrivacyReadSources:
        """Seal the exact production/core/runtime/native/store graph."""

    def require_binding(self, *, factory: AsyncUnitOfWorkFactory,
                        clock: ClockPort, boundary: OwnerApiBoundaryConfig) -> None:
        """Check exact retained references and reconciliation graph."""

    def snapshot(self) -> PrivacyRuntimeObservation:
        """Return the exact immutable current token or fail unavailable."""

    def revalidate(self, snapshot: PrivacyRuntimeObservation) -> None:
        """Recheck graph, native word/token and store snapshot identity."""
```

- [ ] Write a behavioral RED using real PrivacyAuthorityStore with observation_clock and its actual observations, not an invented DTO fixture. A healthy construction should project degraded_local_blocked, seven rows, all nine missing and startup-incomplete reason. Use existing runtime observation tests for the constructor signature and real operation/request/receipt helper pattern; the public witness is:

```python
view = project_owner_privacy(authority.observations.snapshot())
assert view.state == "degraded_local_blocked"
assert view.missing_acknowledgements == ACK_NAMES
assert tuple(row.effect_id for row in view.privacy_effects) == PRIVACY_EFFECT_IDS
assert view.privacy_effects[0].state == "unverified"
assert view.privacy_effects[0].reason_code == "privacy_initial_closed_ack_incomplete"
assert view.updated_at == authority.observations.snapshot().observed_at
```

- [ ] Run `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py -q`; record the specific missing behavior. An import error alone is not the behavioral RED: introduce only the callable seam first if necessary.
- [ ] Implement exact field/type/chronology validation and projection. Core aggregation is:

```python
missing = tuple(name for name, valid in zip(ACK_NAMES, valid_acks, strict=True) if not valid)
all_requests = all(component is not None and component.requested_at is not None
                   for component in snapshot.components)
stop_at = max(component.requested_at for component in snapshot.components
              if component is not None and component.requested_at is not None) if all_requests else None
ack_at = max(component.acknowledged_at for component in snapshot.components
             if component is not None and component.acknowledged_at is not None) if not missing else None
p1_state = "unverified" if missing else "acknowledged"
```

  Compute valid_acks only after validating canonical slot, exact request type and
  __post_init__, current generation, exact UUID receipt and ordered real stamps.
  Missing evidence is false; contradictory present evidence raises. Select the
  four P1 and six absent codes exactly from the design table. Construct exact DTOs
  with controller core, global A, no physical/deadline, retained updated_at.
- [ ] Add behavior cases: OPEN verified reopen empty registry; startup with 0/8/9 ACKs; activation 0/8/9; missing Reachy vs missing non-Reachy edge flag; all requests but missing ACK retains S/no K; missing request removes S; distinct ordered request/ACK stamps make maxima observable; winning records from different jobs within same token; startup origin retained after recovery ACKs; six independent absence rows. Include actual edge_keyword activation and assert actor-neutral code/copy, never owner attribution. Assert no physically_verified state and unchanged timestamp under repeated projection.
- [ ] Add malformed exact-type/native decode/generation/range/slot/clock/time tests: bool generation, out-of-public-range native observation, invalid UTC, backward A/S/K, missing A/observed_at, unhealthy clock, mismatched origin/closed, wrong component/generation, invalid receipt type. Preserve public DTO generation-zero acceptance in existing DTO tests; native producer constraints stay distinct.
- [ ] Implement opaque source issuance and centralized graph checks. Retain exact production.core/runtime, factory/clock/boundary/native word/store references and validate reconciliation boundary's same-Core graph. Disabled runtime binds the Core but snapshot raises unavailable. Do not attach a fresh observer at GET time.
- [ ] Add sealed read-only properties `boundary: OwnerApiBoundaryConfig` and `privacy_authority: PrivacyAuthorityStore | None`; return retained exact references, rejecting invalid issuer/self identity. These are the composition interface used by Tasks 2 and 3, not replaceable caller data.
- [ ] Test source identity independently: equal-but-different Core/factory over same engine, swapped runtime/word/store/boundary/clock, wrong authority in worker/supervisor/reconciler, invalid issuer/self identity, source revision drift with same native token, reopen/reclose and epoch change. Valid disabled source is accepted at composition but cannot snapshot successfully. Enabled runtime with consistently absent optional observations also composes, preserves unrelated reads and returns Privacy unavailable; inconsistent partial source references fail binding. Never construct a replacement observer.
- [ ] Run `.venv/bin/pytest tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py tests/unit/privacy/test_runtime_observations.py -q`; expect all pass. Run `.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_privacy_projection.py apps/core/src/tuntun_core/bootstrap/owner_privacy_sources.py tests/unit/privacy/test_owner_privacy_projection.py tests/unit/api/test_owner_privacy_sources.py`.
- [ ] Submit Task 1 independently for spec and quality review. Freeze interface names and finite code table before consumers proceed. No Git commit is authorized.


Read full formal design: docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md.
Only the files assigned to this task are writable. Report: .superpowers/sdd/owner-privacy-read-task-1-report.md. No commits. Record commands/output, behavioral RED/GREEN, hashes, terminal handles and concerns.
