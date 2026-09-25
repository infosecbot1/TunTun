# Installed Guest/PTT Timer Isolation Regression Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans when root releases implementation. Steps use checkbox syntax. This artifact is source-only preparation, not authorization to execute tests or modify production.

**Goal:** Prove that the actual installed Guest/PTT entrypoint rejects every pending timer before startup without changing timer history, and that its accepted tool-free profile has no timer machinery while ordinary production retains its timer contract.

**Architecture:** Extend the existing real-SQL offline rehearsal rather than replacing its successful inner pipeline. Seed valid timers through the production timer service, observe actual constructed containers/leases/UoWs, and inject failures only at the actual storage or construction boundary. Keep the first behavioral RED independent of all new production symbols.

**Tech Stack:** Python 3.12, pytest/pytest-asyncio, native SQLCipher, SQLAlchemy, existing synthetic Keychain/provider/Reachy boundary fixtures.

## Global Constraints

- Approved design: `docs/superpowers/specs/2026-09-23-installed-ptt-timer-isolation-design.md`.
- Diagnostic evidence: `.superpowers/sdd/installed-timer-playback-reproduction.md`; its lower-level 2F/2P result does not replace installed-entrypoint RED.
- Working directory for every command below: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Only the existing `.venv` and synthetic temporary stores are used. No dependency install, network/listener/browser, installed database, real keys/Keychain, real provider, native capture, Reachy, VPN, or Git write is included.
- Root owns all production and test edits/execution. This preparation writes only this Markdown artifact.
- Do not run the private diagnostic after removing `_UnavailableFixedPromptSink`; its captured result is historical evidence and its obsolete import is not a regression target.
- Preserve the existing successful offline fixture's real SQL authorities, provider activation validation, consent, authorization, budgets, receipts, playback/safety exchange and managed teardown.
- Persistent unrecoverable native release failure is not waived by a test. The planned one-shot fault verifies the agreed bounded same-original recovery. Root resolves any persistent-failure policy before releasing implementation; no infinite retry is introduced by this plan.

## File map and interfaces

1. Modify `tests/integration/test_installed_guest_ptt_offline.py`: retain the original fixture/rehearsal; add actual construction/lease observations, valid timer seed/snapshot helpers, and parameterize the complete successful rehearsal over empty/announced/cancelled/missed history.
2. Create `tests/integration/test_installed_guest_ptt_timer_isolation.py`: installed-entrypoint RED plus SQL-boundary failure/cancellation/order tests. Import the fixture and helpers explicitly from the first file.
3. Modify `tests/unit/poc/test_installed_live_cloud_production.py`: source/composition contract that the unavailable player is gone. Do not reuse its older `_source_access` or `_pair_access` fake objects for the SQL guard.
4. Modify `tests/integration/identity/test_production_container_wiring.py`: closed Guest/PTT signature and exact authority, ordinary null-player rejection, and preserve ordinary timer assertions/regressions.

Production interfaces consumed only by GREEN-stage tests:

```python
ProductionContainer.build_guest_ptt(
    *, reachy, sqlcipher_uow_factory, task1_identity_key_provider,
    clock, price_catalog, budget_evidence, provider_defaults_path,
) -> ProductionContainer

async def _require_no_pending_timer_announcements(
    *, access: _InstalledAccess, container: ProductionContainer,
) -> None: ...
```

The production preparer owns exact production annotations and private implementation. The Guest entrypoint requires exact `ReachyLivePttSafetyAuthority`; no timer player, tick interval, WSS/daemon knobs or caller capability flag is accepted. Guard conflicts raise exact `PermissionError("installed_guest_ptt_timer_conflict")`; storage failures raise exact `PermissionError("installed_live_cloud_composition_unavailable")`, and cancellation stays `asyncio.CancelledError`.

## Task 1: Add observations and real timer history to the existing rehearsal

**Files:** Modify `tests/integration/test_installed_guest_ptt_offline.py`.

**Interfaces:** Produces `_seed_installed_timer(state, timer_state, *, other_household=False, other_subject=False)`, `_installed_timer_snapshot(state)`, `_assert_installed_lease_held(state, container)`, `_assert_installed_resources_released(state, preexisting_tasks)`. The exported `installed_offline_ptt` fixture stays synchronous, and all of its existing offline boundary behavior remains intact.

- [ ] Add these imports; merge into existing import groups rather than duplicate imports.

```python
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.bootstrap.timers import build_sqlcipher_timer_runtime
from tuntun_core.domain.timer import TimerCancel, TimerCreate
from tuntun_core.services.actions.parameter_binding import (
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_testing.fake_clock import FakeClock

# Extend the existing import from this module with OWNER_ID.
from tests.integration.test_installed_live_cloud_context_sql import OWNER_ID
```

