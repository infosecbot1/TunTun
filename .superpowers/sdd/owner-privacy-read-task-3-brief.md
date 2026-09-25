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


### Task 3: Production accessor, required builder input, fixture repair and connected HTTP

**Files:**

- Modify apps/core/src/tuntun_core/bootstrap/container.py (new baseline after accepted producer).
- Modify apps/core/src/tuntun_core/bootstrap/owner_read_views.py.
- Modify apps/core/src/tuntun_core/bootstrap/owner_mutations.py.
- Create tests/integration/test_owner_privacy_http.py.
- Create tests/owner_privacy_read_support.py for one shared honest disabled structural graph and matching source bundles bound to the caller's exact factory/clock/boundary. Root authorized this test-only extraction to avoid duplicated setup; it does not replace actual production construction in connected HTTP or enabled offline/Reachy evidence.
- Modify tests/unit/api/test_owner_read_composition.py and tests/unit/api/test_owner_profile_composition.py.
- Modify tests/integration/api/test_owner_app_composition.py.
- Modify tests/integration/test_owner_offline_http.py and tests/integration/test_owner_reachy_access_http.py.
- Modify tests/integration/test_owner_provider_budget_http.py.
- Modify tests/integration/storage/test_owner_profile_results.py, tests/integration/storage/test_owner_memory_mutations.py, tests/integration/storage/test_owner_read_runtime.py and tests/integration/storage/test_owner_profile_mutations.py.

**Interfaces:** mandatory privacy_read_sources: OwnerPrivacyReadSources in both
builders; actual ProductionContainer.owner_privacy_read_sources(boundary) accessor;
build_owner_read_ports installs OwnerPrivacyReader.privacy in the existing slot.
Task 3 owns every shared fixture module, including envelope migrations needed by
Task 2's API type change. Coordinate that migration before the full route gate.

- [ ] Add RED showing actual ProductionContainer source feeds an authenticated Privacy GET instead of the current unavailable reader. Build real observed runtime with synthetic SQLCipher and actual production owner auth; use local deterministic ACK adapters already used in tests/integration/privacy/test_runtime_observation_composition.py. Initial startup response must expose real retained initial_closed evidence.
- [ ] Run `.venv/bin/pytest tests/integration/test_owner_privacy_http.py -q` and record current unavailable response as the behavioral RED.
- [ ] Add accessor adjacent to existing owner_offline_read_sources/owner_reachy_access_read_sources:

```python
def owner_privacy_read_sources(self, boundary: OwnerApiBoundaryConfig) -> OwnerPrivacyReadSources:
    return OwnerPrivacyReadSources.from_production(self, boundary)
```

  Use local import if bootstrap cycles require it. Add mandatory parameter/type
  validation to both builders. Check exact Core factory/clock, service factory,
  shared boundary/authority before creating OwnerPrivacyReader; forward the same
  object through owner_mutations and replace privacy_reader=unavailable.
- [ ] Repair every enumerated callsite. Direct build_owner_read_ports: owner_mutations.py, both offline/reachy HTTP fixtures and all calls at unit composition. Mutation builder: provider-budget HTTP, four storage modules and both composition unit modules. Existing object.__new__ spies need _uow_factory and a valid exact structural production/Core/source graph; do not skip factory identity for spies. Production connected tests must use real construction. Disabled fixture runtime is acceptable only where Privacy is intentionally uninstalled, with explicitly bound Core/clock/factory.
- [ ] Update unit/storage inventories that currently enumerate privacy_reader as universally unavailable. Keep disabled-runtime unavailable checks and add installed-reader slot assertions. Update inspect.signature mandatory-source assertions and wrong-source/mismatched boundary/factory tests.
- [ ] Migrate tests/integration/api/test_owner_app_composition.py Reads.privacy from direct DTO to OwnerPrivacyReadResult with explicit async revalidate callback and sync finalizer. Update three bindings and wrong_privacy cases as necessary without changing unrelated branches. Assert route rejects direct PrivacyView, wrong envelope, failed revalidate, async finalizer, extra/subclass/model_construct/nested list corruption; preserve cancellation and ordinary auth 401. Test standalone envelope misuse with real reader in Task 2; route fixture callback tests do not replace that proof.
- [ ] Connected HTTP cases: initial CLOSED incomplete, nine accepted ACKs with startup origin retained, actor-neutral activation origin including edge_keyword, partial ACK and canonical missing list, verified reopen empty registry, disabled source unavailable and enabled source with observation construction failure unavailable; second eligible owner committed during ordinary route auth rejected by final rollback transaction; revoke before ordinary auth returns 401; revoke between ordinary auth and final transaction returns unavailable; native/version/graph change during final exit returns unavailable. Assert exact finite codes and real producer times in serialized JSON.
- [ ] Add final ordering witness: queue a same-factory contender during final cleanup, record cleanup completion, synchronous finalize and contender resumption. Assert finalize sees no active SQL transaction and occurs after cleanup/before queued task resumes. Do not assert rejection of arbitrary external writes after rollback or HTTP atomic delivery.
- [ ] Run `.venv/bin/pytest tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/privacy/test_runtime_observation_composition.py -q`; expect all pass.
- [ ] Run `.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/owner_privacy_read_support.py tests/integration/test_owner_privacy_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_mutations.py`.
- [ ] Submit Task 3 independently for composition/HTTP spec and quality review; report installed application caller still outstanding.


Read full formal design: docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md.
Only the files assigned to this task are writable. Report: .superpowers/sdd/owner-privacy-read-task-3-report.md. No commits. Record commands/output, behavioral RED/GREEN, hashes, terminal handles and concerns.
