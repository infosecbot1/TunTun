## Task 1: Capture authority in the production staging transaction

**Files**

- Create apps/core/migrations/versions/0019_child_memory_proposal_auth.py.
- Create apps/core/src/tuntun_core/services/memory/child_authority.py
  (add minimal package initializer only if needed by the existing layout).
- Modify apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py.
- Modify apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py.
- Modify apps/core/src/tuntun_core/bootstrap/action_memory.py.
- Create tests/integration/memory/test_child_memory_proposal_authority.py.
- Create tests/integration/storage/test_child_memory_proposal_authority_migration.py.
- Create tests/unit/memory/test_child_authority.py for the real keyed envelope's
  complete-draft/context/snapshot integrity contract and purpose/key separation.
- Modify tests/integration/memory/test_sql_memory.py only for affected fixture
  compatibility; preserve its accepted expiry assertions.
- Modify tests/integration/data_lifecycle/test_export_delete.py only to give the
  four affected child read/export cases explicitly named legacy SQL fixture
  setup; preserve adult setup through the public repository.
- Modify tests/integration/identity/test_production_container_wiring.py to
  assert the proposal service receives the real consent/commitment dependencies.
- Modify apps/core/pyproject.toml and Makefile migration inventory/head assertions.
- Modify current-head assertions in tests/unit/test_package_smoke.py,
  tests/security/test_scenario_guard.py,
  tests/security/test_identity_negative_reachability.py,
  tests/integration/deploy/test_core_macos_lifecycle.py,
  tests/integration/storage/test_owner_action_sessions.py,
  tests/integration/storage/test_migrations.py,
  tests/integration/storage/test_durable_face_liveness.py, and
  tests/integration/storage/test_enrolled_face_templates.py.
  Preserve tests specifically exercising 0018 as a historical migration.

**Interfaces**

Consumes existing ConsentService.require_current_in_uow, ProposalContext,
MemoryProposalDraft, AsyncUnitOfWorkProtocol, canonical_mapping_bytes,
PrivateCommitmentService.commit_private, current typed Profile/ConsentReceipt.

Produces strict internal ChildMemoryProposalAuthority with all design fields
and MemoryChildAuthorityCommitments with commit_proposal/require_proposal:

```python
def commit_proposal(
    self, draft: MemoryProposalDraft, context: ProposalContext,
    authority: ChildMemoryProposalAuthority,
) -> Commitment:
    # Canonical payload excludes only the authority commitment itself.
    return self._commitments.commit_private(
        "memory.child.proposal.authority.v1",
        canonical_mapping_bytes({
            "draft": draft.model_dump(mode="json"),
            "context": context.model_dump(mode="json"),
            "authority": authority.model_dump(mode="json", exclude={"commitment"}),
        }),
    )
```

The strict type may separate unsigned fields from the signed envelope so callers
never need a dummy commitment. Keep the same canonical payload and exact public
helper names; no placeholder/sentinel commitment. Comparison validates the exact
key ID/purpose/algorithm and uses constant-time digest equality.

Extend LocalMemoryProposalService constructor with keyword-only configured child
consent authority and MemoryChildAuthorityCommitments. Adult-only construction
may omit them; attempting child staging without either fails closed. Production
build_sqlcipher_action_memory_runtime always supplies both actual instances.

- [ ] **Step 1: Add a focused failing production-path capture test.**

Reuse actual private SQLCipher/identity composition patterns from
tests/integration/memory/test_sql_memory.py and provider receipt fixtures.
The positive test must execute actual AssistantProposalStager, not a fake memory
service or fake mapper. Its essential assertions are:

```python
result = await runtime.proposal_stager.stage(output, context)
proposal_id, = result.memory_proposal_ids
async with factory() as uow:
    rows = await uow.run_sync(read_proposal_authority_rows)
assert len(rows) == 1
assert rows[0].proposal_id == proposal_id
assert rows[0].subject_id == child.id
assert rows[0].child_consent_receipt_id == current_consent.id
assert rows[0].guardian_id == child.guardian_id
assert rows[0].guardian_generation == child.guardian_generation
assert rows[0].subject_authority_generation == child.authority_generation
assert await count_memory_records(factory) == 0
```

Define all helpers locally with real SQL and immutable returned values. Test
helper names above are descriptive test-only names, not new production APIs.
Parameterize K2/N1. Record the pre-implementation failure: absent authority table
or missing persisted proof, not an unrelated fixture/import error.

- [ ] **Step 2: Run RED and implement the table/envelope/staging wiring.**

Run `.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py --tb=short`.
Then add the forward migration and minimal code using this transaction order:

```python
# Inside stage_in_uow; all reads and writes use this exact uow.
profile = await load_active_scoped_profile(uow, draft.household_id, draft.subject_id)
if profile.profile_class in CHILD_PROFILE_CLASSES:
    require_child_draft_scope(draft)
    guardian = await load_current_active_adult_guardian(uow, profile)
    receipt = await self._child_memory_consents.require_current_in_uow(
        uow, profile.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now,
    )
    snapshot = capture_exact_authority(draft, profile, guardian, receipt, now)
    # Existing retry verifies stored HMAC and current authority, without updating it.
    # New nonexpired proposal + signed snapshot are inserted together via run_sync.
```

The helper names in the algorithm are local implementation units, not required
cross-task APIs. Use narrow typed helpers rather than returning DB rows.
Keep original capture time for retries. Validate stored actor/context as well
as draft equality. For replacements, select only target metadata, compare child,
household, live row and exact expected version before staging.

DDL must enforce the design's field invariants and refer to the real proposal,
subject, household and consent rows using compatible existing keys. Reject any
populated-table downgrade before dropping it; test empty downgrade separately.
Use only current typed receipt data from the real consent service.

- [ ] **Step 3: Add negative/idempotency/rollback tests before each guard.**

```python
before = await read_exact_proposal_and_authority(factory, proposal_id)
await replace_current_child_consent_through_identity_service()
with pytest.raises(PermissionError):
    await runtime.proposal_stager.stage(output, context)
assert await read_exact_proposal_and_authority(factory, proposal_id) == before
```

Repeat for guardian generation/ID, child authority generation, guardian active
state, modified draft, missing legacy snapshot, invalid commitment and expired
consent. Add atomic rollback by raising after both inserts within the caller's
UoW, then verify neither row survives. Verify no snapshot/row for expired new
draft. Wrong child audiences/working/delete fail without writes.

Do not rely only on fake consent responses. Unit tamper tests may use strict
data values, but positive capture/retry/race paths retain real HMAC-verified SQL
consent and real production composition. Add a focused worker-boundary assertion
that the envelope read returns immutable data, with no DB-connected value.

- [ ] **Step 4: Close the legacy direct child decision/write paths.**

Write failing child create/replace/delete/decide tests first. Use
child-owned target rows seeded explicitly as legacy fixture data where necessary.
The public APIs must deny before mutation for either child replacement payload
or stored child target. Preserve adult positive paths.

```python
before = await read_legacy_child_row(factory, memory_id)
with pytest.raises(PermissionError):
    await repository.replace(memory_id, before.version, supplied_replacement)
assert await read_legacy_child_row(factory, memory_id) == before
```

Apply the same exact subject-class guard in the existing transaction, before
body changes or proposal status transitions. Add no bypass flag. Do not change
accepted expiry calculations or replacement preservation.

- [ ] **Step 5: Integrate migration packaging and run GREEN.**

Add the new migration's force-include mapping:

```toml
"migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
```

Advance only latest-head literals in Makefile and named test fixtures. Keep
historical 0018-specific migration tests intact. Check source inventory without
running wheel installation or live subprocess tests.

Run:

```bash
.venv/bin/python -m pytest -q tests/integration/memory/test_child_memory_proposal_authority.py tests/integration/memory/test_sql_memory.py tests/integration/storage/test_child_memory_proposal_authority_migration.py tests/integration/storage/test_migrations.py tests/unit/providers/test_output_validator.py --tb=short
.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/migrations/versions/0019_child_memory_proposal_auth.py
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/services/memory/child_authority.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
```

Run Ruff and format check on every changed Python file, plus proportionate safe
packaging/head/production-wiring cases. If an existing test invokes install,
listeners, external processes or forbidden boundaries, report it and select the
safe source-contract portion; do not silently run it. Baseline is 100 passing
memory/output-validator tests with one inherited LangChain warning.

The parallel compatibility audit identifies six child fixtures in
test_sql_memory.py and four in test_export_delete.py. Read
.superpowers/sdd/child-memory-proposal-authority-compatibility-audit.md for exact
case names. Run those four export nodes, the existing production action-memory
wiring test, the source-only package smoke module, pure memory proposal property
tests, and the single safe packaged-head graph check. Use the installed
`.venv/bin/python -m pytest` directly; no environment synchronization or install.
The whole deployment lifecycle file includes subprocess bootstrap tests and
must not be run as a broad selection for this task.

- [ ] **Step 6: Self-review, report and independent task gate.**

Write exact RED/GREEN commands, results, changed files and concerns to
`.superpowers/sdd/child-memory-proposal-authority-task-1-report.md`.
Do not commit. Controller generates the baseline-relative review package and
dispatches a fresh reviewer for spec compliance and code quality.