- [ ] In the existing fixture's `SimpleNamespace`, add exactly these fields alongside `containers=[]`. Keep `containers` as the list of attempted starts.

```python
        built_containers=[],
        core_leases=[],
```

- [ ] After the fixture creates `state`, before it saves `original_start`, install these observers. They call the real constructors and capture the actual objects even when the new guard rejects before start. The saved bound acquisition method is deliberately used for contender checks so they do not pollute the owned-lease list.

```python
    original_container_init = container_module.ProductionContainer.__init__

    def container_init(container: Any, *args: Any, **kwargs: Any) -> None:
        original_container_init(container, *args, **kwargs)
        state.built_containers.append(container)

    monkeypatch.setattr(container_module.ProductionContainer, "__init__", container_init)
    state.acquire_core_lease = CoreProcessLease.acquire

    def acquire_core_lease(cls: Any, path: Path) -> CoreProcessLease:
        assert cls is CoreProcessLease
        lease = state.acquire_core_lease(path)
        state.core_leases.append(lease)
        return lease

    monkeypatch.setattr(CoreProcessLease, "acquire", classmethod(acquire_core_lease))
```

- [ ] Add these complete helpers before `_rehearse_installed_guest_turn`. They use the installed fixture's actual synthetic task keys, including the audit-chain key, avoiding a second incompatible audit authority. Every nonempty state is produced by actual `TimerService` transitions. The announcing case has a real claim and claim audit, not a SQL state rewrite. The historical owner session is explicitly closed only after creation/cancellation is complete.

