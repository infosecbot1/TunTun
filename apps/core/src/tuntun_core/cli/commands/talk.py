from __future__ import annotations

import asyncio
import os
import stat
import sys
import wave
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Annotated, Any

import typer
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_core.adapters.openai.poc_voice import (
    LiveCloudSimulatedTurnError,
)
from tuntun_core.adapters.poc.fake_voice import FakeVoiceScript, run_fake_simulated_turn
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyA05TalkRuntime,
    ReachyTalkError,
    ReachyTalkReadiness,
)
from tuntun_core.adapters.reachy.production_wake import (
    ReachyA05WakeRuntime,
    ReachyWakeError,
)
from tuntun_core.bootstrap.live_cloud_poc import (
    LiveCloudPocDependencies,
    production_live_cloud_dependencies,
    run_live_cloud_reachy_managed,
    run_live_cloud_simulated_managed,
)
from tuntun_core.bootstrap.live_cloud_poc import (
    live_cloud_talk_gate_available as managed_live_cloud_talk_gate_available,
)
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    ContextWorkflowPorts,
    LinearConversationEngine,
    TurnRequest,
    WorkflowPorts,
)

_MAX_SYNTHETIC_WAV_BYTES = 8_388_608
_HARDWARE_OPT_IN_ENV = "TUNTUN_ALLOW_REACHY_HARDWARE"
_LIVE_CLOUD_OPT_IN_ENV = "TUNTUN_ALLOW_LIVE_CLOUD"
_PHYSICAL_SUPERVISION_REQUIRED = "reachy-a05-physical-supervision-required"
_LIVE_CLOUD_APPROVAL_REQUIRED = "live-cloud-owner-approval-required"
_LIVE_CLOUD_WAV_REQUIRED = "live-cloud-simulated-wav-required"
_READ_FLAGS = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)
_MODE_MATRIX: dict[tuple[str, str], dict[str, Any]] = {
    ("fake", "simulated"): {
        "available": True,
        "input_mode": PttInputMode.CORE_TERMINAL_TOGGLE.value,
        "status": "task5_fake_simulated_only",
    },
    ("fake", "ssh"): {
        "available": False,
        "input_mode": None,
        "status": "reachy_hardware_deferred_to_task7",
    },
    ("live-cloud", "simulated"): {
        "available": False,
        "input_mode": None,
        "status": "cloud_gate_deferred_to_task6",
    },
    ("live-cloud", "ssh"): {
        "available": False,
        "input_mode": None,
        "status": "cloud_and_hardware_deferred",
    },
}


class TalkModeError(PermissionError):
    def __init__(self) -> None:
        super().__init__("unsupported-talk-mode")


@dataclass(frozen=True, slots=True)
class TalkModeSelection:
    mode: str
    transport: str
    input_mode: PttInputMode
    status: str


def run_synthetic_turn(
    ports: WorkflowPorts | ContextWorkflowPorts,
    turn: TurnRequest,
    context_provider: object,
) -> bool:
    return asyncio.run(
        LinearConversationEngine(
            ports,
            context_provider=context_provider,
            provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        ).run(turn)
    ).spoken


