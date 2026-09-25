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


### Task 2: Production authorization, one-shot reader and specialized route

**Files:**

- Create apps/core/src/tuntun_core/api/owner_privacy_read.py.
- Create apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py.
- Modify apps/core/src/tuntun_core/services/auth/owner_passkeys.py.
- Modify apps/core/src/tuntun_core/api/owner_reads.py.
- Modify apps/core/src/tuntun_core/api/routes/owner_reads.py.
- Create tests/integration/storage/test_owner_privacy_views.py.
- Create tests/unit/api/test_owner_privacy_read.py.

**Interfaces:**

```python
@dataclass(frozen=True, slots=True, repr=False)
class OwnerPrivacyReadResult:
    revalidate: Callable[[], Awaitable[None]]
    finalize: Callable[[], PrivacyView]

# ProductionOwnerPasskeyAuthService additions:
def require_uow_factory(self, factory: AsyncUnitOfWorkFactory) -> None:
    if factory is not self._uow_factory:
        raise TypeError("owner_privacy_factory_mismatch")

async def require_sole_current_owner_in_uow(
    self, uow: object, context: OwnerRequestContext, now: datetime
) -> OwnerRequestContext:
    current = await self.require_current_in_uow(uow, context, now)
    if type(current) is not OwnerRequestContext or current != context:
        raise PermissionError("owner_privacy_authority_mismatch")
    owner = await cast(Any, uow).run_sync(lambda tx: _single_current_owner(tx, now))
    principal = current.principal
    if (owner.household_id, owner.subject_id, owner.owner_generation, owner.profile_version) != (
        principal.household_id, principal.subject_id, principal.owner_generation, principal.profile_version
    ):
        raise PermissionError("owner_privacy_authority_mismatch")
    return current

# Reader constructor keywords: household_id, async_uow_factory, clock,
# authority: ProductionOwnerPasskeyAuthService, sources: OwnerPrivacyReadSources.
# OwnerReadPorts PrivacyReader alias and privacy() return OwnerPrivacyReadResult.
# require_exact_owner_privacy_read(request, reader, context) -> PrivacyView.
```

- [ ] Write a real-auth/synthetic-SQLCipher RED showing direct reader preparation cannot publish before last authorization and a second eligible owner inserted after preparation prevents publication. Reuse actual authentication setup from tests/integration/test_owner_offline_http.py and existing private SQLCipher fixtures; do not substitute always-success authority callbacks.
- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py -q` and record behavioral failure before reader implementation.
- [ ] Implement narrow service methods above and exact production service identity checks. Keep _single_current_owner private and unchanged, including its future/inactive/revoked subject eligibility semantics.
- [ ] Implement reader exact context/household/UTC/session checks, sealed source checks and preparation rollback-only authorization. Capture immutable snapshot only after exit. Use a locked one-shot state with prepared -> validating -> authorized -> consumed; early finalize, replay or duplicate validation poisons the envelope. Claim validating before first await; before authorizing require the state is STILL validating under the claim lock, so duplicate validation or early finalize during the await poisons the original too. BaseException path poisons then re-raises so cancellation propagates. Validate captured observed_at <= final authorization clock; rollback that predates this GET must not publish future event evidence.
- [ ] Implement final revalidate ordering:

```python
async with self._factory() as uow:
    now = self._tick(context, previous)
    current = await self._authority.require_sole_current_owner_in_uow(uow, context, now)
    if type(current) is not OwnerRequestContext or current != context:
        raise PermissionError("owner_privacy_read_unavailable")
    await uow.rollback()
previous = self._tick(context, now)
self._require_sources()
# Only here may the envelope become authorized. Finalize is outside async-with.
```

  The finalizer synchronously consumes, validates time/context/source/native token,
  projects and strictly reconstructs every exact nested row and model. Recheck
  source and time surrounding projection where needed; never await inside it.
- [ ] Implement exact envelope callback validation and specialized helper; update only Privacy route and alias, leaving offline and generic reads unchanged. Required route ordering is:

```python
await revalidate_owner_request_context(request, context)
try:
    await pending.revalidate()
    result = pending.finalize()
    if inspect.iscoroutine(result):
        result.close()
    return reconstruct_exact_privacy(result)
except Exception as error:
    raise owner_read_unavailable() from error
```

  Define reconstruct_exact_privacy privately in owner_reads.py: exact PrivacyView,
  exact field set, tuple effects, exact nested PrivacyEffectStatusView/field sets,
  strict row reconstruction then strict outer reconstruction. Reader preparation
  and envelope checks have their own existing unavailable mapping. Ordinary route
  auth remains outside it. The existing route input/authority rejection runs first.
- [ ] Add deterministic barriers/hooks for source/native changes during ordinary auth, final auth, rollback and awaited __aexit__ cleanup; same-token revision change; exact graph rebinding; session expiry/backward/invalid clock after lock acquisition and cleanup. Do not use sleeps. Include cancellation and rollback/close failure with no publication.
- [ ] Cover zero/multiple/foreign-only eligible owner, changed owner generation/profile, session/credential revocation, future/ineligible extra row, malformed context, factory swap, all one-shot misuse states including duplicate validation/early finalize during a gated first validation, async finalizer and poisoned nested models. Assert no reader commit/write/profile decryption; do not assert absence of normal request proof writes.
- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py tests/integration/storage/test_owner_offline_views.py -q`; expect all pass. Run `.venv/bin/ruff check apps/core/src/tuntun_core/api/owner_privacy_read.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_privacy_views.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py tests/integration/storage/test_owner_privacy_views.py tests/unit/api/test_owner_privacy_read.py`.
- [ ] Submit Task 2 for separate spec and quality review before connected acceptance.


Read full formal design: docs/superpowers/specs/2026-09-21-owner-privacy-read-design.md.
Only the files assigned to this task are writable. Report: .superpowers/sdd/owner-privacy-read-task-2-report.md. No commits. Record commands/output, behavioral RED/GREEN, hashes, terminal handles and concerns.