```python
def _installed_timer_auth(state: Any, request: TimerCreate | TimerCancel) -> AuthContext:
    creating = isinstance(request, TimerCreate)
    action_name = "timer.create" if creating else "timer.cancel"
    parameters = (
        timer_create_parameters(request)
        if creating
        else timer_target_parameters(request.timer_id, request.idempotency_key)
    )
    key = state.accesses[0].task1_keys.action_parameters
    binding = ActionBinding(
        household_id=request.household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=request.idempotency_key,
        action_name=action_name,
        resource_type="timer",
        resource_id=request.timer_id,
        parameter_commitment=commit_private(
            key.root_key,
            key.key_id,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
        policy_version="phase1-test-v1",
        session_id=request.session_id,
        subject_id=request.subject_id,
    )
    return AuthContext(
        grant_id=uuid4(),
        subject_id=request.subject_id,
        binding=binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=NOW - timedelta(seconds=60),
    )


def _seed_installed_timer(
    state: Any,
    timer_state: str,
    *,
    other_household: bool = False,
    other_subject: bool = False,
) -> None:
    assert timer_state in {"empty", "overdue", "future", "announcing", "announced", "cancelled", "missed"}
    if timer_state == "empty":
        return
    household_id = uuid4() if other_household else HOUSEHOLD_ID
    subject_id = uuid4() if other_household or other_subject else OWNER_ID
    device_id = uuid4() if other_household else DEVICE_ID
    session_id = uuid4()
    created_at = NOW - timedelta(seconds=60)
    timestamp = utc_storage(created_at)
    engine = create_sqlcipher_engine(state.database, DATABASE_KEY)
    try:
        with engine.begin() as connection:
            if other_household:
                connection.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES(?,?,'Asia/Singapore',?)",
                    (str(household_id), b"other-household", timestamp),
                )
            if other_household or other_subject:
                connection.exec_driver_sql(
                    "INSERT INTO subjects(id,household_id,guardian_id,guardian_generation,"
                    "profile_class,encrypted_display_label,encrypted_persona_traits,"
                    "current_consent_receipt_ids,active,authority_generation,version,"
                    "next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
                    "VALUES(?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
                    (str(subject_id), str(household_id), b"other-subject", b"[]", timestamp, timestamp),
                )
            if other_household:
                connection.exec_driver_sql(
                    "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
                    "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
                    "VALUES(?,?,?,?,?,?,0,?,NULL)",
                    (
                        str(device_id), str(household_id), "camera", f"fixture-{device_id}",
                        b"public-key", "timer-history-device-v1", timestamp,
                    ),
                )
            connection.exec_driver_sql(
                "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
                "opened_at,last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id), str(household_id), str(device_id), str(subject_id),
                    timestamp, timestamp,
                ),
            )

        async def seed() -> None:
            factory = AsyncUnitOfWorkFactory(engine)
            clock = FakeClock(created_at)
            service = build_sqlcipher_timer_runtime(
                factory, clock, state.accesses[0].task1_keys
            ).service
            request = TimerCreate(
                timer_id=uuid4(), household_id=household_id, session_id=session_id,
                subject_id=subject_id,
                duration_seconds=3_600 if timer_state == "future" else 5,
                label="private synthetic timer label", idempotency_key=uuid4(),
            )
            try:
                async with factory() as uow:
                    timer = await service.create_in_uow(
                        uow, request, _installed_timer_auth(state, request)
                    )
                    await uow.commit()
                if timer_state == "cancelled":
                    cancellation = TimerCancel(
                        timer_id=timer.timer_id, household_id=household_id,
                        session_id=session_id, subject_id=subject_id, idempotency_key=uuid4(),
                    )
                    async with factory() as uow:
                        timer = await service.cancel_in_uow(
                            uow, cancellation, _installed_timer_auth(state, cancellation)
                        )
                        await uow.commit()
                    assert timer.state == "cancelled"
                elif timer_state in {"announcing", "announced", "missed"}:
                    clock.advance(10)
                    claimed = await service.claim_due(clock.now())
                    assert len(claimed) == 1 and claimed[0].timer_id == timer.timer_id
                    claim = claimed[0]
                    assert claim.state == "announcing" and claim.claim_id is not None
                    if timer_state == "announced":
                        timer = await service.mark_announced(timer.timer_id, claim.claim_id, uuid4())
                        assert timer.state == "announced" and timer.announcement_receipt_id is not None
                    elif timer_state == "missed":
                        timer = await service.mark_missed(timer.timer_id, claim.claim_id)
                        assert timer.state == "missed"
            finally:
                await factory.aclose()

        asyncio.run(seed())
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE sessions SET state='closed',closed_at=?,last_activity_at=? WHERE id=?",
                (utc_storage(NOW - timedelta(seconds=1)), utc_storage(NOW - timedelta(seconds=1)),
                 str(session_id)),
            )
    finally:
        engine.dispose()
    assert _registry_snapshot(state.database) is None


def _installed_timer_snapshot(state: Any) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    engine = create_sqlcipher_engine(state.database, DATABASE_KEY)
    try:
        with engine.connect() as connection:
            timers = tuple(tuple(row) for row in connection.exec_driver_sql(
                "SELECT * FROM timers ORDER BY timer_id"
            ).all())
            rows = connection.exec_driver_sql(
                "SELECT * FROM audit_receipts ORDER BY ordinal"
            ).mappings().all()
            audits = tuple(
                tuple(row.values()) for row in rows
                if json.loads(row["canonical_body_json"])["action_code"].startswith("timer.")
            )
        return timers, audits
    finally:
        engine.dispose()


def _assert_installed_lease_held(state: Any, container: Any) -> None:
    assert len(state.core_leases) == 1
    lease = state.core_leases[0]
    assert container.core_process_lease is lease
    assert container.startup_turn_recovery.process_lease is lease
    assert lease.path == state.paths.data / "core-process.lock"
    lease.require_held()
    with pytest.raises(RuntimeError, match="^core_process_lease_held$"):
        state.acquire_core_lease(lease.path)


def _assert_installed_resources_released(state: Any, preexisting_tasks: set[Any]) -> None:
    assert all(access.uow_factory._closed for access in state.accesses)
    assert all(access.uow_factory._active_owner is None for access in state.accesses)
    assert all(not access.uow_factory._transaction_lock.locked() for access in state.accesses)
    for lease in state.core_leases:
        with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
            lease.require_held()
        successor = state.acquire_core_lease(lease.path)
        successor.release_after_shutdown()
    assert all(task.done() for task in state.background_tasks)
    assert all(task.done() for task in state.boundary.edge_tasks)
    assert all(process.closed for process in state.boundary.processes)
    assert all(source.closed for source in state.boundary.inputs)
    assert all(transport.closed for transport in state.transports)
    assert all(client.is_closed() for client in state.clients)
    assert _registry_snapshot(state.database) is None
    assert not (asyncio.all_tasks() - preexisting_tasks)
```

No table rows are rewritten to manufacture a terminal/announcing timer. The final session update is historical session closure, not a timer transition. `other_household=True` deliberately supplies no current-owner authority and no live Reachy device for that household; the timer must still block this database-wide profile.

## Task 2: Behavioral RED through the existing installed entrypoint

**Files:** Create `tests/integration/test_installed_guest_ptt_timer_isolation.py`.

**Interfaces:** Imports only existing production symbols in this first version. Imports `installed_offline_ptt` as the fixture, `_seed_installed_timer`, `_installed_timer_snapshot`, `_assert_installed_resources_released` from Task 1. This stage must run before production edits and before any tests that import the new guard.

- [ ] Create the file with this complete initial content.

