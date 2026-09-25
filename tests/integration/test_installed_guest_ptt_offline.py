"""One installed guest turn with real authorities and offline physical boundaries."""

from __future__ import annotations

import ast
import asyncio
import hashlib
import json
import shutil
import socket
import stat
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.poc.framing import (
    AckPayload,
    ControlFrame,
    ControlKind,
    ErrorPayload,
    PcmFrame,
    PttControl,
    PttErrorReason,
    PttInputMode,
    PttSessionOutcome,
)
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.keychain.provider import SECRET_IDS
from tuntun_core.adapters.openai import client as openai_client
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap import container as container_module
from tuntun_core.bootstrap import installed_live_cloud_production as installed
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.bootstrap.live_cloud_poc import (
    live_cloud_talk_gate_available,
    production_live_cloud_dependencies,
    run_live_cloud_reachy_managed,
)
from tuntun_core.bootstrap.timers import build_sqlcipher_timer_runtime
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.domain.timer import TimerCancel, TimerCreate
from tuntun_core.resources import live_cloud_bundle
from tuntun_core.services.actions.parameter_binding import (
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_core.services.identity.runtime import _TASK1_SECRET_MATERIAL_SLOTS
from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    openai_speech_activation_snapshot_uuid,
)
from tuntun_core.services.providers.tts_activation import (
    bind_cloud_stt_activation_evidence,
    bind_cloud_tts_activation_evidence,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_edge.poc.reachy_ptt import ReachyPttSession
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.openai_runtime_identity import (
    TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
)
from tuntun_testing.openai_runtime_identity import (
    installed_test_production_openai_runtime_identity,
)

from tests.fixtures import offline_reachy_ptt as boundary_module
from tests.fixtures import reachy_a05_commissioning as commissioning
from tests.fixtures.offline_reachy_ptt import (
    InMemoryPttProcess,
    _BoundaryEdgeTransport,
    install_offline_ptt_boundary,
)
from tests.integration.providers.test_route_authorization_once import _openai_review
from tests.integration.providers.test_sql_cloud_activation_evidence_store import (
    _cloud_stt_evidence,
    _cloud_tts_evidence,
)
from tests.integration.test_installed_live_cloud_context_sql import (
    DEVICE_ID,
    HOUSEHOLD_ID,
    OWNER_ID,
    _seed_installed_scope,
)

NOW = datetime(2026, 9, 20, 4, tzinfo=UTC)
PURPOSES = ["cloud_stt", "cloud_reasoning", "cloud_tts"]
DATABASE_KEY = bytes([1]) * 32


def _control_summary(frame: ControlFrame) -> tuple[str, str | None]:
    payload = frame.control.payload
    reason = payload.reason_code.value if isinstance(payload, ErrorPayload) else None
    return frame.control.kind.value, reason


@pytest.mark.parametrize("kind", [ControlKind.ERROR, ControlKind.ABORT])
def test_ptt_failure_diagnostics_preserve_the_payload_reason(kind: ControlKind) -> None:
    control = (
        PttControl.error(uuid4(), PttErrorReason.SESSION_TIMEOUT)
        if kind is ControlKind.ERROR
        else PttControl.abort(uuid4(), PttErrorReason.SESSION_TIMEOUT)
    )
    frame = ControlFrame(turn_id=control.turn_id, sequence=1, control=control)
    assert _control_summary(frame) == (kind.value, "session_timeout")


def test_ptt_failure_diagnostics_omit_non_error_payloads() -> None:
    control = PttControl.session_open(uuid4(), PttInputMode.CORE_TERMINAL_TOGGLE)
    frame = ControlFrame(turn_id=control.turn_id, sequence=1, control=control)
    assert _control_summary(frame) == ("session_open", None)


@pytest.fixture
def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    def deny_external(*args: object, **kwargs: object) -> Any:
        raise AssertionError("offline rehearsal attempted external I/O")

    for name in ("connect", "connect_ex", "bind", "listen"):
        monkeypatch.setattr(socket.socket, name, deny_external)
    monkeypatch.setattr(socket, "getaddrinfo", deny_external)
    monkeypatch.setattr(subprocess, "Popen", deny_external)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", deny_external)
    monkeypatch.setattr(asyncio, "create_subprocess_shell", deny_external)
    for name in openai_client._BLOCKED_OPENAI_ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)

    paths = ApplicationPaths.create(tmp_path / "installed-tuntun")
    database = paths.data / "tuntun.db"
    resource_parent = tmp_path / "resources"
    resource_parent.mkdir(mode=0o700)
    # Editable installs lack wheel force-included resources. Reproduce only that
    # private package path from the real build mapping, retaining every byte.
    repository_root = Path(__file__).resolve().parents[2]
    build_hook = ast.parse((repository_root / "apps/core/hatch_build.py").read_text())
    resource_mapping = next(
        ast.literal_eval(node.value)
        for node in build_hook.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "CANONICAL_RESOURCE_FILES"
    )
    package_root = tmp_path / "package" / "tuntun_core"
    for source_relative, target in resource_mapping:
        relative = Path(target.removeprefix("tuntun_core/"))
        assert relative.parts[:2] == ("resources", "live-cloud-poc")
        destination = package_root / relative
        destination.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        source = repository_root / source_relative
        shutil.copyfile(source, destination)
        assert destination.read_bytes() == source.read_bytes()

    def resource_files(package: str) -> Path:
        assert package == "tuntun_core"
        return package_root

    monkeypatch.setattr(live_cloud_bundle, "resource_files", resource_files)
    state = SimpleNamespace(
        paths=paths,
        database=database,
        now=NOW,
        accesses=[],
        containers=[],
        built_containers=[],
        core_leases=[],
        installed_runtimes=[],
        background_tasks=[],
        factories=[],
        transports=[],
        clients=[],
        events=[],
        requests=[],
        presentations=[],
        decisions=[],
        activations=[],
        consent_snapshots=[],
        control_trace=[],
        lifecycle_trace=[],
    )
    trace_origin: float | None = None

    def trace_lifecycle(stage: str) -> None:
        nonlocal trace_origin
        now = asyncio.get_running_loop().time()
        if trace_origin is None:
            trace_origin = now
        state.lifecycle_trace.append((round(now - trace_origin, 6), stage))

    def trace_controls(direction: str, frames: list[ControlFrame | PcmFrame]) -> None:
        nonlocal trace_origin
        now = asyncio.get_running_loop().time()
        if trace_origin is None:
            trace_origin = now
        for frame in frames:
            if isinstance(frame, ControlFrame):
                state.control_trace.append(
                    (
                        round(now - trace_origin, 6),
                        direction,
                        *_control_summary(frame),
                    )
                )

    original_write = InMemoryPttProcess.write
    original_send = _BoundaryEdgeTransport.send

    async def write(process: InMemoryPttProcess, data: bytes) -> None:
        before = len(process.core_frames)
        await original_write(process, data)
        trace_controls("core", process.core_frames[before:])

    async def send(transport: _BoundaryEdgeTransport, frame: bytes) -> None:
        before = len(transport._edge_frames)
        await original_send(transport, frame)
        trace_controls("edge", transport._edge_frames[before:])

    monkeypatch.setattr(InMemoryPttProcess, "write", write)
    monkeypatch.setattr(_BoundaryEdgeTransport, "send", send)
    monkeypatch.setattr(installed._SystemClock, "now", lambda self: state.now)
    monkeypatch.setattr(installed, "_installed_application_root", lambda: paths.root)
    monkeypatch.setattr(installed, "MacOSKeychainSecretProvider", FixtureKeychain)
    monkeypatch.setattr(
        live_cloud_bundle, "_resource_materialization_parent", lambda: resource_parent
    )
    monkeypatch.setattr(
        installed,
        "sys",
        SimpleNamespace(
            stdin=SimpleNamespace(fileno=lambda: 0),
            stdout=SimpleNamespace(fileno=lambda: 1),
        ),
    )

    class YesPrompt:
        def __init__(self, *, input_fd: int, output_fd: int) -> None:
            assert (input_fd, output_fd) == (0, 1)

        async def present(self, *, purpose: str, text: str) -> None:
            assert text and "OpenAI" in text
            state.presentations.append(purpose)

        async def decide(self, *, purpose: str, text: str) -> str:
            assert text and state.presentations[-1] == purpose
            state.decisions.append(purpose)
            state.now += timedelta(seconds=1)
            return "yes"

    monkeypatch.setattr(installed, "PosixLocalGuestDisclosurePrompt", YesPrompt)
    original_access = installed._build_installed_access

    async def build_access(**kwargs: Any) -> Any:
        access = await original_access(**kwargs)
        state.accesses.append(access)
        return access

    monkeypatch.setattr(installed, "_build_installed_access", build_access)
    original_activation = installed._read_current_openai_speech_activation

    async def read_activation(*args: Any, **kwargs: Any) -> Any:
        activation = await original_activation(*args, **kwargs)
        state.activations.append(activation)
        return activation

    monkeypatch.setattr(installed, "_read_current_openai_speech_activation", read_activation)
    original_start = container_module.ProductionContainer.start

    async def start(container: Any) -> None:
        state.containers.append(container)
        before = asyncio.all_tasks()
        trace_lifecycle("container_start")
        await original_start(container)
        trace_lifecycle("container_started")
        state.background_tasks.extend(asyncio.all_tasks() - before)

    monkeypatch.setattr(container_module.ProductionContainer, "start", start)
    original_factory = installed._InstalledLiveCloudAssembly._build_live_factory

    def build_factory(*args: Any, **kwargs: Any) -> Any:
        trace_lifecycle("factory_build")
        factory = original_factory(*args, **kwargs)
        trace_lifecycle("factory_built")
        state.factories.append(factory)
        return factory

    monkeypatch.setattr(installed._InstalledLiveCloudAssembly, "_build_live_factory", build_factory)
    original_open = installed.OpenAILiveVoiceTurnFactory.open

    async def open_voice(factory: Any, **kwargs: Any) -> Any:
        trace_lifecycle("voice_open")
        try:
            turn = await original_open(factory, **kwargs)
            assert turn.execution is not None
            assert turn.pipeline._deadlines._operation_attachments is turn.execution.attachments
            state.executions.append(turn.execution)
            return turn
        finally:
            trace_lifecycle("voice_open_returned")

    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
    state.executions = []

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

    original_runtime_init = installed._InstalledProviderFreeRuntime.__init__

    def runtime_init(runtime: Any, *args: Any, **kwargs: Any) -> None:
        original_runtime_init(runtime, *args, **kwargs)
        state.installed_runtimes.append(runtime)

    monkeypatch.setattr(installed._InstalledProviderFreeRuntime, "__init__", runtime_init)

    original_supervisor_init = CorePttSessionSupervisor.__init__

    def init_supervisor(supervisor: Any, **kwargs: Any) -> None:
        original_supervisor_init(supervisor, **kwargs)
        execution = kwargs["execution"]
        assert execution is state.executions[-1]
        assert supervisor._deadlines._operation_attachments is execution.attachments

    monkeypatch.setattr(CorePttSessionSupervisor, "__init__", init_supervisor)

    def require_committed_consent(event: str) -> None:
        assert state.decisions == PURPOSES
        with state.accesses[-1].engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT c.id,c.session_id,c.purpose,c.granted,e.device_sequence "
                "FROM guest_session_consent_receipts c "
                "JOIN event_receipts e ON e.id=c.presentation_receipt_id "
                "ORDER BY e.device_sequence"
            ).all()
        assert len(rows) == 3
        assert [row.purpose for row in rows] == PURPOSES
        assert [row.device_sequence for row in rows] == [1, 2, 3]
        assert all(row.granted == 1 for row in rows)
        assert len({row.session_id for row in rows}) == 1
        state.consent_snapshots.append(tuple(tuple(row) for row in rows))
        state.events.append(event)

    original_get = FixtureKeychain.get

    def get(provider: Any, service: str, account: str) -> bytes:
        if (service, account) == SECRET_IDS["openai"]:
            require_committed_consent("credential")
        return original_get(provider, service, account)

    monkeypatch.setattr(FixtureKeychain, "get", get)
    original_sdk = openai_client.AsyncOpenAI

    def sdk(*args: Any, **kwargs: Any) -> Any:
        require_committed_consent("client")
        client = original_sdk(*args, **kwargs)
        state.clients.append(client)
        return client

    monkeypatch.setattr(openai_client, "AsyncOpenAI", sdk)

    def respond(request: httpx.Request) -> httpx.Response:
        require_committed_consent("http")
        assert request.method == "POST"
        assert request.url.scheme == "https" and request.url.host == "api.openai.com"
        assert request.url.port in (None, 443) and not request.url.query
        path = request.url.path
        headers = {"x-request-id": f"req_offline_{len(state.requests)}"}
        if path == "/v1/audio/transcriptions":
            assert b'name="model"\r\n\r\ngpt-transcribe' in request.content
            state.requests.append(("POST", path, "gpt-transcribe", None))
            return httpx.Response(
                200,
                headers=headers,
                json={
                    "text": "Hello TunTun",
                    "usage": {"type": "duration", "seconds": "0.02"},
                    "languages": [{"code": "en"}],
                },
            )
        body = json.loads(request.content)
        if path == "/v1/responses":
            assert body["model"] == "gpt-5.6-sol" and body["store"] is False
            assert body.get("tools", []) == []
            assert body.get("tool_choice", "none") == "none"
            state.requests.append(("POST", path, body["model"], body["store"]))
            answer = json.dumps(
                {
                    "answer_text": "Hello from offline rehearsal.",
                    "answer_language": "en",
                    "memory_proposals": [],
                    "action_proposals": [],
                    "uncertainty_micros": 0,
                }
            )
            response = {
                "id": "resp_offline",
                "object": "response",
                "created_at": int(NOW.timestamp()),
                "status": "completed",
                "error": None,
                "incomplete_details": None,
                "instructions": None,
                "max_output_tokens": 1024,
                "model": "gpt-5.6-sol",
                "output": [],
                "parallel_tool_calls": False,
                "temperature": 1.0,
                "tool_choice": "none",
                "tools": [],
                "top_p": 1.0,
                "usage": {
                    "input_tokens": 8,
                    "output_tokens": 7,
                    "total_tokens": 15,
                    "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 0},
                },
            }
            message = {
                "id": "msg_offline",
                "type": "message",
                "role": "assistant",
                "status": "in_progress",
                "content": [],
            }
            part = {"type": "output_text", "text": "", "annotations": [], "logprobs": []}
            completed = {
                **response,
                "output": [
                    {**message, "status": "completed", "content": [{**part, "text": answer}]}
                ],
            }
            events = [
                {
                    "type": "response.created",
                    "response": {**response, "status": "in_progress", "usage": None},
                    "sequence_number": 0,
                },
                {
                    "type": "response.output_item.added",
                    "item": message,
                    "output_index": 0,
                    "sequence_number": 1,
                },
                {
                    "type": "response.content_part.added",
                    "part": part,
                    "item_id": "msg_offline",
                    "output_index": 0,
                    "content_index": 0,
                    "sequence_number": 2,
                },
                {
                    "type": "response.output_text.delta",
                    "delta": answer,
                    "sequence_number": 3,
                    "item_id": "msg_offline",
                    "output_index": 0,
                    "content_index": 0,
                    "logprobs": [],
                },
                {"type": "response.completed", "response": completed, "sequence_number": 4},
            ]
            stream = "".join(
                f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
            )
            return httpx.Response(
                200, headers={**headers, "content-type": "text/event-stream"}, content=stream
            )
        assert path == "/v1/audio/speech", "unexpected offline HTTP path"
        assert body["model"] == "tts-1" and body["response_format"] == "pcm"
        assert body["input"] == "Hello from offline rehearsal."
        state.requests.append(("POST", path, body["model"], None))
        return httpx.Response(
            200,
            headers={**headers, "content-type": "application/octet-stream"},
            content=b"\x01\x00" * 480,
        )

    class RecordingTransport(httpx.MockTransport):
        def __init__(self, **kwargs: Any) -> None:
            require_committed_consent("transport")
            assert kwargs["retries"] == 0
            super().__init__(respond)
            self.closed = False
            state.transports.append(self)

        async def aclose(self) -> None:
            await super().aclose()
            self.closed = True

    monkeypatch.setattr(openai_client.httpx, "AsyncHTTPTransport", RecordingTransport)
    state.boundary = install_offline_ptt_boundary(monkeypatch)

    with installed_test_production_openai_runtime_identity(
        container_module, paths, now=NOW
    ) as identity:
        for slot, (service, root_account, key_id_account) in _TASK1_SECRET_MATERIAL_SLOTS.items():
            identity.keychain.set(
                service, root_account, hashlib.sha256(f"installed-ptt-{slot}".encode()).digest()
            )
            identity.keychain.set(
                service, key_id_account, f"installed-ptt-{slot}-v1".encode("ascii")
            )
        config = Config("apps/core/alembic.ini")
        config.attributes.update(sqlcipher_path=database, sqlcipher_key=DATABASE_KEY)
        command.upgrade(config, "head")
        assert stat.S_IMODE(paths.root.stat().st_mode) == 0o700
        assert stat.S_IMODE(paths.data.stat().st_mode) == 0o700
        assert stat.S_IMODE(database.stat().st_mode) == 0o600
        engine = create_sqlcipher_engine(database, DATABASE_KEY)
        try:
            with engine.connect() as connection:
                assert connection.exec_driver_sql("PRAGMA cipher_version").scalar_one()
                assert set(
                    connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalars()
                ) == set(ScriptDirectory.from_config(config).get_heads())
            _seed_installed_scope(engine)
            with engine.begin() as connection:
                connection.exec_driver_sql(
                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                    "VALUES(?,?,1,?)",
                    (
                        "provider.review.openai",
                        canonical_bytes(_openai_review(NOW)).decode(),
                        utc_storage(NOW),
                    ),
                )
        finally:
            engine.dispose()

        async def activate() -> None:
            access = await installed._build_installed_access()
            try:
                assert (
                    access.runtime_identities.require_current("openai").credential_kind
                    == "project_service_account"
                )
                policy = await access.policy_guard.require_current()
                common = dict(
                    review_receipt_id=openai_speech_activation_snapshot_uuid("review", policy),
                    measured_at=NOW,
                )
                bindings = dict(
                    issued_at=NOW,
                    expires_at=NOW + timedelta(hours=2),
                    commitment_root=access.task1_keys.receipt.root_key,
                    key_id=access.task1_keys.receipt.key_id,
                )
                stt = bind_cloud_stt_activation_evidence(
                    _cloud_stt_evidence(
                        **common,
                        provenance_receipt_id=openai_speech_activation_snapshot_uuid(
                            "stt-provenance", policy
                        ),
                    ),
                    receipt_id=uuid4(),
                    **bindings,
                )
                tts = bind_cloud_tts_activation_evidence(
                    _cloud_tts_evidence(
                        **common,
                        provenance_receipt_id=openai_speech_activation_snapshot_uuid(
                            "tts-provenance", policy
                        ),
                    ),
                    receipt_id=uuid4(),
                    **bindings,
                )
                await access.evidence_store.upsert_openai_speech_pair(
                    encode_cloud_stt_activation_evidence(stt),
                    encode_cloud_tts_activation_evidence(tts),
                )
            finally:
                await access.close()

        asyncio.run(activate())
        repository = commissioning.private_repository(tmp_path, clock=lambda: state.now)
        previous = None
        for generation, status in enumerate(
            (
                ReachyA05StateStatus.COMMISSIONED,
                ReachyA05StateStatus.STAGED,
                ReachyA05StateStatus.ACTIVE,
            ),
            1,
        ):
            deployment = commissioning.deployment_for_status(
                generation=generation,
                status=status,
                issued_at=NOW,
                ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            )
            current = commissioning.state_for_repository(repository, deployment=deployment)
            repository.replace_atomic(
                current,
                expected_generation=generation - 1,
                expected_current=None
                if previous is None
                else commissioning.valid_expectation(previous),
                matching_remote_state=commissioning.valid_remote_state(deployment=deployment),
            )
            previous = current
        state.repository = repository
        try:
            yield state
        finally:
            for access in state.accesses:
                access.engine.dispose()


