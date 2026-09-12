from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import UUID

import pytest
import tuntun_core.adapters.reachy.ssh_forced as ssh_forced
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.ssh_forced import (
    SSH_RUN_PTT_READY_HEADER_TIMEOUT_SECONDS,
    DispatchVerb,
    SshBridgeError,
    SshBridgeErrorCode,
    SshDispatcherResponse,
    SshDispatchReconciliationResult,
    SshForcedCommandProcess,
    ValidatedSshTarget,
)

OPERATION_ID = UUID("66000000-0000-4000-8000-000000000001")
TURN_ID = UUID("67000000-0000-4000-8000-abcdef000001")


class _FakeStdin:
    def __init__(self) -> None:
        self.writes: list[bytes] = []
        self.events: list[str] = []

    def write(self, data: bytes) -> None:
        self.events.append("write")
        self.writes.append(data)

    async def drain(self) -> None:
        self.events.append("drain")

    def close(self) -> None:
        self.events.append("stdin.close")

    async def wait_closed(self) -> None:
        self.events.append("stdin.wait_closed")


class _BytesStdout:
    async def readexactly(self, _count: int) -> bytes:
        raise asyncio.IncompleteReadError(partial=b"", expected=1)

    async def read(self, _count: int = -1) -> bytes:
        return b""


class _FakeProcess:
    def __init__(self) -> None:
        self.stdin = _FakeStdin()
        self.stdout = _BytesStdout()
        self.stderr = _BytesStdout()
        self.pid = 99681
        self.returncode: int | None = None

    async def wait(self) -> int:
        if self.returncode is None:
            raise TimeoutError
        return self.returncode


def _target() -> ValidatedSshTarget:
    return ValidatedSshTarget(
        host="127.0.0.1",
        user="owner",
        port=2222,
        identity_file=Path(__file__),
        known_hosts_file=Path(__file__),
        identity_config_option="IdentityFile=/tmp/id",
        known_hosts_config_option="UserKnownHostsFile=/tmp/known_hosts",
        commissioning_id=UUID("68000000-0000-4000-8000-000000000001"),
        state_generation=3,
        status=ReachyA05StateStatus.ACTIVE,
        ptt_input_mode=PttInputMode.REACHY_LOCAL,
        boot_identity_sha256="1" * 64,
        capability_report_sha256="2" * 64,
        runtime_inventory_sha256="3" * 64,
        dispatcher_sha256="4" * 64,
        dispatcher_protocol_version="tuntun.reachy-a05-dispatcher.v1",
        authorized_key_line_sha256="5" * 64,
        staged_bundle_sha256=None,
        active_bundle_sha256="6" * 64,
        identity_file_sha256="7" * 64,
        known_hosts_file_sha256="8" * 64,
    )


def _response(payload: dict[str, object]) -> bytes:
    return SshDispatcherResponse(
        version=1,
        operation_id=OPERATION_ID,
        ok=True,
        state_generation=3,
        status="active",
        payload=payload,
    ).to_wire_bytes()


@pytest.mark.asyncio
async def test_run_wake_playback_keeps_stdin_open_and_uses_ready_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_process = _FakeProcess()
    bridge = SshForcedCommandProcess(target=_target(), process=fake_process)
    observed_timeouts: list[float] = []

    async def fake_read_dispatcher_response(
        *,
        header_timeout_seconds: float,
    ) -> bytes:
        observed_timeouts.append(header_timeout_seconds)
        return _response(
            {
                "input_mode": PttInputMode.REACHY_LOCAL.value,
                "ready": True,
                "turn_id": str(TURN_ID),
            }
        )

    monkeypatch.setattr(bridge, "read_dispatcher_response", fake_read_dispatcher_response)

    response = await bridge.dispatch(
        DispatchVerb.RUN_WAKE_PLAYBACK,
        operation_id=OPERATION_ID,
        expected_generation=3,
        payload={"turn_id": str(TURN_ID)},
    )

    assert response.payload == {
        "input_mode": "reachy_local",
        "ready": True,
        "turn_id": str(TURN_ID),
    }
    assert b'"verb":"run_wake_playback"' in fake_process.stdin.writes[0]
    assert fake_process.stdin.events == ["write", "drain"]
    assert observed_timeouts == [SSH_RUN_PTT_READY_HEADER_TIMEOUT_SECONDS]


@pytest.mark.parametrize(
    "payload",
    (
        {"input_mode": "reachy_local", "ready": True},
        {"input_mode": "core_terminal_toggle", "ready": True, "turn_id": str(TURN_ID)},
        {"input_mode": "reachy_local", "ready": True, "turn_id": str(TURN_ID).upper()},
        {
            "input_mode": "reachy_local",
            "ready": True,
            "turn_id": str(TURN_ID),
            "extra": True,
        },
    ),
)
def test_run_wake_playback_response_mismatch_rejects_turn_mode_and_extra_keys(
    payload: dict[str, object],
) -> None:
    with pytest.raises(SshBridgeError) as error:
        ssh_forced.decode_dispatcher_response(
            _response(payload),
            operation_id=OPERATION_ID,
            expected_generation=3,
            verb=DispatchVerb.RUN_WAKE_PLAYBACK,
            request_payload={"turn_id": str(TURN_ID)},
        )

    assert error.value.code is SshBridgeErrorCode.DISPATCH_PROTOCOL


@pytest.mark.parametrize(
    "request_payload",
    (
        {"turn_id": str(TURN_ID), "extra": True},
        {"turn_id": str(TURN_ID).upper()},
    ),
)
def test_run_wake_playback_rejects_extra_and_noncanonical_request_payload(
    request_payload: dict[str, object],
) -> None:
    response_turn_id = request_payload["turn_id"]
    assert isinstance(response_turn_id, str)

    with pytest.raises(SshBridgeError) as error:
        ssh_forced.decode_dispatcher_response(
            _response(
                {
                    "input_mode": "reachy_local",
                    "ready": True,
                    "turn_id": response_turn_id,
                }
            ),
            operation_id=OPERATION_ID,
            expected_generation=3,
            verb=DispatchVerb.RUN_WAKE_PLAYBACK,
            request_payload=request_payload,
        )

    assert error.value.code is SshBridgeErrorCode.DISPATCH_PROTOCOL


def test_run_wake_playback_uncertain_reconciliation_is_non_resumable() -> None:
    status_response = SshDispatcherResponse(
        version=1,
        operation_id=OPERATION_ID,
        ok=True,
        state_generation=3,
        status="active",
        payload={
            "active_bundle_sha256": "6" * 64,
            "authorized_key_line_sha256": "5" * 64,
            "boot_identity_sha256": "1" * 64,
            "capability_report_sha256": "2" * 64,
            "dispatcher_protocol_version": "tuntun.reachy-a05-dispatcher.v1",
            "dispatcher_sha256": "4" * 64,
            "runtime_inventory_sha256": "3" * 64,
            "staged_bundle_sha256": None,
        },
    )

    reconciliation = ssh_forced._reconcile_status_response(
        target=_target(),
        verb=DispatchVerb.RUN_WAKE_PLAYBACK,
        expected_generation=3,
        mutating_payload={"turn_id": str(TURN_ID)},
        status_operation_id=OPERATION_ID,
        response=status_response,
    )

    assert reconciliation.result is SshDispatchReconciliationResult.NOT_RESUMABLE
    assert reconciliation.state_generation == 3
    assert reconciliation.status is ReachyA05StateStatus.ACTIVE