```python
from __future__ import annotations

import asyncio
from typing import Any

import pytest
from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
from tuntun_core.bootstrap import installed_live_cloud_production as installed
from tuntun_core.bootstrap.live_cloud_poc import (
    production_live_cloud_dependencies,
    run_live_cloud_reachy_managed,
)

from tests.integration.test_installed_guest_ptt_offline import (
    _assert_installed_resources_released,
    _installed_timer_snapshot,
    _seed_installed_timer,
)
from tests.integration.test_installed_guest_ptt_offline import (
    installed_offline_ptt as installed_offline_ptt,
)


def _installed_attempt(state: Any) -> BaseException | None:
    dependencies = production_live_cloud_dependencies()

    async def attempt() -> BaseException | None:
        preexisting = asyncio.all_tasks()
        caught: BaseException | None = None
        try:
            await run_live_cloud_reachy_managed(
                dependencies, runtime=ReachyA05TalkRuntime(state.repository), turns=1
            )
        except BaseException as error:
            caught = error
        _assert_installed_resources_released(state, preexisting)
        return caught

    return asyncio.run(attempt())


@pytest.mark.parametrize("timer_state", ("overdue", "future", "announcing"))
@pytest.mark.parametrize("scope", ("installed-owner", "other-subject", "other-household"))
def test_installed_pending_timer_rejected_before_start_without_mutation(
    installed_offline_ptt: Any, timer_state: str, scope: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(
        state, timer_state,
        other_household=scope == "other-household",
        other_subject=scope == "other-subject",
    )
    before = _installed_timer_snapshot(state)
    assert before[0] and before[1]

    error = _installed_attempt(state)

    # Durable comparison first: an overdue claim or announcing recovery cannot
    # hide behind a later startup failure with an apparently suitable code.
    assert _installed_timer_snapshot(state) == before
    assert type(error) is PermissionError
    assert str(error) == "installed_guest_ptt_timer_conflict"
    assert error.__cause__ is None
    assert state.containers == []
    assert len(state.built_containers) == len(state.core_leases) == 1
    assert state.built_containers[0].core_process_lease is state.core_leases[0]
    assert state.background_tasks == []
    assert state.factories == state.clients == state.transports == state.requests == []
    assert state.presentations == state.decisions == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
```

Run only the following command for this stage; missing method/import/collection errors are not acceptable RED:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py::test_installed_pending_timer_rejected_before_start_without_mutation --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected on unchanged production: behavioral failures because startup consumes/recoveries change pending timer rows and/or the installed turn starts instead of returning the closed conflict. The future case must fail on the absence of conflict even when no timer becomes due during the short rehearsal. Record exact failures, not an assumed count. The already verified current ordinary offline rehearsal remains a useful control, but does not waive this RED.

## Task 3: Accepted empty/terminal histories still complete the full rehearsal

**Files:** Modify `tests/integration/test_installed_guest_ptt_offline.py` after production implementation is released.

**Interfaces:** Uses the unchanged `_rehearse_installed_guest_turn`, the Task 1 helpers, real `ProductionContainer` and timer/profile observations. No successful inner runtime or voice turn is mocked.

- [ ] Add this helper after the Task 1 helpers. It observes the existing fixture wrappers by saving their current values. It never substitutes a successful start, provider response, admission or voice operation.

```python
def _observe_guest_timer_profile(state: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    original_start = container_module.ProductionContainer.start
    original_open = installed.OpenAILiveVoiceTurnFactory.open
    original_build_timer = container_module.build_sqlcipher_timer_runtime
    timer_builds: list[Any] = []
    state.timer_profile_checks = []

    def build_timer(*args: Any, **kwargs: Any) -> Any:
        timer_builds.append(args)
        return original_build_timer(*args, **kwargs)

    def require_profile(container: Any, stage: str) -> None:
        _assert_installed_lease_held(state, container)
        assert container.timer_runtime is None and container.timer_lifecycle is None
        assert container.readiness_dependencies == (
            container.identity_lifecycle, container.budget_lifecycle,
        )
        registry = container.action_memory.action_provider_registry
        assert not ({"timer.create", "timer.cancel"} & registry.action_names())
        for action in ("timer.create", "timer.cancel"):
            with pytest.raises(PermissionError, match="^action_provider_not_registered$"):
                registry.get(action)
        probes = container.require_operational_views().health._probes
        assert not any(getattr(probe, "component", None) == "scheduler" for probe in probes)
        with pytest.raises(RuntimeError, match="^offline_stack_runtime_unavailable$"):
            container._build_default_offline_stack(
                identity=installed._GuestOnlyIdentity(), model_registry=None, asr_decoder=None,
                confirmation_prompt_player=None, confirmation_responses=None,
            )
        assert timer_builds == []
        assert not any(
            task.get_name() == "timer-announcement-coordinator"
            for task in asyncio.all_tasks()
        )
        state.timer_profile_checks.append(stage)

    async def start(container: Any) -> None:
        require_profile(container, "before_start")
        await original_start(container)
        require_profile(container, "after_start")

    async def open_voice(factory: Any, **kwargs: Any) -> Any:
        require_profile(state.built_containers[0], "voice_open")
        return await original_open(factory, **kwargs)

    monkeypatch.setattr(container_module, "build_sqlcipher_timer_runtime", build_timer)
    monkeypatch.setattr(container_module.ProductionContainer, "start", start)
    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
```

