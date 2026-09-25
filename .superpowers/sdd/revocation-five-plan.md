# Revocation five implementation plan

## 2026-09-25 runtime-driven scope amendment

Actual ROOT runtime 1b43c9 failed the transaction test at search_route_cleanup_integrity while biometric passed. Diagnostic5a1b13 independently confirmed exact coverage ((1,1,1,"incomplete",0,None,None),). Neither failure is suppressed.

Transaction correction: use real SqlSearchStatusRepository.install_legacy_index_in_uow under the same canonical factory, exact guard._evidence and clock, and a concrete unbound _SearchStatusBridge worker facet as in the existing real legacy-index installation pattern. ROOT read full installer6ca5b4 and bridge constructor/facet ee0392/1c9fff; independent reviewer confirms installer never reads/claims the facet. Assert incomplete→complete zero source counts and bridge slot/process-binding remain None. This is an explicit narrow setup amendment to the earlier no-extra-composition proposal: no installed owner, process lease, permit, factory, auth, qualification or live search is created. No direct coverage update or production weakening. Keep all original SQL/IDs/handler calls and implicit rollback/explicit commit oracles.

Controlled-search proposal NOT APPLIED: independent review f90cb7 found original issuance API now requires five actual ownership arguments; further source trace finds direct BudgetGuard.reserve(web_search) also denies owned_search_reservation_required. Real SearchBudgetService, subject capture, process-bound status permits and held CoreProcessLease require a separate coherent design. Do not fabricate these, raw-insert a route or change positive assertions into denial tests. Original full controlled-search definition remains byte-identical and outstanding.

Revised acceptance slice: FOUR complete original singleton definitions (two simple, biometric, transactional), plus exact previous82 =86 distinct cases if final verification passes. Original five-test plan remains historical intent; Task3 is explicitly deferred, not completed or silently excluded. Expected outstanding named full-builder expressions54→50 across21files. Existing baseline2 and preliminary runs overlap, never additive. Full goal remains ACTIVE.

> **For agentic workers:** Use superpowers:subagent-driven-development with source-only agents; ROOT applies and executes all Python under the standing constraints.

**Goal:** Migrate five complete existing revocation tests to accepted async ownership while preserving their behavioral oracles.

**Architecture:** Select existing lockout_case[identity_base] per definition, alias its genuine container/services/factory/keys/clock/budget guard, and use one canonical tracked exercise. Explicit originals use owner_original; SQL callbacks preserve original seeds and return only closed primitives. Keep real service-managed mutation scope, actual budget/route processing, original implicit rollback and explicit commits, and real search worker/task cancellation.

**Tech stack:** Existing Python venv, pytest/pytest-asyncio, SQLCipher, real identity/consent/revocation/accounting services.

## Global constraints

- ROOT alone edits Python or executes ANY Python/import/pytest/ruff/formatter/native command. Agents use read-only shell and apply_patch Markdown only.
- Existing genuine issued_install + lockout_case custody only. No new engine/factory/native lifetime/reopen/transfer or fake close, grant, qualification, authority/scope.
- Every ROOT runtime uses 180-second process-group supervision, 512MiB free floor, maximum two groups; native runs alone. Existing venv only, no installs, bytecode or pytest cache; unique /private/tmp scratch.
- No Git writes, network, listeners, installed databases/credentials, native authentication, VPN/robot changes, manual cleanup or quarantine clearing.
- Preserve all five original singleton definitions' assertions/IDs/parameters/transaction boundaries. Keep malformed-constructor tests and unrelated legacy cases/helpers byte-identical.
- Real implicit rollback must remain implicit. Real consent service manages its existing scope. Search reserve/issue/consume/mark_sent/cascade/periodic-drain/settlement and one-second startup/cancellation bounds stay real and ordered.
- Extend the existing controlled-search cleanup guard to task creation and startup waits; cancel/gather every created task before exercise exit.
- Existing synthetic AuthContext/handler inputs remain explicitly such; they establish neither freshly authenticated grants nor qualified family authority, live providers or attended robot behavior.
- Full delivery goal remains ACTIVE; this slice does not establish whole-suite, Phase 1, installed/home readiness or a calendar ETA.

## Design and prior progress

Previous goal turn: PROGRESS, final82 and completed next-frontier source plan. ROOT revalidated original test pin fc0a6614 and fixture ce255d68. Existing isolated branch/worktree is reused; no setup install or Git integration. Existing2 baseline 1029f7 pass.

Selected approach: migrate all five ordinary behavior tests onto identity_base without changing their oracles. Alternatives: rebuild full runtime (adds disallowed ownership) or weaken tests to fail-closed constructor behavior (loses original positive/transactional obligations); both rejected. Standing user permission covers small internal design changes, so no repeated approval or visual companion is needed.

The source-specific requirements in revocation-five-next-plan.md remain binding, with module-alias runtime helper lookup superseding eager helper imports. This is an ownership-only test migration, not a production feature. Existing tests already encode the assertions. Do not run the unsafe legacy lifetime merely to manufacture a RED. Any new failure encountered must be retained/diagnosed before a minimal correction; no production fix without a real failing test.

## Files and interfaces