def read_synthetic_wav(path: Path) -> bytes:
    requested = Path(path)
    parent_fd: int | None = None
    fd: int | None = None
    primary: BaseException | None = None
    buffer = bytearray()
    try:
        parent_fd, file_name = _open_parent_directory(requested)
        before_name = os.stat(file_name, dir_fd=parent_fd, follow_symlinks=False)
        fd = os.open(file_name, _READ_FLAGS, dir_fd=parent_fd)
        before = os.fstat(fd)
        _require_safe_wav(before, before_name)
        if not 1 <= before.st_size <= _MAX_SYNTHETIC_WAV_BYTES:
            raise ValueError("synthetic WAV outside turn bounds")
        total = 0
        while True:
            chunk = os.read(fd, min(65_536, _MAX_SYNTHETIC_WAV_BYTES + 1 - total))
            try:
                if not chunk:
                    break
                total += len(chunk)
                if total > _MAX_SYNTHETIC_WAV_BYTES:
                    raise ValueError("synthetic WAV outside turn bounds")
                buffer.extend(chunk)
            finally:
                del chunk
        after = os.fstat(fd)
        after_name = os.stat(file_name, dir_fd=parent_fd, follow_symlinks=False)
        _require_safe_wav(after, after_name)
        if total != before.st_size or _identity(before) != _identity(after):
            raise PermissionError("unsafe synthetic WAV")
        if (after.st_dev, after.st_ino) != (after_name.st_dev, after_name.st_ino):
            raise PermissionError("unsafe synthetic WAV")
        return bytes(buffer)
    except OSError:
        primary = PermissionError("unsafe synthetic WAV")
        raise primary from None
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            buffer[:] = b"\x00" * len(buffer)
            buffer.clear()
        finally:
            _close_descriptors(fd, parent_fd, primary)


def read_synthetic_pcm16_wav(path: Path) -> bytes:
    raw = read_synthetic_wav(path)
    try:
        with wave.open(BytesIO(raw), "rb") as reader:
            frames = reader.getnframes()
            if (
                reader.getnchannels() != 1
                or reader.getsampwidth() != 2
                or reader.getframerate() != 16_000
                or reader.getcomptype() != "NONE"
                or not 1 <= frames <= 16_000 * 90
            ):
                raise ValueError("synthetic WAV format unsupported")
            pcm = reader.readframes(frames)
            if reader.readframes(1):
                raise ValueError("synthetic WAV format unsupported")
    except (EOFError, OSError, wave.Error, ValueError):
        raise ValueError("synthetic WAV format unsupported") from None
    if len(pcm) != frames * 2 or not 2 <= len(pcm) <= _MAX_SYNTHETIC_WAV_BYTES:
        raise ValueError("synthetic WAV format unsupported")
    return pcm


def _open_parent_directory(path: Path) -> tuple[int, str]:
    if path.name in {"", ".", ".."}:
        raise PermissionError("unsafe synthetic WAV")
    root_fd: int | None = None
    current_fd: int | None = None
    primary: BaseException | None = None
    try:
        if path.is_absolute():
            current_fd = os.open(os.sep, _DIR_FLAGS)
            parent_parts = path.parts[1:-1]
        else:
            current_fd = os.open(".", _DIR_FLAGS)
            parent_parts = path.parts[:-1]
        for part in parent_parts:
            if part in {"", ".", ".."}:
                raise PermissionError("unsafe synthetic WAV")
            next_fd = os.open(part, _DIR_FLAGS, dir_fd=current_fd)
            next_stat = os.fstat(next_fd)
            if not stat.S_ISDIR(next_stat.st_mode):
                raise PermissionError("unsafe synthetic WAV")
            root_fd = current_fd
            current_fd = next_fd
            _close_fd(root_fd, None)
            root_fd = None
        return current_fd, path.name
    except OSError:
        primary = PermissionError("unsafe synthetic WAV")
        raise primary from None
    except BaseException as error:
        primary = error
        raise
    finally:
        if root_fd is not None:
            _close_fd(root_fd, primary)
        if primary is not None and current_fd is not None:
            _close_fd(current_fd, primary)


def _require_safe_wav(opened: os.stat_result, named: os.stat_result) -> None:
    if (
        not stat.S_ISREG(opened.st_mode)
        or not stat.S_ISREG(named.st_mode)
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        or opened.st_nlink != 1
    ):
        raise PermissionError("unsafe synthetic WAV")


