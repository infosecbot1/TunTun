from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

from tests.fixtures import owner_lockout_custody as owner_custody
from tests.fixtures import search_subject_capture as captures


def _api(name):
    value = getattr(owner_custody, name, None)
    assert callable(value), f"process-only custody API missing: {name}"
    return value


@pytest.fixture
def model(monkeypatch):
    # Control-flow models only: never acquire an fd, engine, executor or UoW.
    state = SimpleNamespace(events=[], fault=None, lease=None, custody=None)

    class RecordingLease:
        def __init__(self, path):
            self.path = path
            self._held = True
            self.registration = SimpleNamespace(stage="held", failure=None)

        @classmethod
        def acquire(cls, path):
            state.events.append("lease.acquire")
            if state.fault == "acquire":
                raise RuntimeError("modeled_unreturned_acquisition_uncertainty")
            state.lease = cls(path)
            return state.lease

        def require_held(self):
            if not self._held or self.registration.stage != "held":
                raise RuntimeError("modeled_lease_not_held")

        def release_after_shutdown(self):
            state.events.append("lease.release")
            self.require_held()
            assert sum(event.startswith("unlink:") for event in state.events) == 3
            if state.fault == "release":
                self.registration.stage = "release_failed"
                self.registration.failure = RuntimeError("modeled_release_uncertainty")
                raise self.registration.failure
            self.registration.stage = "released"
            self._held = False

        def _registered_original(self):
            return self.registration

    class RecordingFactory:
        def __init__(self):
            self._closed = False
            self.terminal_cleanup_quarantined = False
            self._publisher_quarantine = None
            self._active_owner = None
            self._transaction_lock = SimpleNamespace(locked=lambda: False)

        def __call__(self):
            raise AssertionError("no-native control test attempted an original")

        async def aclose(self):
            state.events.append("factory.aclose")
            if state.fault == "shutdown":
                raise RuntimeError("modeled_factory_shutdown_failure")
            self._closed = True

    class RecordingBinding:
        def __init__(self, *, lease, factory, database, epoch):
            state.events.append("binding.construct")
            lease.require_held()
            self._lease, self._factory = lease, factory
            self._database, self._epoch = database, epoch

    class RecordingEngine:
        pool = object()

        def dispose(self):
            state.events.append("engine.dispose")
            for item in state.custody["engines"]:
                if item["engine"] is self:
                    item["disposed"] = True

    def observe(custody):
        custody["patch"] = SimpleNamespace(undo=lambda: state.events.append("patch.undo"))

    def unlink(path, *, missing_ok=False):
        assert missing_ok is True
        assert path in state.custody["paths"]
        if state.lease is not None:
            state.lease.require_held()
        state.events.append(f"unlink:{path.name}")
        if state.fault == "unlink":
            raise RuntimeError("modeled_unlink_failure")

    monkeypatch.setattr(owner_custody, "OWNER_LOCKOUT_CUSTODY", [])
    monkeypatch.setattr(owner_custody, "_observe_owner_allocations", observe)
    monkeypatch.setattr(owner_custody, "_registry_snapshot", lambda path: None)
    monkeypatch.setattr(owner_custody, "CoreProcessLease", RecordingLease, raising=False)
    monkeypatch.setattr(owner_custody, "AsyncUnitOfWorkFactory", RecordingFactory)
    monkeypatch.setattr(owner_custody, "_SearchProcessBinding", RecordingBinding, raising=False)
    monkeypatch.setattr(Path, "unlink", unlink)
    custody = owner_custody.new_owner_custody(Path("/no-native-owner-custody/state.db"))
    state.custody = custody
    custody["dispatch"] = SimpleNamespace(exit_code=0)

    def install_runtime():
        state.events.append("main_engine.construct")
        if state.lease is not None:
            state.lease.require_held()
        owner_custody.observe_owner_engine(custody, RecordingEngine())
        factory = RecordingFactory()
        custody["factory"], custody["factory_initialized"] = factory, True
        return factory

    state.install_runtime = install_runtime
    return state


