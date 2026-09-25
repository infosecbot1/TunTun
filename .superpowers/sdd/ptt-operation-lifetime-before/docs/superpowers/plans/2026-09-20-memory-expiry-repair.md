# Memory Expiry Repair Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Preserve existing memory deadlines during content replacement and persist the accepted episodic-create default at approval.

**Architecture:** The proposal writer chooses create defaults and requests deadline-preserving replacement inside its current SQLCipher UoW. The repository's explicit expiry interface remains unchanged.

**Tech Stack:** Existing Python 3.12, SQLCipher, pytest, Pydantic and asynchronous UoW; no dependency changes.

## Global Constraints

- An ordinary or edit-approved replacement preserves future, already-expired and null deadlines, including a change of content kind. It does not restart a retention clock or reinterpret historical nulls as accidental versus pinned.
- New episodic creates expire 180 days after approval, not event occurrence, proposal staging or process time. Edited content determines the resulting kind.
- Expired records remain excluded by existing production memory-query policy after replacement; equality with the deadline counts as expired.
- Invalid scope, stale version, deleted target or invalid authorization still fails closed and does not commit a memory change or approved proposal state.
- The direct repository's explicit finite/null expiry behavior remains intact.
- No schema, contract, dependency, reader, UI, default annual-review persistence, working-session lifecycle, maintenance-worker, historical backfill or pinning interface is added. Missing review dates remain missing, not fabricated.
- No installs, git writes, live listeners, subprocess app tests, installed data, Keychain, provider, VPN, recording or robot access. Tests use private synthetic SQLCipher databases and test keys only. Preserve prior dirty work.

---

### Task 1: Repair proposal expiry selection and preservation

**Files:**
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`
- Test: `tests/integration/memory/test_sql_memory.py`

**Interfaces:**
- Existing `LocalMemoryProposalService.stage/decide`, `_apply_approved_memory_decision(tx, draft, command, now_text)` and `_replace_memory_record(..., *, now_text)`.
- Existing `default_memory_lifecycle(kind, *, created_at, session_ended_at=None)` returns `MemoryLifecycle.expires_at`.
- New private helper keyword `preserve_valid_until: bool = False`; no public contract or repository-method signature changes.

- [x] **Step 1: Add permanent failing regressions using existing real SQL fixtures.**

Reuse `_uow_factory`, `_approved_memory`, `_content`, `_draft`, `_context`,
`_auth`, `_decision_verifier`, `_decision_commitment`, `_query` and mutable `_Clock`.
Create one owned factory/repository/service per test and close the factory in a
`finally` block. This complete helper may reduce repeated decision setup:

```python
async def _approve_expiry_test_draft(service, draft, edited_content=None):
    await service.stage(draft, _context())
    command = DecideMemoryProposal(
        proposal_id=draft.proposal_id,
        decision="approve",
        edited_content=edited_content,
        expected_version=1,
    )
    if edited_content is None:
        return await service.decide(
            command,
            _auth(
                "memory.approve",
                proposal_id=draft.proposal_id,
                parameter_commitment=draft.claim_commitment,
            ),
        )
    commitment = _decision_commitment(command)
    return await service.decide(
        command.model_copy(update={"decision_parameter_commitment": commitment}),
        _auth(
            "memory.edit_approve",
            proposal_id=draft.proposal_id,
            parameter_commitment=commitment,
        ),
    )