def _identity(value: os.stat_result) -> tuple[int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def _close_descriptors(
    fd: int | None,
    parent_fd: int | None,
    primary: BaseException | None,
) -> None:
    close_primary = primary
    deferred_close: BaseException | None = None
    if fd is not None:
        try:
            _close_fd(fd, close_primary)
        except BaseException as error:
            deferred_close = error
            close_primary = error
            del error
    if parent_fd is not None:
        try:
            _close_fd(parent_fd, close_primary)
        except BaseException as error:
            if deferred_close is None:
                deferred_close = error
            del error
    if primary is None and deferred_close is not None:
        raise deferred_close


def _close_fd(fd: int, primary: BaseException | None) -> None:
    close_error_type: str | None = None
    try:
        os.close(fd)
    except OSError as error:
        close_error_type = type(error).__name__
        del error
    if close_error_type is None:
        return
    if primary is None:
        raise PermissionError("unsafe synthetic WAV") from None
    primary.add_note(f"additional synthetic WAV cleanup failure: {close_error_type}")


def exact_mode_matrix(
    *,
    reachy_deployment_active: bool = False,
    reachy_input_mode: PttInputMode | None = None,
    live_cloud_gate_available: bool = False,
) -> dict[tuple[str, str], dict[str, Any]]:
    matrix = {key: dict(value) for key, value in _MODE_MATRIX.items()}
    if live_cloud_gate_available:
        matrix[("live-cloud", "simulated")] = {
            "available": True,
            "input_mode": PttInputMode.CORE_TERMINAL_TOGGLE.value,
            "status": "live_cloud_gate_active",
        }
    if reachy_deployment_active:
        if type(reachy_input_mode) is not PttInputMode:
            raise TalkModeError
        matrix[("fake", "ssh")] = {
            "available": True,
            "input_mode": reachy_input_mode.value,
            "status": "reachy_a05_deployment_active",
        }
        if live_cloud_gate_available:
            matrix[("live-cloud", "ssh")] = {
                "available": True,
                "input_mode": reachy_input_mode.value,
                "status": "reachy_a05_deployment_and_live_cloud_gate_active",
            }
    return matrix


def validate_talk_mode(
    mode: str,
    transport: str,
    *,
    reachy_deployment_active: bool = False,
    reachy_input_mode: PttInputMode | None = None,
    live_cloud_gate_available: bool = False,
    before_keychain: Callable[[], None] | None = None,
    before_budget: Callable[[], None] | None = None,
    before_audio: Callable[[], None] | None = None,
    before_network: Callable[[], None] | None = None,
    before_ssh: Callable[[], None] | None = None,
) -> TalkModeSelection:
    cell = exact_mode_matrix(
        reachy_deployment_active=reachy_deployment_active,
        reachy_input_mode=reachy_input_mode,
        live_cloud_gate_available=live_cloud_gate_available,
    ).get((mode, transport))
    if cell is None or cell["available"] is not True:
        raise TalkModeError
    if mode == "live-cloud":
        for effect in (before_keychain, before_budget, before_network):
            if effect is not None:
                effect()
    if transport == "ssh":
        if before_ssh is not None:
            before_ssh()
    elif before_audio is not None:
        before_audio()
    input_mode = PttInputMode(cell["input_mode"])
    return TalkModeSelection(
        mode=mode,
        transport=transport,
        input_mode=input_mode,
        status=str(cell["status"]),
    )


def talk(
    wav: Annotated[
        Path | None,
        typer.Argument(
            help="Optional legacy path to a completed synthetic WAV turn audio.",
            exists=False,
            file_okay=True,
            dir_okay=False,
            readable=False,
        ),
    ] = None,
    mode: Annotated[str, typer.Option("--mode", help="PTT runtime mode.")] = "fake",
    activation: Annotated[
        str,
        typer.Option("--activation", help="Turn activation boundary: ptt or wake."),
    ] = "ptt",
    transport: Annotated[
        str,
        typer.Option("--transport", help="PTT transport boundary."),
    ] = "simulated",
    turns: Annotated[
        int,
        typer.Option("--turns", min=1, max=50, help="Number of supervised turns."),
    ] = 1,
) -> None:
    """Run the Phase 1 synthetic WAV or Task 5 fake simulated talk flow."""

    if activation not in {"ptt", "wake"} or (activation == "wake" and transport != "ssh"):
        _unsupported_talk_mode()
    if wav is not None and (mode, transport) == ("fake", "simulated"):
        data = read_synthetic_wav(wav)
        typer.echo(f"loaded synthetic WAV: {len(data)} bytes")
        return
    if (mode, transport) not in _MODE_MATRIX:
        _unsupported_talk_mode()
    live_gate_available = False
    if (mode, transport) == ("fake", "simulated"):
        try:
            validate_talk_mode(mode, transport)
        except TalkModeError:
            _unsupported_talk_mode()
        outcomes = [
            asyncio.run(run_fake_simulated_turn(FakeVoiceScript())) for _index in range(turns)
        ]
    elif (mode, transport) == ("live-cloud", "simulated"):
        live_gate_available = _live_cloud_talk_gate_available_or_false()
        if live_gate_available is not True:
            _unsupported_talk_mode()
        try:
            validate_talk_mode(
                mode,
                transport,
                live_cloud_gate_available=live_gate_available,
            )
        except TalkModeError:
            _unsupported_talk_mode()
        _require_live_cloud_opt_in()
        if wav is None:
            typer.echo(_LIVE_CLOUD_WAV_REQUIRED, err=True)
            raise typer.Exit(code=65)
        try:
            capture_pcm = read_synthetic_pcm16_wav(wav)
            dependencies = _build_live_cloud_dependencies()
            outcomes = asyncio.run(
                run_live_cloud_simulated_managed(
                    dependencies,
                    capture_pcm=capture_pcm,
                    turns=turns,
                )
            )
        except (
            LiveCloudSimulatedTurnError,
            OSError,
            PermissionError,
            RuntimeError,
            TypeError,
            ValueError,
        ):
            typer.echo("live-cloud-talk-rejected", err=True)
            raise typer.Exit(code=70) from None
    elif transport == "ssh":
        _require_reachy_hardware_opt_in()
        if mode == "live-cloud":
            live_gate_available = _live_cloud_talk_gate_available_or_false()
            if live_gate_available is not True:
                _unsupported_talk_mode()
        runtime = (
            _build_reachy_wake_runtime(live=mode == "live-cloud")
            if activation == "wake"
            else _build_reachy_talk_runtime(live=mode == "live-cloud")
        )
        try:
            readiness = runtime.readiness()
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            typer.echo("reachy-talk-runtime-unavailable", err=True)
            raise typer.Exit(code=70) from None
        if type(readiness) is not ReachyTalkReadiness:
            typer.echo("reachy-talk-runtime-unavailable", err=True)
            raise typer.Exit(code=70)
        if activation == "wake" and (
            readiness.deployment_active is not True
            or readiness.input_mode is not PttInputMode.REACHY_LOCAL
        ):
            _unsupported_talk_mode()
        try:
            validate_talk_mode(
                mode,
                transport,
                reachy_deployment_active=readiness.deployment_active,
                reachy_input_mode=readiness.input_mode,
                live_cloud_gate_available=live_gate_available,
            )
        except TalkModeError:
            _unsupported_talk_mode()
        try:
            if mode == "fake":
                outcomes = [asyncio.run(runtime.run_fake_turn()) for _index in range(turns)]
            else:
                _require_live_cloud_opt_in()
                dependencies = _build_live_cloud_dependencies()
                outcomes = asyncio.run(
                    run_live_cloud_reachy_managed(
                        dependencies,
                        runtime=runtime,
                        turns=turns,
                    )
                )
        except (
            ReachyTalkError,
            ReachyWakeError,
            OSError,
            PermissionError,
            RuntimeError,
            TypeError,
            ValueError,
        ):
            typer.echo("reachy-talk-rejected", err=True)
            raise typer.Exit(code=70) from None
    else:
        _unsupported_talk_mode()
    if not outcomes or any(type(outcome) is not PttSessionOutcome for outcome in outcomes):
        typer.echo("reachy-talk-rejected", err=True)
        raise typer.Exit(code=70)
    final = _emit_talk_outcome(outcomes)
    if final is not PttSessionOutcome.COMPLETED:
        raise typer.Exit(code=70)


def _emit_talk_outcome(outcomes: list[PttSessionOutcome]) -> PttSessionOutcome | None:
    counts = Counter(outcomes)
    nonzero = tuple(outcome for outcome in PttSessionOutcome if counts[outcome] > 0)
    typer.echo(f"turns={len(outcomes)}")
    if len(nonzero) == 1:
        outcome = nonzero[0]
        typer.echo(f"outcome={outcome.value}")
        return outcome
    typer.echo("outcome=mixed")
    for outcome in nonzero:
        typer.echo(f"outcome_{outcome.value}={counts[outcome]}")
    return None


def build_reachy_talk_runtime() -> ReachyA05TalkRuntime:
    return ReachyA05TalkRuntime.from_login_home()


def build_reachy_wake_runtime() -> ReachyA05WakeRuntime:
    return ReachyA05WakeRuntime.from_login_home()


def build_live_cloud_dependencies() -> LiveCloudPocDependencies:
    return production_live_cloud_dependencies()


def live_cloud_talk_gate_available() -> bool:
    return managed_live_cloud_talk_gate_available()


def _live_cloud_talk_gate_available_or_false() -> bool:
    try:
        return live_cloud_talk_gate_available()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        return False


def confirm_live_cloud_disclosure() -> bool:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return False
    return typer.confirm(
        "Send this supervised turn to OpenAI for transcription, reasoning, and speech?",
        default=False,
    )


def _build_live_cloud_dependencies() -> LiveCloudPocDependencies:
    try:
        return build_live_cloud_dependencies()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        raise ReachyTalkError from None


def _build_reachy_talk_runtime(*, live: bool = False) -> ReachyA05TalkRuntime:
    try:
        runtime = build_reachy_talk_runtime()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        typer.echo("reachy-talk-runtime-unavailable", err=True)
        raise typer.Exit(code=70) from None
    run_method = "run_live_cloud_turn" if live else "run_fake_turn"
    if not callable(getattr(runtime, "readiness", None)) or not callable(
        getattr(runtime, run_method, None)
    ):
        typer.echo("reachy-talk-runtime-unavailable", err=True)
        raise typer.Exit(code=70)
    return runtime


def _build_reachy_wake_runtime(*, live: bool = False) -> ReachyA05WakeRuntime:
    try:
        runtime = build_reachy_wake_runtime()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        typer.echo("reachy-talk-runtime-unavailable", err=True)
        raise typer.Exit(code=70) from None
    run_method = "run_live_cloud_turn" if live else "run_fake_turn"
    if not callable(getattr(runtime, "readiness", None)) or not callable(
        getattr(runtime, run_method, None)
    ):
        typer.echo("reachy-talk-runtime-unavailable", err=True)
        raise typer.Exit(code=70)
    return runtime


def _require_reachy_hardware_opt_in() -> None:
    if os.environ.get(_HARDWARE_OPT_IN_ENV) != "1":
        typer.echo(_PHYSICAL_SUPERVISION_REQUIRED, err=True)
        raise typer.Exit(code=70)


def _require_live_cloud_opt_in() -> None:
    if os.environ.get(_LIVE_CLOUD_OPT_IN_ENV) != "1" or confirm_live_cloud_disclosure() is not True:
        typer.echo(_LIVE_CLOUD_APPROVAL_REQUIRED, err=True)
        raise typer.Exit(code=70)


def _unsupported_talk_mode() -> None:
    typer.echo("unsupported-talk-mode", err=True)
    raise typer.Exit(code=65)