@pytest.mark.asyncio
async def test_existing_custody_path_never_acquires_search_inputs(model):
    model.install_runtime()
    await owner_custody.close_owner_custody(model.custody, None)
    assert "search" not in model.custody
    assert model.events == [
        "main_engine.construct",
        "factory.aclose",
        "engine.dispose",
        "patch.undo",
        "unlink:state.db",
        "unlink:state.db-wal",
        "unlink:state.db-shm",
    ]
    assert owner_custody.OWNER_LOCKOUT_CUSTODY == []


@pytest.mark.asyncio
async def test_search_process_inputs_keep_lease_through_exact_unlink(model):
    _api("acquire_owner_search_inputs")(model.custody)
    factory = model.install_runtime()
    view = _api("bind_owner_search_inputs")(model.custody, factory)
    assert view.uow_factory is factory
    assert view.lease is model.lease
    assert view.binding is model.custody["search"]["binding"]
    assert view.epoch is model.custody["search"]["epoch"]
    assert type(view.epoch) is UUID and view.epoch.int != 0
    assert not hasattr(view, "additional_cleanup_tasks")
    assert not hasattr(view, "additional_cleanup_errors")
    with pytest.raises(RuntimeError, match="owner_fixture_search_capture_unsupported"):
        _ = view.factory
    await owner_custody.close_owner_custody(model.custody, None)
    assert model.events == [
        "lease.acquire",
        "main_engine.construct",
        "binding.construct",
        "factory.aclose",
        "engine.dispose",
        "patch.undo",
        "unlink:state.db",
        "unlink:state.db-wal",
        "unlink:state.db-shm",
        "lease.release",
    ]
    assert model.custody["search"]["stage"] == "released"
    assert model.lease.registration.stage == "released"
    assert model.lease._held is False
    assert owner_custody.OWNER_LOCKOUT_CUSTODY == []


@pytest.mark.asyncio
async def test_unreturned_search_acquisition_retains_attempt_without_tail_work(model):
    model.fault = "acquire"
    with pytest.raises(RuntimeError, match="modeled_unreturned_acquisition_uncertainty") as raised:
        _api("acquire_owner_search_inputs")(model.custody)
    primary = raised.value
    search = model.custody["search"]
    assert search["lease"] is None and search["stage"] == "acquire_failed"
    assert search["acquisition_error"] is primary
    await owner_custody.close_owner_custody(model.custody, primary)
    assert model.custody["primary"] is primary
    assert model.custody["engine"] is None and model.custody["factory"] is None
    assert model.events == ["lease.acquire"]
    assert [model.custody] == owner_custody.OWNER_LOCKOUT_CUSTODY
    assert model.custody["errors"][0] is primary
    assert primary.__notes__ == ["owner_fixture_cleanup_retained:RuntimeError"]


@pytest.mark.asyncio
@pytest.mark.parametrize("partial", ("before_engine", "before_view"))
async def test_partial_process_only_setup_still_uses_original_cleanup(model, monkeypatch, partial):
    _api("acquire_owner_search_inputs")(model.custody)
    primary = RuntimeError("modeled_setup_failure")
    if partial == "before_view":
        factory = model.install_runtime()

        def reject_view(**kwargs):
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(owner_custody, "_OwnerSearchProcessInputs", reject_view)
            with pytest.raises(RuntimeError, match="modeled_setup_failure") as raised:
                _api("bind_owner_search_inputs")(model.custody, factory)
            assert raised.value is primary
        assert model.custody["search"]["binding"] is not None
    assert model.custody["search"]["view"] is None
    await owner_custody.close_owner_custody(model.custody, primary)
    assert model.custody["primary"] is primary
    assert model.custody["errors"] == []
    assert model.events[-4:] == [
        "unlink:state.db",
        "unlink:state.db-wal",
        "unlink:state.db-shm",
        "lease.release",
    ]
    assert model.custody["search"]["stage"] == "released"
    assert owner_custody.OWNER_LOCKOUT_CUSTODY == []


