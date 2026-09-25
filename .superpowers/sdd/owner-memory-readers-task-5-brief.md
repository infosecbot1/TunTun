# Owner memory readers Task 5 brief

Read the full docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md and
Global Constraints in its companion plan (first50 lines), not unrelated tasks.
Prerequisite: Task4 public interface. Own source:
apps/core/src/tuntun_core/bootstrap/owner_read_views.py and owner_mutations.py in
the same directory. Own tests: tests/unit/api/test_owner_read_composition.py,
tests/integration/storage/test_owner_read_runtime.py and new
tests/integration/storage/test_owner_memory_read_runtime.py. Other files are read-only.
Write report to .superpowers/sdd/owner-memory-readers-task-5-report.md. Final combined
verification following this task excerpt belongs to root, not this worker's scope.

Root source check for the prepared RED test: its current SQL observer groups
action_proposals wildcard reads with memory/proposal content. Before full runtime
acceptance, distinguish the existing authenticated direct-delete envelope reload
(ActionProposalService.reload_validated_in_uow -> SqlActionProposalRepository.lock,
which selects action_proposals) from forbidden memory_records/memory_proposals
content_json or wildcard body selection. Do not weaken detection of those memory
body reads; include a real pending direct-delete route case so the allowed envelope
path is exercised. The prepared test/report remain frozen during Task3 ownership.

Root source check for future authentication negatives: distinguish authenticated
reader failures (503 owner_read_unavailable) from the existing auth boundary.
owner_context rejects invalid/revoked proof/session authority with401; its nonce
is published only after initial current-context validation. A rejected initial
request therefore need not return dpop-nonce. The final route current-context
check also retains its existing401 owner_session_rejected behavior. Do not change
production auth responses to fit the tests. The prepared _SignedSession.get helper
currently requires a nonce on every response; extend the helper deliberately for
initial-auth rejection cases, preserving strict nonce assertions for verified
requests and post-verification errors. Each negative still first proves a positive
real list/detail in the same fixture; assert no body SQL when auth fails before
the reader, and distinguish final-route revocation from reader-phase failure.

## Task 5: Bind existing runtime and accept actual production-session routes

Root-approved source correction and additional ownership:
read .superpowers/sdd/owner-memory-route-boundary-fix-brief.md. Task5 additionally
owns api/owner_reads.py and tests/integration/api/test_owner_app_composition.py for
memory-only exact DTO reconstruction and its defensive regression tests. Do not
change global model validation, other routes, schema, request422 or auth401 behavior.

**Consumes:** Task 4 exact reader constructor/methods; existing `ActionMemoryRuntime.memory_queries` and `.action_proposals`; production `auth.sessions`. **Produces:** actual `OwnerReadPorts.memory_reader`/`.memory_list_reader` on the existing owner runtime. Approval-list stays unavailable.

- [ ] Add composition red tests in `test_owner_read_composition.py`: exact required `memory_queries: LocalMemoryQueryService` and `action_proposals: ActionProposalService` keyword arguments; constructor validation rejects missing/wrong types; both memory ports share one reader; factory receives identity-equal original runtime dependencies and existing `auth.sessions`; all five auth slots still share the real `ProductionOwnerPasskeyAuthService`. Update existing explicit composition fixture arguments and the synthetic `ActionMemoryRuntime` object's `memory_queries` field; do not construct a runtime fallback. Spies may test constructor wiring, but cannot stand in for successful read acceptance.

- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py -q`; expect missing dependency/port-binding assertions.

- [ ] Add constructor imports/required arguments and exact type checks in `bootstrap/owner_read_views.py`; instantiate one reader and bind its methods. In `bootstrap/owner_mutations.py`, pass `memory_queries=action_memory.memory_queries` and `action_proposals=action_memory.action_proposals` into the existing `build_owner_read_ports` call. No constructor reads private fields from the query service; no new consent/commitment/auth service is constructed.

  Binding content:

  ```python
  memories = SqlOwnerMemoryReader(
      household_id=household_id, async_uow_factory=async_uow_factory,
      clock=clock, keys=keys, authority=service,
      memory_queries=memory_queries, action_proposals=action_proposals,
  )
  # Existing OwnerReadPorts constructor fields:
  memory_reader=memories.memory,
  memory_list_reader=memories.memories,
  ```

- [ ] Update existing `test_owner_read_runtime.py` unsupported-read expectations: remove the two memory entries and change count from 14 to 12, while retaining approval-list/unrelated unavailable checks. Add real shared reader/runtime dependency identity assertions by constructor observation or test inspection; private-field access is never production dependency acquisition.

- [ ] Add `test_owner_memory_read_runtime.py` using `_owner_memory_runtime`, `_prepare`, `_verify` from `test_owner_memory_mutations.py` and the actual ASGI/P256 login/loopback proof pattern in `test_owner_read_runtime.py`. Prepare, sign with ephemeral P256, and execute the child decision to produce the record before reads. Exercise actual production owner session authority through `create_owner_app`/`httpx.ASGITransport`; no sockets. Obtain a handle from that authenticated list response and use it unchanged for detail in the same session. Direct reader tokens minted under another session must fail.

- [ ] Assert actual list returns only opaque metadata, actual exact detail returns complete writer-approved child body, and non-guardian permitted metadata is opaque where required. Cover malformed/tampered/cross-session/wrong-scope/stale-version/unknown/deleted handles, corrupted authority/source exceptions, and malformed successful DTO substitutions: all route behavior matches existing exact-result validation and `503 owner_read_unavailable` without existence/body leakage. Confirm route-level fresh owner-context check still executes after reader phases. Test real session/credential revocation and owner generation change, including changes at route's final check.

- [ ] Observe zero memory/proposal body SQL for runtime list/opaque/denied paths and rollback/no session refresh for read UoWs. Login/proof and writer setup may legitimately write; keep read-phase observation separate so authentication ceremonies are not mistaken for reader mutations. Assert original query/consent/commitment/runtime object identity is preserved; prove current authority with successful writer-produced data, not a permanently unavailable adapter.

- [ ] Run `.venv/bin/pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py -q`; expect pass, preserving actual P256 writer/grant/replay coverage. Report this as in-process current-owner memory list/detail acceptance only.

## Final verification and root handoff

- [ ] Run the combined focused suites once after integration, avoiding repeated broad runs without a new failure:

  ```sh
  .venv/bin/pytest tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_profile_cursor.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/memory/test_child_memory_consent_revocation.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/storage/test_async_transactions.py tests/integration/data_lifecycle/test_memory_export_projection.py tests/integration/data_lifecycle/test_profile_export_authority_gate.py tests/integration/data_lifecycle/test_profile_export_source_bounds.py -q
  ```

- [ ] Run focused static/format checks on all owned files; every new test file must be included in Ruff. Existing repository-wide unrelated failures remain documented baseline evidence, never edited under this slice.

  ```sh
  .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py
  .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py tests/unit/identity/test_consent.py tests/unit/identity/test_consent_current_assessment.py tests/unit/api/test_owner_memory_tokens.py tests/unit/api/test_owner_read_composition.py tests/integration/memory/test_child_memory_projection.py tests/integration/memory/test_owner_memory_projection.py tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_owner_memory_views.py tests/integration/storage/test_owner_memory_read_races.py tests/integration/storage/test_owner_memory_read_runtime.py tests/integration/storage/test_owner_read_runtime.py
  .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py apps/core/src/tuntun_core/services/identity/consent.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_tokens.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/bootstrap/owner_mutations.py
  ```

- [ ] Review source with `rg` for private canonical-reader access, owner-side consent lookups, writes/commits, hidden/raw wire IDs, body conversion fallbacks, duplicate auth service construction, fixed scan caps, count saturation, and new request sort/schema fields. Inspect query projections directly; regex scans supplement, not replace, SQL execution evidence.
- [ ] Root reviews per-task diffs and the spec coverage below, then records actual command results and any preserved baseline failures. No Git writes or release/deployment. No task is complete while its permitted BODY path always falls back to opaque/unavailable, its paging has speculative continuation, or its temporal guard omits nonmatching candidates.

## Plan self-review: source and spec coverage

| Required property | Implementation/test location |
|---|---|
| Existing consent authority; new authenticated negative assessment; legacy error ordering | Task 1 consent implementation and dedicated assessment tests |
| Child-before-policy, historical child binding, owner relation, retained browser expiry | Task 1 real writer projection matrix and export regressions |
| Strict immutable decisions/context validation and after-await revalidation | Tasks 1–4 boundary tests |
| Four separated keys/purposes; exact token encodings and every actual filter field | Task 2 token tests; fixed order, no request sort |
| Actor-versus-target pending semantics, true versions, future boundaries, 64/65 | Task 3 authenticated direct-action and SQL tests |
| Opaque list, exact complete seven-kind detail, truthful summary fields | Task 4 matrix/conversion tests |
| Fresh session, full final fingerprints, denied/nonmatching/lookahead transitions | Task 4 detail/list race suite |
| SQL body non-access and rollback, unchanged worker restrictions | Tasks 1, 3, 4, 5 real SQL/transaction tests |
| Shared production dependencies, P256 session, writer-produced child records, uniform routes | Task 5 actual runtime/ASGI acceptance |
| Current-only scope and child-writer dependency, no installs/Git/listeners | Global constraints and final handoff |

Source checks completed during planning: `MemoryFilter` has exactly the ten non-cursor fields listed in Task 2 and no sort; `MemoryListView.items` contains `OpaqueAdminMemoryView`; detail variants are `opaque_admin` and `authorized_body`; `StagedActionProposal.validated.draft` carries `MemoryActionDraft.expected_version`; SQL memory proposals carry `expected_memory_version`; the existing fabricated authorization test needs updating because `may_read_body` becomes derived; the runtime unsupported tuple currently includes both memory ports and totals 14. The existing `.venv/bin/python`, pytest, Ruff, and mypy executables are present. No implementation or test execution occurred during plan preparation.