- [ ] Replace only the decorator/signature and opening lines of `test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities` with the following. Retain its full existing success, SQL ledger/receipt, frame/safety, provider-request and cleanup assertions.

```python
@pytest.mark.parametrize("timer_history", ("empty", "announced", "cancelled", "missed"))
def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
    timer_history: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, timer_history)
    timer_before = _installed_timer_snapshot(state)
    _observe_guest_timer_profile(state, monkeypatch)
    outcomes = _rehearse_installed_guest_turn(state)
    assert _installed_timer_snapshot(state) == timer_before
    assert state.timer_profile_checks == ["before_start", "after_start", "voice_open"]
    assert len(state.built_containers) == len(state.core_leases) == 1
```

- [ ] Within that same existing success test, replace its `sessions` query with this one. It identifies the one actual Guest session while preserving the deliberately seeded closed owner session as timer history.

```python
            sessions = connection.exec_driver_sql(
                "SELECT * FROM sessions WHERE speaker_subject_id IS NULL"
            ).mappings().all()
```

- [ ] Inside the existing HTTP response branch for `/v1/responses`, directly after the model/store assertion, add the actual outgoing tool-free assertion:

```python
            assert body.get("tools", []) == []
            assert body.get("tool_choice", "none") == "none"
```

These assertions concern the sent request, not the synthetic response's `tools` field. If the SDK intentionally omits either optional field, the default still checks the wire-level absence of tools.

## Task 4: Actual SQL guard ordering, faults and cancellation

**Files:** Extend `tests/integration/test_installed_guest_ptt_timer_isolation.py`.

**Interfaces:** Uses Task 2 `_installed_attempt`, real `AsyncUnitOfWorkFactory`/`AsyncUnitOfWork`/`UnitOfWork`, the agreed installed guard, and the actual lease. This code is added after the behavioral RED is captured; the RED command remains valid.

- [ ] Add these imports to the focused module.

```python
import threading

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap import container as container_module

from tests.integration.test_installed_guest_ptt_offline import (
    _assert_installed_lease_held,
)
```

- [ ] Append this complete observer and original-release assertion. It records the one actual UoW only while the production guard runs, and proves the original is natively released before `container.start`, in the original owning task. After a fault, the assertion in `finally` observes release before managed container/storage shutdown.

```python
def _observe_timer_guard(state: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    from types import SimpleNamespace

    observation = SimpleNamespace(active=False, originals=[], events=[], owner=None)
    original_guard = installed._require_no_pending_timer_announcements
    original_factory_call = AsyncUnitOfWorkFactory.__call__
    original_start = container_module.ProductionContainer.start

    def factory_call(factory: AsyncUnitOfWorkFactory) -> AsyncUnitOfWork:
        original = original_factory_call(factory)
        if observation.active and factory is state.accesses[-1].uow_factory:
            observation.originals.append(original)
        return original

    async def guard(*, access: Any, container: Any) -> None:
        assert access is state.accesses[-1]
        assert access.uow_factory is container.task1_identity.uow_factory
        assert container is state.built_containers[-1]
        assert state.containers == []
        assert state.requests == state.factories == []
        _assert_installed_lease_held(state, container)
        observation.owner = asyncio.current_task()
        observation.events.append("guard_enter")
        observation.active = True
        try:
            await original_guard(access=access, container=container)
        finally:
            observation.active = False
            assert asyncio.current_task() is observation.owner
            assert len(observation.originals) == 1
            _assert_guard_original_released(observation.originals[0])
            _assert_installed_lease_held(state, container)
            observation.events.append("guard_released")

    async def start(container: Any) -> None:
        assert observation.events == ["guard_enter", "guard_released"]
        _assert_guard_original_released(observation.originals[0])
        _assert_installed_lease_held(state, container)
        observation.events.append("container_start")
        await original_start(container)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", factory_call)
    monkeypatch.setattr(installed, "_require_no_pending_timer_announcements", guard)
    monkeypatch.setattr(container_module.ProductionContainer, "start", start)
    return observation


def _assert_guard_original_released(original: AsyncUnitOfWork) -> None:
    outcome = original.transaction_outcome
    assert outcome is not None
    assert outcome.state == "rolled_back" and outcome.exit_complete
    assert original.terminal_release_complete
    assert original._sync is None
    assert original._task_owner is None
    assert not original._owns_lock and not original._owner_claimed
    assert not original._transaction_lock.locked()


def test_installed_timer_absence_checked_under_exact_lease_before_start(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)
    assert _installed_attempt(state) is None
    assert observation.events == ["guard_enter", "guard_released", "container_start"]
    assert _installed_timer_snapshot(state) == before
    assert len(state.requests) == 3


def test_installed_pending_timer_releases_guard_original_before_managed_cleanup(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, "announcing")
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)

    error = _installed_attempt(state)

    assert type(error) is PermissionError
    assert str(error) == "installed_guest_ptt_timer_conflict"
    assert observation.events == ["guard_enter", "guard_released"]
    assert state.containers == state.background_tasks == []
    assert state.requests == state.factories == []
    assert _installed_timer_snapshot(state) == before
```