```

Ordinary approval uses the draft claim commitment; only an edited decision uses
the separate decision HMAC. Give helper parameters/return value their existing
concrete annotations. Add a
parameterized public-service replacement test for both decision routes, a future
deadline `NOW + timedelta(days=90)`, past deadline `NOW - timedelta(seconds=1)`
and `None`, and unchanged versus changed content kind. Its core is:

```python
clock = _Clock()
factory = _uow_factory(memory_database)
repository = SqlMemoryRepository(factory, clock)
service = LocalMemoryProposalService(
    factory, repository, clock, decision_parameter_verifier=_decision_verifier()
)
try:
    original = await repository.create(_approved_memory(valid_until=deadline))
    content = _content(replacement_kind, 2)
    draft = _draft(operation="replace").model_copy(update={
        "target_memory_id": original.memory_id,
        "expected_version": original.version,
        "content": content,
    })
    result = await _approve_expiry_test_draft(
        service, draft, content if edited else None
    )
    record = await repository.get_exact_scoped(
        household_id=HOUSEHOLD_ID, subject_id=SUBJECT_ID,
        memory_id=original.memory_id, expected_version=2,
    )
    assert result.status == "approved"
    assert record.content == content
    assert record.valid_until == deadline
    if deadline is not None:
        clock.current = max(NOW, deadline)
        assert await repository.query(_query()) == ()
finally:
    await factory.aclose()
```

Read the raw SQL row too: deadline and original `created_at` must survive while
version advances. Include a real `LocalMemoryQueryService` assertion showing the
expired body is not returned, using the diagnostic's setup.

Add create cases for episodic unchanged, preference edited into episodic,
episodic edited into preference, and ordinary preference. Stage at `NOW`, advance
the test clock by one minute before the decision (within proposal expiry), and
assert the persisted deadline equals approval time plus 180 days iff the finally
approved kind is episodic; otherwise `None`. At that exact episodic deadline the
public query excludes it. Use the same real HMAC-bound decision setup.

Add focused explicit-repository replacement cases proving a finite supplied
deadline and a supplied `None` still replace the prior value. Reuse and strengthen
existing stale-version, deleted-target and cross-subject decision tests to check
both unchanged deadline/content/version and pending proposal status on failure.
Do not merely assert that an exception was raised. Confirm reject/expired
proposal decisions do not update the target deadline.

- [x] **Step 2: Run focused RED tests before source edits.**

```sh
.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py -k 'expiry or deadline' --tb=short
```

Expected: replacement finite-expiry and episodic-create assertions fail because
the current proposal writer persists `None`; record exact test IDs/output.

- [x] **Step 3: Implement the minimal writer repair.**

In `_replace_memory_record`, add `preserve_valid_until: bool = False` after the
existing keyword-only timestamp. Include `valid_until` in its existing authorized
target metadata SELECT, and after the existing household/subject/version checks:

```python
valid_until = (
    _optional_time(row["valid_until"])
    if preserve_valid_until
    else memory.valid_until
)
```

Use `valid_until` in the update parameters and returned `MemoryRecord`. Leave
`SqlMemoryRepository.replace` calling the default explicit-value path.

In `local_memory.py`, import `default_memory_lifecycle`. Before constructing
`ApprovedMemory` in `_apply_approved_memory_decision`, compute:

```python
valid_until = None
if draft.operation == "create" and content.kind == "episodic":
    valid_until = default_memory_lifecycle(
        "episodic", created_at=parse_utc_storage(now_text)
    ).expires_at
```

Pass this value into `ApprovedMemory`. Pass `preserve_valid_until=True` into the
existing `_replace_memory_record` call. Keep all authorization, status updates,
CAS predicates and transaction ordering unchanged. No retention choice is added
to a caller-controlled DTO.

- [x] **Step 4: Verify GREEN and self-review.**

```sh
.venv/bin/pytest -q tests/integration/memory/test_sql_memory.py tests/unit/data_lifecycle/test_retention.py
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

Report exact commands/results, RED/GREEN evidence, changed files and any warnings
or concerns in the assigned report. No commits or staging. Root will run broader
safe integration/static checks and independent review from the captured 197-file
baseline before acceptance.

- [x] **Step 5: Independent task gate, integrated review and root verification.**

Root creates an incremental review package against the frozen baseline, dispatches
a fresh task reviewer, resolves findings, then requests a broader final review.
Readiness/owner/PTT fixtures remain private and offline. Capture final hashes and
verify only the three authorized source/test paths changed plus these two documents;
HEAD and index stay unchanged. Update the progress ledger/handoff with actual
results and outstanding lifecycle/installed gaps, not a project-completion claim.