@pytest.mark.asyncio
@pytest.mark.parametrize("obstruction", ("original", "completed_unsupported", "retained_error"))
async def test_search_gate_rejects_unproved_or_unsupported_roots(model, obstruction):
    _api("acquire_owner_search_inputs")(model.custody)
    factory = model.install_runtime()
    _api("bind_owner_search_inputs")(model.custody, factory)
    if obstruction == "original":
        model.custody["originals"].append((SimpleNamespace(terminal_release_complete=False), None))
        reason = "owner_fixture_original_release_incomplete"
    elif obstruction == "completed_unsupported":
        # This is an explicit unsupported-use record, not a fake completed task
        # accepted as proof. Even apparently completed entries are rejected.
        model.custody["search"]["unsupported_roots"].append(SimpleNamespace(done=True))
        reason = "owner_fixture_search_unsupported_use_retained"
    else:
        model.custody["errors"].append(RuntimeError("modeled_retained_error"))
        reason = "modeled_retained_error"
    with pytest.raises(RuntimeError, match=reason):
        await owner_custody.close_owner_custody(model.custody, None)
    assert model.events == ["lease.acquire", "main_engine.construct", "binding.construct"]
    assert model.lease._held is True
    assert [model.custody] == owner_custody.OWNER_LOCKOUT_CUSTODY


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ("shutdown", "unlink", "release"))
async def test_search_tail_failure_preserves_custody_and_never_retries(model, failure):
    _api("acquire_owner_search_inputs")(model.custody)
    factory = model.install_runtime()
    _api("bind_owner_search_inputs")(model.custody, factory)
    model.fault = failure
    reason = {
        "shutdown": "modeled_factory_shutdown_failure",
        "unlink": "modeled_unlink_failure",
        "release": "modeled_release_uncertainty",
    }[failure]
    with pytest.raises(RuntimeError, match=reason):
        await owner_custody.close_owner_custody(model.custody, None)
    assert [model.custody] == owner_custody.OWNER_LOCKOUT_CUSTODY
    assert model.custody["errors"]
    if failure == "shutdown":
        assert "engine.dispose" not in model.events
        assert "patch.undo" not in model.events
    elif failure == "unlink":
        assert model.events[-1] == "unlink:state.db"
    else:
        assert model.events[-1] == "lease.release"
        assert model.custody["search"]["stage"] == "release_failed"
        assert model.lease.registration.stage == "release_failed"
    assert model.events.count("lease.release") == (1 if failure == "release" else 0)
    assert model.lease._held is True


@pytest.mark.asyncio
@pytest.mark.parametrize("entry", ("new_subject", "existing_subject", "series"))
async def test_process_only_view_denies_real_capture_entries_before_side_effects(
    monkeypatch, entry
):
    # Negative inputs only. No placeholder ever reaches a successful authority,
    # capture, session or original constructor.
    view_type = _api("_OwnerSearchProcessInputs")
    view = view_type(
        uow_factory=object(),
        database=Path("/no-native-owner-custody/state.db"),
        lease=object(),
        epoch=UUID("11111111-1111-4111-8111-111111111111"),
        binding=object(),
    )
    roots = (
        captures._CAPTURE_FIXTURE_CUSTODY,
        captures._CAPTURE_SERIES_CUSTODY,
        captures._BORROWED_CAPTURE_CUSTODY,
    )
    before = tuple(tuple(id(value) for value in root) for root in roots)

    def reject_session(*args, **kwargs):
        raise AssertionError("capture entry passed the process-only denial")

    monkeypatch.setattr(captures, "SessionManager", reject_session)
    kwargs = dict(database=view, clock=object(), bridge=object(), tracker=object(), originals=[])
    with pytest.raises(RuntimeError, match="owner_fixture_search_capture_unsupported"):
        if entry == "new_subject":
            await captures.prepare_search_subject_capture(**kwargs, admission=object())
        elif entry == "existing_subject":
            await captures.prepare_existing_search_subject_capture(
                **kwargs,
                admission=object(),
                subject_id=object(),
                profile_source=object(),
                consent_evidence=object(),
                expected_display_label=object(),
            )
        else:
            captures.SearchCaptureSeries(**kwargs)
    assert tuple(tuple(id(value) for value in root) for root in roots) == before