- [ ] Append the failure matrix below. The read and cancellation faults run inside the actual SQL worker. Rollback faults occur after the real rollback, so their only effect is the observable exception; the guard still must deny. Release faults interrupt the native final release stage once and require the production helper to close the same original before returning. `cancel_release` and `read_release` additionally verify that a secondary fault does not replace the primary.

```python
class _PrivateTimerFault(Exception):
    pass


@pytest.mark.parametrize(
    "fault", ("read", "rollback", "release", "cancel", "cancel_release", "read_release")
)
def test_installed_timer_guard_fault_denies_and_releases_original(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch, fault: str,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)
    original_sql = UnitOfWork.exec_driver_sql
    original_rollback = AsyncUnitOfWork.rollback
    original_release = AsyncUnitOfWork._release_result_sources_after_unlock
    original_run_sync = AsyncUnitOfWork.run_sync
    read_entered = threading.Event()
    release_read = threading.Event()
    cancellations: list[asyncio.Task[Any]] = []
    counters = {"read": 0, "rollback": 0, "release_fault": 0, "cancel": 0}

    def target(original: AsyncUnitOfWork) -> bool:
        return observation.active and original in observation.originals

    def sql(db: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        result = original_sql(db, statement, parameters)
        normalized = " ".join(statement.lower().split())
        if observation.active and "from timers" in normalized:
            assert normalized.startswith("select exists(")
            assert tuple(parameters) == ("scheduled", "announcing")
            counters["read"] += 1
            if fault.startswith("read"):
                raise _PrivateTimerFault("private SQL fault detail")
            if fault.startswith("cancel"):
                read_entered.set()
                assert release_read.wait(2), "synthetic timer read was not released"
        return result

    async def cancel_when_read_started(owner: asyncio.Task[Any]) -> None:
        try:
            async with asyncio.timeout(2):
                while not read_entered.is_set():
                    await asyncio.sleep(0)
            counters["cancel"] += 1
            owner.cancel()
        finally:
            release_read.set()

    async def run_sync(original: AsyncUnitOfWork, operation: Any) -> Any:
        if target(original) and fault.startswith("cancel") and not cancellations:
            owner = asyncio.current_task()
            assert owner is observation.owner and owner is not None
            cancellations.append(asyncio.create_task(cancel_when_read_started(owner)))
        return await original_run_sync(original, operation)

    async def rollback(original: AsyncUnitOfWork) -> None:
        await original_rollback(original)
        if target(original):
            counters["rollback"] += 1
            if fault == "rollback" and counters["rollback"] == 1:
                raise _PrivateTimerFault("private rollback fault detail")

    def release(original: AsyncUnitOfWork) -> None:
        if target(original) and "release" in fault and counters["release_fault"] == 0:
            counters["release_fault"] += 1
            raise _PrivateTimerFault("private release fault detail")
        original_release(original)

    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", sql)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", run_sync)
    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
    monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", release)

    error = _installed_attempt(state)

    assert counters["read"] == 1
    if fault.startswith("cancel"):
        assert isinstance(error, asyncio.CancelledError)
        assert counters["cancel"] == 1
        assert all(task.done() and task.exception() is None for task in cancellations)
    else:
        assert type(error) is PermissionError
        assert str(error) == "installed_live_cloud_composition_unavailable"
        assert error.__cause__ is None
    assert error is not None
    if "release" in fault:
        assert counters["release_fault"] == 1
    if fault in {"cancel_release", "read_release"}:
        assert getattr(error, "__notes__", ())
    public_diagnostics = str(error) + repr(getattr(error, "__notes__", ()))
    assert "private" not in public_diagnostics and str(state.database) not in public_diagnostics
    assert observation.events == ["guard_enter", "guard_released"]
    assert state.containers == state.background_tasks == []
    assert state.factories == state.requests == state.clients == state.transports == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
    assert _installed_timer_snapshot(state) == before
```

