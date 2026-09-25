# Approval-memory singleton custody implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans for implementation. In this task, ROOT alone may apply Python or perform Python/import/static/runtime/native verification; this source-only candidate must first receive independent review.

**Goal:** Migrate the one existing memory approval-evidence persistence test onto accepted custody while retaining its actual producer and same-original rollback oracle.

**Architecture:** Reuse `guest_identity_base` only for its existing sole factory and empty identity storage. Commit the literal original household/two-adult seed through an owned canonical original; compose the unchanged real memory service helper and actual `SqlMemoryRepository` on that same factory with the original fixed `_Clock()`. Keep `stage_in_uow`, both original read callbacks/assertions and rollback together in a second original.

**Tech Stack:** Existing pytest async fixtures, SQLCipher/SQLAlchemy original UOWs, real LocalMemoryProposalService and signed ApprovalEvidenceRepository. No new dependency.

## Global constraints and approved choice

- This document changes no Python source and runs no Python/import/static/native operation.
- ROOT explicitly chose the literal original logical memory clock: actual `_Clock()`, original memory `NOW`, unchanged `_draft()` and `_context()`. Never mutate, replace or rewind `case.clock`.
- ROOT explicitly accepted the already-installed real `profiles.get_scoped` validation branch instead of the bare-factory SQL fallback. Never remove/rebind/fake that facade.
- One existing factory/native owner; no registry reopening, fixture phase change, full action-memory runtime, family qualification, grant, production edit or manual cleanup.
- Keep the original setup commit separate from the memory staging/read transaction. No public `stage()` substitution and no commit of the proposal or request rows.
- Scope: one singleton. The remaining legacy producer set before this migration is 31 cases across 11 definitions including this case, not an accepted full module.

## Frozen sources

| Source | SHA-256 |
|---|---|
| `tests/integration/storage/test_owner_approval_evidence_producers.py` | `7af4594814f1403b309ba63096e04f4e814c8c29469fd705a0ea629f22f39c04` |
| Original fixture/helpers `tests/integration/memory/test_sql_memory.py` | `2fdecb1840843ff827a231fd1fab90737cd2250c3e51c6dee726432c014a1e03` |
| Actual `adapters/sqlcipher/local_memory.py` | `e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395` |
| Actual `adapters/sqlcipher/memory_repository.py` | `10306f143074f29050c680281f30f52862cbba593e798c208f4ff0bee497bb1f` |
| Existing `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |

## Task 1: one coherent test-only migration

**Modify only:** `tests/integration/storage/test_owner_approval_evidence_producers.py`: the import entries below and the complete decorated `test_actual_memory_stage_persists_request_in_same_uow` definition at the module tail. All other source bytes, including the newly accepted action singleton and mixed `production` fixture, remain unchanged. No shared helper is added, extracted or edited.

**Consumes:** existing `lockout_case[guest_identity_base]`; `lockout_support._canonical_await(factory, coroutine)`; `_canonical_sql(factory, callback, commit=True)`; `owner_original(factory)`; actual `SqlMemoryRepository(factory, clock)`; unchanged `_proposal_service(factory, repository, clock)`; unchanged `_Clock()`, `_draft()`, `_context()` and memory-module constants.

**Produces:** the same two original persistence assertions before rollback, now within the existing observed factory lifetime. No additional acceptance matrix.

- [ ] **Step 1: Independent source review before application.** Check literal seed preservation, constructor purity/same-factory composition, real profile facade authority, fixed-clock isolation and same-original staging/read/rollback. Do not create an artificial missing-helper RED or execute the prohibited legacy fixture.

- [ ] **Step 2: ROOT applies this complete import patch.** The module alias accesses constants from the already-imported original memory helper module; it does not create another fixture/plugin instance. The removed imported helpers/fixture have no remaining references in this module after the singleton replacement.

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_approval_evidence_producers.py
@@
 from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
+from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
 from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
@@
 from tests.integration.actions.test_external_execution import (
     head_sqlcipher_engine as head_sqlcipher_engine,
 )
+from tests.integration.memory import test_sql_memory as memory_support
 from tests.integration.memory.test_child_memory_proposal_authority import (
@@
     _context,
     _draft,
     _proposal_service,
-    _repository,
-    _uow_factory,
 )
-from tests.integration.memory.test_sql_memory import memory_database as memory_database
*** End Patch
```

The removed imports are not shared-helper implementation changes. Repository-wide source references to this producer module import its signer, production fixture, head-SQLCipher fixture and named action/memory helpers; inspected module-alias consumers do not reference `memory_database`, `_repository` or `_uow_factory`. `test_direct_memory_approval_history` imports its own memory fixture/factory directly from `test_sql_memory`, not through this module. Keep all other imports, including `_draft` used by mixed consumers and `_proposal_service`/`_Clock`/`_context` reused below.