def test_installed_startup_timeout_preserves_received_safety_proof(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt

    class HandshakeClock:
        def __init__(self) -> None:
            self.current = 10.0
            self.handshake_waiting = asyncio.Event()
            self.waiters: list[tuple[float, asyncio.Event]] = []

        def now(self) -> float:
            return self.current

        async def sleep_until(self, deadline: float) -> None:
            if deadline == 15.0:
                self.handshake_waiting.set()
            if self.current >= deadline:
                return
            event = asyncio.Event()
            self.waiters.append((deadline, event))
            try:
                await event.wait()
            finally:
                self.waiters.remove((deadline, event))

        def expire_handshake(self) -> None:
            self.current = 15.0
            for deadline, event in self.waiters:
                if self.current >= deadline:
                    event.set()

    clock = HandshakeClock()
    monkeypatch.setattr(boundary_module, "_BoundaryClock", lambda: clock)
    original_open = installed.OpenAILiveVoiceTurnFactory.open

    async def delayed_open(factory: Any, **kwargs: Any) -> Any:
        # Wait for the actual Edge watchdog registration, not elapsed wall time.
        await asyncio.wait_for(clock.handshake_waiting.wait(), timeout=2)
        assert len(state.boundary.edge_tasks) == 1
        assert not state.boundary.processes[0].core_frames
        clock.expire_handshake()
        edge_outcome = await asyncio.wait_for(
            asyncio.shield(state.boundary.edge_tasks[0]), timeout=3
        )
        assert edge_outcome is PttSessionOutcome.SESSION_TIMEOUT
        return await original_open(factory, **kwargs)

    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", delayed_open)
    outcomes = _rehearse_installed_guest_turn(state)

    # The peer closed before Core could open its session. The supervisor keeps
    # its conservative transport-unusable outcome; physical proof must still
    # be acknowledged and the actual session owners released below.
    assert outcomes == [PttSessionOutcome.CLEANUP_INCOMPLETE]
    assert state.boundary.edge_outcomes == [PttSessionOutcome.SESSION_TIMEOUT]
    assert state.requests == []
    bridge = state.boundary.bridges[0]
    assert bridge.final_outcome not in (None, PttSessionOutcome.CLEANUP_INCOMPLETE)
    receipt = bridge.final_safety_receipt
    assert receipt is not None and receipt.is_complete()
    assert receipt.turn_id == bridge._turn_id
    acknowledgements = [
        frame.control.payload
        for frame in state.boundary.processes[0].core_frames
        if isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
    ]
    assert len(acknowledgements) == 1
    assert isinstance(acknowledgements[0], AckPayload) and acknowledgements[0].accepted
    coordinator = state.containers[0].turn_coordinator
    tracker = state.containers[0].core.operations
    assert coordinator.state.value == "idle"
    assert coordinator.safety_blocked_record is None
    assert tracker._fault is None
    assert not tracker._entries and not tracker._turns and not tracker._waiters
    assert not clock.waiters


def test_installed_eof_cleanup_survives_supervisor_reader_cancellation(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt
    reader_entered_cleanup = asyncio.Event()
    process_close_started = asyncio.Event()
    release_edge_close = asyncio.Event()
    edge_ack_accepted = False
    reader_was_cancelled = False
    original_fail_closed = SshPttBridge._fail_closed
    original_process_close = InMemoryPttProcess.close
    original_edge_close = _BoundaryEdgeTransport.close
    original_teardown = CorePttSessionSupervisor._teardown
    original_dispatch = ReachyPttSession._dispatch_core_frame

    async def observe_reader_cleanup(bridge: Any, *args: Any, **kwargs: Any) -> None:
        nonlocal reader_was_cancelled
        task = asyncio.current_task()
        is_reader = task is not None and task.get_name() == "core-ptt-reader"
        if is_reader:
            reader_entered_cleanup.set()
        try:
            await original_fail_closed(bridge, *args, **kwargs)
        finally:
            if is_reader and task is not None and task.cancelling():
                reader_was_cancelled = True

    async def observe_process_close(process: Any) -> None:
        process_close_started.set()
        await original_process_close(process)

    async def hold_edge_after_eof(transport: Any) -> None:
        await original_edge_close(transport)
        await asyncio.wait_for(release_edge_close.wait(), timeout=2)

    async def teardown_after_reader_cleanup(supervisor: Any) -> bool:
        await asyncio.wait_for(reader_entered_cleanup.wait(), timeout=2)
        await asyncio.wait_for(process_close_started.wait(), timeout=2)
        # Both actual EOF cleanup and actual supervisor teardown have reached the
        # contested boundary. Release on the next callback; no deadline expires.
        asyncio.get_running_loop().call_soon(release_edge_close.set)
        return await original_teardown(supervisor)

    async def observe_ack(edge: Any, frame: Any) -> None:
        nonlocal edge_ack_accepted
        await original_dispatch(edge, frame)
        if edge._ack_received.is_set() and edge._ack_accepted:
            edge_ack_accepted = True

    monkeypatch.setattr(SshPttBridge, "_fail_closed", observe_reader_cleanup)
    monkeypatch.setattr(InMemoryPttProcess, "close", observe_process_close)
    monkeypatch.setattr(_BoundaryEdgeTransport, "close", hold_edge_after_eof)
    monkeypatch.setattr(CorePttSessionSupervisor, "_teardown", teardown_after_reader_cleanup)
    monkeypatch.setattr(ReachyPttSession, "_dispatch_core_frame", observe_ack)

    outcomes = _rehearse_installed_guest_turn(state)
    assert outcomes == [PttSessionOutcome.COMPLETED]
    assert edge_ack_accepted and reader_was_cancelled
    boundary = state.boundary
    assert boundary.edge_outcomes == [PttSessionOutcome.COMPLETED]
    assert all(task.done() and not task.cancelled() for task in boundary.edge_tasks)
    assert len(boundary.processes) == 1 and boundary.processes[0].close_calls == 1
    bridge = boundary.bridges[0]
    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
    assert bridge.final_safety_receipt is not None and bridge.final_safety_receipt.is_complete()
    assert (
        sum(
            isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
            for frame in boundary.processes[0].core_frames
        )
        == 1
    )
    coordinator = state.containers[0].turn_coordinator
    tracker = state.containers[0].core.operations
    assert coordinator.state.value == "idle" and coordinator.safety_blocked_record is None
    assert tracker._fault is None
    assert not tracker._entries and not tracker._turns and not tracker._waiters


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
    assert timer_state in {
        "empty",
        "overdue",
        "future",
        "announcing",
        "announced",
        "cancelled",
        "missed",
    }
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
                    (
                        str(subject_id),
                        str(household_id),
                        b"other-subject",
                        b"[]",
                        timestamp,
                        timestamp,
                    ),
                )
            if other_household:
                connection.exec_driver_sql(
                    "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
                    "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
                    "VALUES(?,?,?,?,?,?,0,?,NULL)",
                    (
                        str(device_id),
                        str(household_id),
                        "camera",
                        f"fixture-{device_id}",
                        b"public-key",
                        "timer-history-device-v1",
                        timestamp,
                    ),
                )
            connection.exec_driver_sql(
                "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
                "opened_at,last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id),
                    str(household_id),
                    str(device_id),
                    str(subject_id),
                    timestamp,
                    timestamp,
                ),
            )

        async def seed() -> None:
            factory = AsyncUnitOfWorkFactory(engine)
            clock = FakeClock(created_at)
            service = build_sqlcipher_timer_runtime(
                factory, clock, state.accesses[0].task1_keys
            ).service
            request = TimerCreate(
                timer_id=uuid4(),
                household_id=household_id,
                session_id=session_id,
                subject_id=subject_id,
                duration_seconds=3_600 if timer_state == "future" else 5,
                label="private synthetic timer label",
                idempotency_key=uuid4(),
            )
            try:
                async with factory() as uow:
                    timer = await service.create_in_uow(
                        uow, request, _installed_timer_auth(state, request)
                    )
                    await uow.commit()
                if timer_state == "cancelled":
                    cancellation = TimerCancel(
                        timer_id=timer.timer_id,
                        household_id=household_id,
                        session_id=session_id,
                        subject_id=subject_id,
                        idempotency_key=uuid4(),
                    )
                    async with factory() as uow:
                        timer = await service.cancel_in_uow(
                            uow,
                            cancellation,
                            _installed_timer_auth(state, cancellation),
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
                        timer = await service.mark_announced(
                            timer.timer_id, claim.claim_id, uuid4()
                        )
                        assert timer.state == "announced"
                        assert timer.announcement_receipt_id is not None
                    elif timer_state == "missed":
                        timer = await service.mark_missed(timer.timer_id, claim.claim_id)
                        assert timer.state == "missed"
            finally:
                await factory.aclose()

        asyncio.run(seed())
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE sessions SET state='closed',closed_at=?,last_activity_at=? WHERE id=?",
                (
                    utc_storage(NOW - timedelta(seconds=1)),
                    utc_storage(NOW - timedelta(seconds=1)),
                    str(session_id),
                ),
            )
    finally:
        engine.dispose()
    assert _registry_snapshot(state.database) is None