The cancellation helper is an owned test task and must already be done when `_installed_attempt` performs its live-loop task-leak assertion. The guard observer's release assertion intentionally precedes access closure, so closing the whole factory cannot make an unreleased original appear acceptable. A test that hangs/fails because the original remains owned must be fixed in the ownership path, not by deleting these checks.

- [ ] Append construction failure/cancellation coverage. The selected construction seam follows the actual `ProductionContainer.__init__`, after the lease is acquired. It is a failure injection, never a successful composition stub.

```python
@pytest.mark.parametrize("cancel", (False, True), ids=("exception", "cancellation"))
def test_installed_container_construction_failure_releases_exact_lease(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch, cancel: bool,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    failure: BaseException = (
        asyncio.CancelledError() if cancel else _PrivateTimerFault("synthetic construction failure")
    )

    def fail_operational_views(*args: Any, **kwargs: Any) -> Any:
        assert len(state.built_containers) == len(state.core_leases) == 1
        _assert_installed_lease_held(state, state.built_containers[0])
        raise failure

    monkeypatch.setattr(container_module, "build_production_operational_views", fail_operational_views)
    error = _installed_attempt(state)

    assert error is failure
    assert len(state.core_leases) == len(state.built_containers) == 1
    assert state.containers == state.background_tasks == []
    assert state.factories == state.clients == state.transports == state.requests == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
    assert _installed_timer_snapshot(state) == before
```

## Task 5: Closed profile and ordinary production contract

**Files:** `tests/unit/poc/test_installed_live_cloud_production.py`; `tests/integration/identity/test_production_container_wiring.py`.

- [ ] In the unit composer file, add `import inspect` and append this small source-contract check. This supplements behavioral tests; it is not their substitute.

```python
def test_installed_ptt_composer_uses_closed_profile_without_placeholder_player() -> None:
    source = inspect.getsource(installed_production._InstalledProviderFreeRuntime.start)
    assert "ProductionContainer.build_guest_ptt(" in source
    assert "ProductionContainer.build(" not in source
    assert "timer_prompt_player" not in source
    assert "FixedPromptPlayer(" not in source
    assert not hasattr(installed_production, "_UnavailableFixedPromptSink")
```

- [ ] In the production wiring file, add the following import and test. This test's helper contracts were read fully: `_application_paths`, `_price_catalog`, `_budget_evidence`, `_provider_defaults_path`, `migrated_sqlcipher_engine`, `_ReachyStartupSafety`, `StaticTask1IdentityKeyProvider`, and the installed synthetic runtime-identity context. No fixture with a fabricated successful identity/voice pipeline is introduced.

```python
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority


def test_guest_ptt_builder_has_closed_signature() -> None:
    parameters = inspect.signature(ProductionContainer.build_guest_ptt).parameters
    assert set(parameters) == {
        "reachy", "sqlcipher_uow_factory", "task1_identity_key_provider", "clock",
        "price_catalog", "budget_evidence", "provider_defaults_path",
    }
    assert all(parameter.kind is inspect.Parameter.KEYWORD_ONLY for parameter in parameters.values())
    assert all(parameter.default is inspect.Parameter.empty for parameter in parameters.values())
    ordinary = inspect.signature(ProductionContainer.build).parameters
    assert ordinary["timer_prompt_player"].default is inspect.Parameter.empty


@pytest.mark.asyncio
@pytest.mark.parametrize("authority_kind", ("exact", "duck", "subclass"))
async def test_guest_ptt_builder_requires_exact_authority(
    migrated_sqlcipher_engine, clock, tmp_path: Path, authority_kind: str,
) -> None:
    class DerivedAuthority(ReachyLivePttSafetyAuthority):
        pass

    authority = {
        "exact": ReachyLivePttSafetyAuthority,
        "duck": _ReachyStartupSafety,
        "subclass": DerivedAuthority,
    }[authority_kind]()
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    application_paths = _application_paths(tmp_path)
    production = None
    try:
        with installed_test_production_openai_runtime_identity(container_module, application_paths):
            kwargs = dict(
                reachy=authority,
                sqlcipher_uow_factory=factory,
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=clock,
                price_catalog=_price_catalog(),
                budget_evidence=_budget_evidence(clock),
                provider_defaults_path=_provider_defaults_path(tmp_path),
            )
            if authority_kind != "exact":
                with pytest.raises(TypeError):
                    ProductionContainer.build_guest_ptt(**kwargs)
                return
            production = ProductionContainer.build_guest_ptt(**kwargs)
        assert production.timer_runtime is None and production.timer_lifecycle is None
        assert production.task1_identity.uow_factory is factory
        assert production.startup_turn_recovery.process_lease is production.core_process_lease
        assert production.readiness_dependencies == (
            production.identity_lifecycle, production.budget_lifecycle,
        )
        assert production.action_memory.action_provider_registry.action_names() == (
            PRODUCTION_ACTION_PROVIDER_NAMES - {"timer.create", "timer.cancel"}
        )
        assert not any(
            getattr(probe, "component", None) == "scheduler"
            for probe in production.require_operational_views().health._probes
        )
    finally:
        if production is not None:
            await production.stop()
        await factory.aclose()
```