- [ ] **Step 3: ROOT replaces only the original decorated singleton with this complete definition.** The nested `seed` is the literal existing memory fixture's SQL body, with only constant qualification by `memory_support`; its connection parameter is the real canonical SQL transaction. It returns `None`, not a native object.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_actual_memory_stage_persists_request_in_same_uow(lockout_case):
    case = lockout_case
    memory_clock = _Clock()
    repository = SqlMemoryRepository(case.factory, memory_clock)
    service = _proposal_service(case.factory, repository, memory_clock)

    def seed(connection):
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(memory_support.HOUSEHOLD_ID),
                b"memory-test-household-label",
                "Asia/Singapore",
                utc_storage(memory_support.NOW),
            ),
        )
        for subject_id in (memory_support.SUBJECT_ID, memory_support.OTHER_SUBJECT_ID):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(memory_support.HOUSEHOLD_ID),
                    None,
                    0,
                    "adult",
                    b"memory-test-subject-label",
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(memory_support.NOW),
                    utc_storage(memory_support.NOW),
                    None,
                ),
            )

    async def exercise():
        await lockout_support._canonical_sql(case.factory, seed, commit=True)
        async with owner_original(case.factory) as uow:
            draft = _draft()
            await service.stage_in_uow(uow, draft, _context())
            result = await uow.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT approval_evidence_format FROM memory_proposals WHERE proposal_id=?",
                        (str(draft.proposal_id),),
                    ).one()
                )
            )
            assert result == (1,)
            count = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT COUNT(*) FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
            )
            assert count == 1
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

- [ ] **Step 4: ROOT checks full-file reconstruction and the finite accepted selector.** Exact focused selector: `tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_memory_stage_persists_request_in_same_uow`. Use ROOT's existing supervised accepted runtime procedure; no legacy baseline, whole mixed-module run, new engine/factory or manual cleanup. Expected original result is one passing case after the real staged proposal and signed request coexist in the live original, followed by explicit rollback and existing fixture terminal proof. This is an expectation, not a result.

- [ ] **Step 5: ROOT records actual source/static/terminal evidence and hands off this singleton only.** Do not count the prior action singleton or preliminary overlap twice, and do not infer acceptance of the other legacy producer cases. No Git operation is included in this source-only task.

## Preservation proof and semantic limits

The original seed comes from `test_sql_memory.py:446–480`, the body of its one `engine.begin()` transaction. Its replacement keeps exactly the same SQL statement order, columns, placeholders and tuple values for one household and both adult subjects. Only `HOUSEHOLD_ID`, `SUBJECT_ID`, `OTHER_SUBJECT_ID` and `NOW` receive an explicit `memory_support.` qualifier. Canonical `commit=True` retains one committed setup transaction before any staging; no original seed row is omitted, rewritten as an owner or changed to fixture time.

The original inner block from `draft = _draft()` through `await uow.rollback()` is retained literally, including indentation. There is one actual stage call, two unchanged queries/parameters/assertions and one rollback in the same original. No service-owned `stage()` or proposal/request commit is introduced. The extra committed seed original replaces only the original fixture's setup transaction; it is not counted as a commit of staging evidence.

`SqlMemoryRepository` stores only the existing factory/clock. Unchanged `_proposal_service` constructs actual authentication/evidence/history/service objects without opening an original or registering a facade. The original service and repository had two separate `_Clock()` instances with equal immutable-in-this-test values; the candidate shares one real instance with the same fixed time and never advances it. `case.clock` is never assigned to, changed, advanced or used as a replacement memory clock.

The existing guest-identity base supplies real profile repository validation. The service still checks exact draft/context scope, current active adult profile and active subject in its same-UOW producer; it writes actual proposal and signed request rows. No profile facade is removed, stubbed or rebound. The original label/consent/timestamp seed values satisfy the actual facade's source-level reconstruction requirements.

This adult staging singleton still supplies original synthetic claim/source/session metadata. It neither verifies a persisted source receipt nor authenticates a session/passkey, approves memory, enters a child-consent path, qualifies family mutation, or executes a memory action. Reusing real constructor collaborators must not be reported as coverage of those unused paths. Full memory/action/HTTP composition remains separate.

All actual SQL runs in one tracked outer exercise, through sequential owned originals. Setup returns no object; read callbacks return a tuple and scalar. There is no nested canonical worker or escaping connection/Row/UOW. Existing fixture settlement remains the sole cleanup authority, with no no-op closer or local `aclose`.

## Author self-check

This complete candidate is pending independent review and ROOT application. Read-only JavaScript comparisons confirmed the following without Python parsing or execution:

- The complete original 1,359-character seed body equals the candidate seed after removing only the `memory_support.` constant qualification.
- The complete 790-character block from `draft = _draft()` through `await uow.rollback()` equals the original exactly (791 characters including its final newline).
- Each literal import hunk matches the frozen target exactly once. Replacing only the documented tail singleton produces a 44,886-character candidate from the 43,082-character current source; all other bytes remain unchanged.
- The candidate contains exactly two original assertions, one `stage_in_uow`, no public `.stage()`, one committed seed call, one explicit rollback, one canonical worker and no `case.clock` reference.

Repository import/alias references were inspected as described above. No Python parser, static/runtime/native check or result is claimed. The inventory's mistaken phrase “other 31 named definitions” has been corrected to the actual remaining legacy 31 cases / 11 definitions including this singleton.