Modify only tests/integration/identity/test_subject_revocation_handlers.py: two imports plus five complete decorated definitions. Existing plugin declaration stays unchanged.

Imports:
```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
```

No new shared helper or public interface. Use exact existing _route_envelope, _search_route_authorization, _subject_revocation_profile, _tracked_controlled_first_pass, consent fields/signing and original type helpers. Add scoped Markdown/JSON evidence in .superpowers/sdd and update four existing checkpoints.

## Task 1: Facade and authentication obligations

- [x] Capture full original86792-character source/pin in revocation-five-original-source.md and run accepted2 baseline.
- [x] Independent review accepted; ROOT applied these definitions/imports.
- [x] Two exact selectors pass266ad9; no native legacy fixture selected.
- [x] Original facade/authentication oracles verified in source review and final86.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_task1_sqlcipher_factory_exposes_required_identity_facades(lockout_case) -> None:
    case = lockout_case

    async def exercise():
        uow_factory = case.factory
        container = case.identity
        budget_guard = case.budget_guard
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is case.services

        async with owner_original(uow_factory) as uow:
            for name in (
                "profiles",
                "consent_receipts",
                "guest_disclosure_challenges",
                "guest_session_consents",
                "sessions",
                "event_receipts",
                "provider_calls",
            ):
                assert hasattr(uow, name)
            await uow.rollback()

        assert set(container.post_commit_revocation_handlers) == set(EXPECTED_HANDLER_TYPES)
        assert container.identity_services.profiles is not None
        assert container.identity_services.consents is not None
        assert container.identity_services.guest_consents is not None
        assert container.identity_services.mutations is not None
        assert container.budget_guard is budget_guard

    await lockout_support._canonical_await(case.factory, exercise())
```

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_task1_production_identity_services_fail_closed_without_auth_grant(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        keys = case.keys
        uow_factory = case.factory
        container = case.identity
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is case.services
        assert container.budget_guard is case.budget_guard
        subject_id = UUID("00000000-0000-4000-8000-000000000311")
        binding = ActionBinding(
            household_id=UUID("00000000-0000-4000-8000-000000000312"),
            proposal_id=uuid4(),
            turn_id=uuid4(),
            idempotency_key=uuid4(),
            action_name="profile.revoke",
            resource_type="profile",
            resource_id=subject_id,
            parameter_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id=keys.action_parameters.key_id,
                value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
            policy_version="phase1-v1",
            session_id=uuid4(),
            subject_id=subject_id,
        )
        async with owner_original(uow_factory) as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            with pytest.raises(TypeError, match="action binding required"):
                await container.identity_services.authentication.consume_in_uow(
                    identity_uow,
                    UUID("00000000-0000-4000-8000-000000000310"),
                    object(),
                )
            with pytest.raises(PermissionError, match="auth_grant_required"):
                await container.identity_services.authentication.consume_in_uow(
                    identity_uow,
                    UUID("00000000-0000-4000-8000-000000000310"),
                    binding,
                )
            await uow.rollback()

    await lockout_support._canonical_await(case.factory, exercise())
```

## Task 2: Biometric cascade and transactional rollback/commit

Complete code: revocation-biometric-transaction-proposal.md, two full replacements. ROOT must read and independently compare all original seeds/assertions before application.

- [x] Full biometric/transactional replacements reviewed; actual coverage RED required the genuine installer amendment above.
- [x] Both executed in initial pair1b43c9; transaction corrected by real installer and same-selector058475; both included final86.
- [x] All original biometric and transaction assertions preserved; applied review6811a6 and final86 accept.

## Task 3: Controlled search after-commit cancellation — DEFERRED, UNAPPLIED

Complete code: revocation-search-proposal.md, one full replacement.

- [ ] ROOT and independent cross-review accept entire sequence and cleanup before application.
- [ ] Apply full original singleton with real issue/consume commits, mark_sent, two live registered tasks, cascade/commit timing assertions, real drain, target-only cancellation, exact settlement/cost row and second-drain zero.
- [ ] Preserve existing successful-path assertions and extend try/finally before creation/startup, gather all created tasks, remove only legacy factory close.
- [ ] Run exact singleton under accepted custody. No fake task canceller/worker/drain or altered clocks/timeouts.

## Task 4: Combined verification and durable handoff

- [x] Independent applied review6811a6 accepts amended four-definition scope and46 unchanged neighbors; search remains outstanding.
- [x] Final Ruff0eced3/format a1a574 pass after only two mechanical tuple hunks. No new broad mypy claim.
- [x] Amended scope: four new + previous82 =86 distinct cases; finalddebed exit0 in62.99s, same supervision.
- [x] Exact whole-file reconstruction and19 pins verified,18 unchanged; fresh counter54->50 across21files (search+3constructor calls remain).
- [x] Independent final evidence review accepted, ROOT read in current turn; REDs/warnings/non-additive runs retained.
- [x] All four checkpoints updated; full objective ACTIVE/incomplete with remaining scope explicit.

## Self-review

Five complete original definitions, no matrix exclusions, no production/fixture changes. User small-change authority covers cleanup expansion, but not external actions or broad ownership changes. Existing accepted2 baseline is current; genuine tests remain first-class and all required real resource cleanup is retained. No unresolved product choice is needed for this internal batch.