def _installed_timer_snapshot(state: Any) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    engine = create_sqlcipher_engine(state.database, DATABASE_KEY)
    try:
        with engine.connect() as connection:
            timers = tuple(
                tuple(row)
                for row in connection.exec_driver_sql(
                    "SELECT * FROM timers ORDER BY timer_id"
                ).all()
            )
            rows = (
                connection.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY ordinal")
                .mappings()
                .all()
            )
            audits = tuple(
                tuple(row.values())
                for row in rows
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
            container.identity_lifecycle,
            container.budget_lifecycle,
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
                identity=installed._GuestOnlyIdentity(),
                model_registry=None,
                asr_decoder=None,
                confirmation_prompt_player=None,
                confirmation_responses=None,
            )
        assert timer_builds == []
        assert not any(
            task.get_name() == "timer-announcement-coordinator" for task in asyncio.all_tasks()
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


def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
    assert live_cloud_talk_gate_available() is True
    dependencies = production_live_cloud_dependencies()

    async def rehearse() -> list[PttSessionOutcome]:
        primary: BaseException | None = None
        preexisting_tasks = asyncio.all_tasks()
        try:
            outcomes = await run_live_cloud_reachy_managed(
                dependencies,
                runtime=ReachyA05TalkRuntime(state.repository),
                turns=1,
            )
            # Observe actual managed shutdown while its event loop is still alive.
            # asyncio.run's own cancellation must never make these assertions pass.
            assert state.background_tasks and all(task.done() for task in state.background_tasks)
            assert all(
                task.cancelled() or task.exception() is None for task in state.background_tasks
            )
            assert all(task.done() for task in state.boundary.edge_tasks)
            assert all(process.closed for process in state.boundary.processes)
            assert all(source.closed for source in state.boundary.inputs)
            assert all(access.uow_factory._closed for access in state.accesses)
            assert all(transport.closed for transport in state.transports)
            assert all(client.is_closed() for client in state.clients)
            assert state.executions
            assert all(execution.require_closed().complete for execution in state.executions)
            for container in state.containers:
                with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
                    container.core_process_lease.require_held()
            assert _registry_snapshot(state.database) is None
            assert not (asyncio.all_tasks() - preexisting_tasks)
            return outcomes
        except BaseException as error:
            primary = error
            # Closed codes/counts only, captured before failure-only fallback
            # cleanup mutates owners. No transcript, PCM, keys or exception args.
            snapshots = []
            for container in state.containers:
                coordinator = container.turn_coordinator
                tracker = container.core.operations
                record = coordinator.safety_blocked_record
                snapshots.append(
                    {
                        "state": coordinator.state.value,
                        "restart_required": coordinator.requires_process_restart,
                        "safety_failures": None if record is None else record.failure_codes,
                        "operation_fault": None if tracker._fault is None else tracker._fault.value,
                        "operation_count": len(tracker._entries),
                    }
                )
            primary.add_note(
                repr(
                    {
                        "offline_ptt_lifecycle": state.lifecycle_trace,
                        "offline_ptt_controls": state.control_trace,
                        "offline_ptt_edge_outcomes": [
                            outcome.value for outcome in state.boundary.edge_outcomes
                        ],
                        "offline_ptt_owner_states": snapshots,
                        "offline_ptt_bridge_states": [
                            {
                                "closed": bridge._closed,
                                "outcome": None
                                if bridge.final_outcome is None
                                else bridge.final_outcome.value,
                                "receipt_complete": bridge.final_safety_receipt is not None
                                and bridge.final_safety_receipt.is_complete(),
                            }
                            for bridge in state.boundary.bridges
                        ],
                        "offline_ptt_edge_task_states": [
                            {
                                "done": task.done(),
                                "cancelled": task.cancelled(),
                                "cancelling": task.cancelling(),
                            }
                            for task in state.boundary.edge_tasks
                        ],
                    }
                )
            )
            raise
        finally:
            # Fallback cleanup is failure-only and follows the observations above.
            # Preserve the first failure if an additional cleanup operation fails.
            if primary is not None:

                async def attempt_cleanup(operation: Any) -> None:
                    try:
                        await operation
                    except BaseException as cleanup_error:
                        primary.add_note(
                            f"offline cleanup also failed: {type(cleanup_error).__name__}"
                        )

                async def cleanup_owned() -> None:
                    for source in state.boundary.inputs:
                        if not source.closed:
                            await attempt_cleanup(source.close())
                    for process in state.boundary.processes:
                        if not process.closed:
                            await attempt_cleanup(process.close())
                    for client in state.clients:
                        if not client.is_closed():
                            await attempt_cleanup(client.close())
                    for transport in state.transports:
                        if not transport.closed:
                            await attempt_cleanup(transport.aclose())
                    for container in state.containers:
                        await attempt_cleanup(container.stop())
                    for access in state.accesses:
                        if not access.uow_factory._closed:
                            await attempt_cleanup(access.close())

                try:
                    await cleanup_owned()
                except BaseException as cleanup_error:
                    primary.add_note(f"offline cleanup also failed: {type(cleanup_error).__name__}")
                finally:
                    owned = {
                        *state.background_tasks,
                        *state.boundary.edge_tasks,
                        *(asyncio.all_tasks() - preexisting_tasks),
                    }
                    for task in owned:
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(*owned, return_exceptions=True)

    return asyncio.run(rehearse())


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
    assert outcomes == [PttSessionOutcome.COMPLETED], {
        "lifecycle_trace": state.lifecycle_trace,
        "control_trace": state.control_trace,
        "edge_outcomes": state.boundary.edge_outcomes,
        "provider_requests": state.requests,
    }
    assert len(state.containers) == len(state.factories) == len(state.clients) == 1
    tracker = state.containers[0].core.operations
    assert tracker is not None
    assert state.containers[0].turn_coordinator.operations is tracker
    assert state.factories[0]._operations is tracker
    assert state.presentations == state.decisions == PURPOSES
    assert state.activations[-1].observed_at > state.activations[-2].observed_at
    assert state.events[:3] == ["credential", "transport", "client"]
    assert len(state.consent_snapshots) >= 6
    assert len(set(state.consent_snapshots)) == 1
    assert state.requests == [
        ("POST", "/v1/audio/transcriptions", "gpt-transcribe", None),
        ("POST", "/v1/responses", "gpt-5.6-sol", False),
        ("POST", "/v1/audio/speech", "tts-1", None),
    ]
    boundary = state.boundary
    assert boundary.edge_outcomes == [PttSessionOutcome.COMPLETED]
    assert len(boundary.bridges) == len(boundary.processes) == len(boundary.inputs) == 1
    assert boundary.media[0].playback
    assert any(
        isinstance(frame, PcmFrame) and frame.pcm for frame in boundary.processes[0].edge_frames
    )
    assert boundary.inputs[0].closed
    assert boundary.processes[0].closed and boundary.processes[0].close_calls == 1
    assert all(task.done() and not task.cancelled() for task in boundary.edge_tasks)
    bridge = boundary.bridges[0]
    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
    assert bridge.final_safety_receipt is not None and bridge.final_safety_receipt.is_complete()
    assert (
        sum(
            frame.control.kind is ControlKind.SAFETY_ACK
            for frame in boundary.processes[0].core_frames
            if isinstance(frame, ControlFrame)
        )
        == 1
    )
    assert state.transports and all(transport.closed for transport in state.transports)
    assert all(client.is_closed() for client in state.clients)
    assert state.background_tasks and all(task.done() for task in state.background_tasks)
    assert all(access.uow_factory._closed for access in state.accesses)
    for container in state.containers:
        with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
            container.core_process_lease.require_held()
    assert _registry_snapshot(state.database) is None
    engine = create_sqlcipher_engine(state.database, DATABASE_KEY)
    try:
        with engine.connect() as connection:
            sessions = (
                connection.exec_driver_sql(
                    "SELECT * FROM sessions WHERE speaker_subject_id IS NULL"
                )
                .mappings()
                .all()
            )
            calls = (
                connection.exec_driver_sql("SELECT * FROM provider_calls ORDER BY rowid")
                .mappings()
                .all()
            )
            reservations = (
                connection.exec_driver_sql("SELECT * FROM budget_reservations").mappings().all()
            )
            ledger = connection.exec_driver_sql("SELECT * FROM cost_ledger").mappings().all()
            receipts = (
                connection.exec_driver_sql("SELECT * FROM provider_response_receipts")
                .mappings()
                .all()
            )
            disclosure_keys = connection.exec_driver_sql(
                "SELECT e.payload_hmac_key_id,d.signing_key_id "
                "FROM event_receipts e JOIN devices d ON d.id=e.device_id "
                "WHERE e.event_type LIKE 'local_guest_disclosure_presentation:%' "
                "ORDER BY e.device_sequence"
            ).all()
        audit_payload_key_id = state.accesses[-1].task1_keys.audit_payload.key_id
        assert disclosure_keys == [(audit_payload_key_id, audit_payload_key_id)] * 3
        assert len(sessions) == 1
        session = sessions[0]
        assert session["state"] == "closed" and session["closed_at"] is not None
        assert session["household_id"] == str(HOUSEHOLD_ID) and session["device_id"] == str(
            DEVICE_ID
        )
        assert [row["purpose"] for row in calls] == PURPOSES
        assert all(
            row["outcome"] == "succeeded"
            and row["transport_phase"] == "finished"
            and row["finished_at"]
            for row in calls
        )
        assert len(reservations) == len(ledger) == 3
        assert (
            {row["budget_reservation_id"] for row in calls}
            == {row["id"] for row in reservations}
            == {row["reservation_id"] for row in ledger}
        )
        assert all(
            row["state"] == "settled" and row["transport_phase"] == "finished" and row["settled_at"]
            for row in reservations
        )
        reservations_by_id = {row["id"]: row for row in reservations}
        ledger_by_id = {row["reservation_id"]: row for row in ledger}
        for call in calls:
            reservation = reservations_by_id[call["budget_reservation_id"]]
            charge = ledger_by_id[reservation["id"]]
            for field in ("request_id", "attempt_id", "provider", "model", "category"):
                assert call[field] == reservation[field]
            assert charge["charged_micros_sgd"] == reservation["charged_micros_sgd"]
            assert charge["settled_at"] == reservation["settled_at"]
            assert charge["conservative_estimate_used"] == 0
        assert len(receipts) == 1
        receipt = receipts[0]
        assert receipt["session_id"] == session["id"] == state.consent_snapshots[0][0][1]
        assert receipt["turn_id"] == str(bridge.final_safety_receipt.turn_id)
        assert receipt["subject_id"] is None and receipt["household_id"] == str(HOUSEHOLD_ID)
        assert receipt["authorization_id"] == calls[1]["authorization_id"]
        assert receipt["attempt_id"] == calls[1]["attempt_id"]
        assert receipt["request_id"] == calls[1]["request_id"]
        assert receipt["response_hmac_b64"] == calls[1]["response_hmac_b64"]
    finally:
        engine.dispose()
    assert _registry_snapshot(state.database) is None