- [ ] Strengthen the existing ordinary invalid-player test by adding a `player` parameter, without altering its real construction or cleanup. Its exact changes are:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("player", (None, object()), ids=("null", "wrong-object"))
async def test_production_build_fails_closed_before_timer_provider_without_prompt_player(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    player,
) -> None:
```

And replace its `timer_prompt_player=object(),` argument with:

```python
                timer_prompt_player=player,
```

- [ ] In existing `test_production_container_exposes_timer_runtime_and_startup_readiness`, directly after the exact lifecycle type assertion add:

```python
        assert production.timer_lifecycle.runtime is production.timer_runtime
        scheduler_probes = [
            probe for probe in production.require_operational_views().health._probes
            if getattr(probe, "component", None) == "scheduler"
        ]
        assert len(scheduler_probes) == 1
        assert scheduler_probes[0].dependencies == (production.timer_lifecycle,)
```

And directly after the existing post-start `production.timer_lifecycle.require_ready()` add:

```python
        assert (await scheduler_probes[0].snapshot()).status == "healthy"
```

Keep every existing timer registration, default offline stack, lifecycle order, parameter binding, and provider operation assertion. The ordinary due-playback, interrupted recovery, receipt binding and ambiguity/no-replay tests below remain mandatory controls.

## Task 6: Execute bounded verification after implementation release

- [ ] Run the focused behavioral RED command in Task 2 first against unchanged production and retain the exact failure evidence.
- [ ] After production changes and all GREEN-stage test edits, format only touched Python files and run checks in the existing venv. These commands are a future execution handoff, not actions taken by this source-only preparation.

```sh
.venv/bin/python -m ruff format apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/test_installed_guest_ptt_timer_isolation.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py
.venv/bin/python -m mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py tests/unit/poc/test_installed_live_cloud_production.py tests/integration/identity/test_production_container_wiring.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m pytest -q tests/integration/timers tests/unit/timers tests/unit/actions/test_timer_action_provider.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Expected: no new formatter/lint/type failures; all selected regressions pass, including exact timer+audit preservation and live-loop cleanup observations. Capture existing warnings rather than suppressing them. If a baseline static error exists, report its exact pre-existing identity and compare the touched-file result; do not silently waive new errors.

- [ ] Repeat only the focused isolation module once if the first run passes, because its cancellation/worker synchronization needs a second observation after first execution. Do not repeat the whole suite without a new failure/change.

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

- [ ] Independent review checks the changed production signatures, exact authority, single private shared builder, pre-start guard, rollback/native release and original-error preservation against this artifact and the design. It must inspect actual final source, not merely successful test output.

## Coverage and interpretation

- Overdue/future/genuinely claimed announcing, current owner/other subject in the same household/other household: Task 2; byte-for-byte SQL value snapshots include all timer columns and every timer audit row.
- Empty and all legitimate terminal states: Task 3 retains the complete existing one-turn rehearsal and adds timer/profile/lease evidence. In this schema the completed timer state is spelled `announced`.
- No runtime, lifecycle, provider, readiness dependency, scheduler probe, timer task or default timer offline stack: Tasks 3 and 5. The task collection is inspected while the loop is alive; `asyncio.run` cleanup is not accepted as proof.
- Exactly one actual lease held before guard and during accepted PTT, successor can acquire only after managed stop: Tasks 1, 3 and 4.
- Real same original/UoW release on read fault, rollback fault, one-shot release fault, owning-task cancellation and combined primary/secondary fault: Task 4.
- Construction exception and cancellation release both lease and access without external work: Task 4.
- Ordinary required non-null player, exact runtime/lifecycle identity, timer provider, scheduler readiness, offline stack, due playback, interrupted recovery, receipt binding and no replay: Task 5 plus unchanged timer integration/unit controls in Task 6.
- Guest mutation denial remains covered by the existing actual action-authority/guest tests; the new outgoing request assertion verifies this installed path stays tool-free. No test adds a timer action or changes policy authorization.

This artifact has not executed tests, Python, statics, production edits, test edits, or external actions. Root must inspect its complete code before releasing one source/runtime owner.
