from __future__ import annotations

import asyncio
import json
import os
import stat
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

import pytest
import tuntun_core.adapters.poc.phase1_hardware_harness as harness_adapter
import tuntun_core.services.poc.phase1_hardware_harness as harness_module
from tuntun_contracts.base import (
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_core.adapters.poc.phase1_hardware_harness import (
    read_owner_only_phase1_poc_artifact,
    write_owner_only_phase1_poc_evidence,
)
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocEvidenceError,
    verify_phase1_poc_evidence,
)
from tuntun_core.services.poc.phase1_hardware_harness import (
    LanguageKey,
    Phase1PocAudioShapeObservation,
    Phase1PocHardwareHarnessError,
    Phase1PocHardwareObservations,
    Phase1PocProviderAttemptObservation,
    Phase1PocSafetyObservation,
    Phase1PocSimulatedTurnObservation,
    Phase1PocTurnObservation,
)

import scripts.collect_phase1_poc_hardware_evidence as collector_script

SOURCE_COMMIT = "a" * 40
A05_SHA256 = "b" * 64
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
WAKE_MODEL_SHA256 = "1" * 64
STOP_MODEL_SHA256 = "2" * 64
VAD_MODEL_SHA256 = "3" * 64
PRIVATE_SENTINEL = "private sentinel: guest said open the family vault"


class _Collector:
    def collect(self) -> Phase1PocHardwareObservations:
        languages: tuple[LanguageKey, ...] = (
            ("english",) * 10 + ("hindi",) * 10 + ("hinglish",) * 10
        )
        return Phase1PocHardwareObservations(
            audio_shape=Phase1PocAudioShapeObservation(
                sample_rate_hz=16_000,
                channel_count=1,
                sample_width_bytes=2,
                observed_frame_count=16_000,
                dropped_frame_count=0,
                discontinuity_count=0,
                non_monotonic_timestamp_count=0,
            ),
            turn_records=tuple(
                Phase1PocTurnObservation(
                    trial_index=index,
                    language=language,
                    completed=True,
                    language_matched=True,
                    wake_ack_ms=200,
                    first_audio_ms=2_500,
                    duplicate_request_count=0,
                    duplicate_speech_count=0,
                    late_playback_count=0,
                    continued_after_cancellation_count=0,
                    unbounded_task_count=0,
                    unbounded_queue_count=0,
                )
                for index, language in enumerate(languages, start=1)
            ),
            simulated_turn_records=tuple(
                Phase1PocSimulatedTurnObservation(
                    trial_index=index,
                    duplicate_request_count=0,
                    duplicate_speech_count=0,
                    late_playback_count=0,
                    continued_after_cancellation_count=0,
                    unbounded_task_count=0,
                    unbounded_queue_count=0,
                )
                for index in range(1, 51)
            ),
            safety_records=tuple(
                Phase1PocSafetyObservation(
                    trial_index=index,
                    kind="stop" if index <= 10 else "privacy",
                    latency_ms=125,
                    new_outbound_media_blocked=True,
                    capture_stopped=True,
                    playback_stopped=True,
                    motion_stopped=True,
                    owned_buffers_cleared=True,
                    acknowledged=True,
                )
                for index in range(1, 21)
            ),
            provider_attempts=tuple(
                Phase1PocProviderAttemptObservation(
                    attempt_index=index,
                    reservation_sha256=f"{1_000 + index:064x}",
                    disposition="settled",
                    provider_receipt_sha256=f"{2_000 + index:064x}",
                    reserved_cost_micro_sgd=1_000_000,
                    charged_cost_micro_sgd=500_000,
                    retry_count=0,
                    redirect_count=0,
                    route_reviewed=True,
                )
                for index in range(1, 31)
            ),
            retention_counts={
                "prewake_cloud_byte_count": 0,
                "retained_raw_audio_count": 0,
                "retained_transcript_count": 0,
                "retained_prompt_count": 0,
                "retained_answer_count": 0,
                "retained_provider_body_count": 0,
                "sentinel_finding_count": 0,
            },
            resource_counts={
                "orphan_task_count": 0,
                "file_descriptor_growth_count": 0,
                "queue_growth_count": 0,
            },
            fault_outcomes={
                kind: {
                    "safe_local_error": True,
                    "no_unbounded_retry": True,
                    "no_duplicate_speech": True,
                    "no_stale_continuation": True,
                    "budget_reconciled": True,
                }
                for kind in PHASE1_POC_FAULT_KINDS
            },
            owner_decision="keep",
        )


class _PrivateRuntimeErrorCollector:
    def collect(self) -> Phase1PocHardwareObservations:
        raise RuntimeError(PRIVATE_SENTINEL)


class _PrivateBaseException(BaseException):
    pass


class _PrivateBaseExceptionCollector:
    def collect(self) -> Phase1PocHardwareObservations:
        raise _PrivateBaseException(PRIVATE_SENTINEL)


class _HostilePathLike:
    def __fspath__(self) -> str:
        raise ValueError(PRIVATE_SENTINEL)


class _BytesPathLike:
    def __fspath__(self) -> bytes:
        return PRIVATE_SENTINEL.encode("utf-8")


class _RuntimeErrorPathLike:
    def __fspath__(self) -> str:
        raise RuntimeError(PRIVATE_SENTINEL)


class _PrivateBaseExceptionPathLike:
    def __fspath__(self) -> str:
        raise _PrivateBaseException(PRIVATE_SENTINEL)


class _ControlFlowPathLike:
    def __init__(self, exception: BaseException) -> None:
        self._exception = exception

    def __fspath__(self) -> str:
        raise self._exception


def _arguments(output: Path) -> list[str]:
    return [
        "--output",
        str(output),
        "--expected-source-commit",
        SOURCE_COMMIT,
        "--expected-a05-evidence-sha256",
        A05_SHA256,
        "--expected-capability-report-sha256",
        CAPABILITY_SHA256,
        "--expected-commissioning-state-sha256",
        COMMISSIONING_SHA256,
        "--expected-runtime-inventory-sha256",
        RUNTIME_SHA256,
        "--expected-wake-model-receipt-sha256",
        WAKE_MODEL_SHA256,
        "--expected-stop-model-receipt-sha256",
        STOP_MODEL_SHA256,
        "--expected-vad-model-receipt-sha256",
        VAD_MODEL_SHA256,
    ]


def _gate_env() -> dict[str, str]:
    return {
        "TUNTUN_ALLOW_REACHY_HARDWARE": "1",
        "TUNTUN_PHASE1_POC_HARDWARE": "1",
        "TUNTUN_PHASE1_POC_TRUSTED_PREREQUISITES": "1",
    }


def _write_owner_private(path: Path, raw: bytes, *, mode: int = 0o600) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)


def _journal_value() -> dict[str, object]:
    observations = _Collector().collect()
    return {
        "schema_version": "tuntun.phase1-poc-run-journal.v1",
        "trust_state": "owner-private-untrusted",
        "production_emitter_status": "missing-production-emitter-seam",
        "audio_shape": asdict(observations.audio_shape),
        "turn_records": [asdict(record) for record in observations.turn_records],
        "simulated_turn_records": [
            asdict(record) for record in observations.simulated_turn_records
        ],
        "safety_records": [asdict(record) for record in observations.safety_records],
        "fault_outcomes": [
            {"kind": kind, **dict(outcome)} for kind, outcome in observations.fault_outcomes.items()
        ],
        "provider_attempts": [asdict(record) for record in observations.provider_attempts],
    }


def _report_value(run_journal_sha256: str) -> dict[str, object]:
    observations = _Collector().collect()
    return {
        "schema_version": "tuntun.phase1-poc-collector-report.v1",
        "run_journal_sha256": run_journal_sha256,
        "trust_state": "owner-private-untrusted",
        "production_emitter_status": "missing-production-emitter-seam",
        "retention": dict(observations.retention_counts),
        "resources": dict(observations.resource_counts),
        "owner_decision": observations.owner_decision,
    }


def _journal_record(field_name: str) -> dict[str, object]:
    records = cast(list[dict[str, object]], _journal_value()[field_name])
    return dict(records[0])


def _write_owner_private_artifacts(
    tmp_path: Path,
    *,
    journal_raw: bytes | None = None,
    report_raw: bytes | None = None,
    journal_mode: int = 0o600,
    report_mode: int = 0o600,
) -> tuple[Path, str, Path, str]:
    artifact_root = tmp_path.resolve(strict=True)
    journal_path = artifact_root / "phase1-poc-run-journal.json"
    raw_journal = canonical_mapping_bytes(_journal_value()) if journal_raw is None else journal_raw
    journal_sha256 = sha256(raw_journal).hexdigest()
    raw_report = (
        canonical_mapping_bytes(_report_value(journal_sha256)) if report_raw is None else report_raw
    )
    report_sha256 = sha256(raw_report).hexdigest()
    _write_owner_private(journal_path, raw_journal, mode=journal_mode)
    report_path = artifact_root / "phase1-poc-collector-report.json"
    _write_owner_private(report_path, raw_report, mode=report_mode)
    return journal_path, journal_sha256, report_path, report_sha256


def _arguments_with_artifacts(
    output: Path,
    journal_path: Path,
    journal_sha256: str,
    report_path: Path,
    report_sha256: str,
) -> list[str]:
    return [
        *_arguments(output),
        "--run-journal",
        str(journal_path),
        "--expected-run-journal-sha256",
        journal_sha256,
        "--collector-report",
        str(report_path),
        "--expected-collector-report-sha256",
        report_sha256,
    ]


def _parse_untrusted_envelope(raw: bytes) -> harness_module.Phase1PocUntrustedEvidenceEnvelopeV1:
    return parse_contract_json(
        harness_module.Phase1PocUntrustedEvidenceEnvelopeV1,
        raw,
        max_bytes=262_144,
        require_canonical=True,
    )


def _assert_embedded_evidence_verifies(
    envelope: harness_module.Phase1PocUntrustedEvidenceEnvelopeV1,
) -> None:
    result = verify_phase1_poc_evidence(
        canonical_bytes(envelope.evidence),
        expected_source_commit=SOURCE_COMMIT,
        expected_a05_evidence_sha256=A05_SHA256,
        expected_capability_report_sha256=CAPABILITY_SHA256,
        expected_commissioning_state_sha256=COMMISSIONING_SHA256,
        expected_runtime_inventory_sha256=RUNTIME_SHA256,
        expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
        expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
        expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
    )
    assert result.accepted is False


def _assert_no_output_temporaries(parent: Path, final_name: str) -> None:
    assert list(parent.glob(f".{final_name}.tmp-*")) == []


def _adapter_os_module() -> Any:
    adapter_module = cast(Any, harness_adapter)
    return adapter_module.os


def test_script_rejects_before_collector_construction_without_exact_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    constructed = False

    def factory() -> _Collector:
        nonlocal constructed
        constructed = True
        return _Collector()

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments(output),
            environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"},
            collector_factory=factory,
        )

    assert raised.value.code == 70
    assert constructed is False
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-hardware-gate-denied\n"


def test_script_fails_closed_when_no_trusted_collector_is_wired(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    with pytest.raises(SystemExit) as raised:
        collector_script.main(_arguments(output), environ=_gate_env())

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-hardware-collector-unavailable\n"


def test_script_rejects_incomplete_owner_private_artifact_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, _report_path, _report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            [
                *_arguments(output),
                "--run-journal",
                str(journal_path),
                "--expected-run-journal-sha256",
                journal_sha256,
            ],
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-inputs-incomplete\n"


def test_script_rejects_mixed_injected_collector_and_owner_private_artifacts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )
    constructed = False

    def factory() -> _Collector:
        nonlocal constructed
        constructed = True
        return _Collector()

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
            collector_factory=factory,
        )

    assert raised.value.code == 70
    assert constructed is False
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-inputs-mixed\n"


def test_owner_private_artifact_reader_accepts_string_path_inputs(tmp_path: Path) -> None:
    journal_path, journal_sha256, _report_path, _report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )

    assert (
        read_owner_only_phase1_poc_artifact(str(journal_path), expected_sha256=journal_sha256)
        == journal_path.read_bytes()
    )


@pytest.mark.parametrize("path_value", (_HostilePathLike(), _BytesPathLike(), object()))
def test_owner_private_artifact_reader_normalizes_hostile_path_inputs(
    path_value: object,
) -> None:
    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-owner-private-input-rejected$",
    ) as raised:
        read_owner_only_phase1_poc_artifact(
            cast(Any, path_value),
            expected_sha256="0" * 64,
        )

    assert raised.value.__cause__ is None
    assert PRIVATE_SENTINEL not in str(raised.value)
    assert PRIVATE_SENTINEL not in repr(raised.value)


@pytest.mark.parametrize(
    "path_value",
    (_RuntimeErrorPathLike(), _PrivateBaseExceptionPathLike()),
)
@pytest.mark.parametrize("operation", ("read", "write"))
def test_owner_private_paths_normalize_private_fspath_failures(
    tmp_path: Path,
    path_value: object,
    operation: str,
) -> None:
    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="phase1-poc-(owner-private-input|output)-rejected",
    ) as raised:
        if operation == "read":
            read_owner_only_phase1_poc_artifact(path_value, expected_sha256="0" * 64)
        else:
            write_owner_only_phase1_poc_evidence(path_value, b"{}")

    assert raised.value.__cause__ is None
    assert PRIVATE_SENTINEL not in str(raised.value)
    assert PRIVATE_SENTINEL not in repr(raised.value)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "exception",
    (
        asyncio.CancelledError(PRIVATE_SENTINEL),
        KeyboardInterrupt(PRIVATE_SENTINEL),
        SystemExit(33),
        GeneratorExit(PRIVATE_SENTINEL),
    ),
)
@pytest.mark.parametrize("operation", ("read", "write"))
def test_owner_private_paths_propagate_control_flow_fspath_failures(
    exception: BaseException,
    operation: str,
) -> None:
    with pytest.raises(type(exception)) as raised:
        if operation == "read":
            read_owner_only_phase1_poc_artifact(
                _ControlFlowPathLike(exception),
                expected_sha256="0" * 64,
            )
        else:
            write_owner_only_phase1_poc_evidence(_ControlFlowPathLike(exception), b"{}")

    if isinstance(exception, SystemExit):
        assert cast(SystemExit, raised.value).code == 33


def test_owner_only_output_writer_rejects_relative_output_path(tmp_path: Path) -> None:
    absolute_target = tmp_path / "relative-phase1-poc.json"
    relative_target = Path(os.path.relpath(absolute_target, Path.cwd()))
    try:
        with pytest.raises(
            Phase1PocHardwareHarnessError,
            match="^phase1-poc-output-rejected$",
        ):
            write_owner_only_phase1_poc_evidence(relative_target, b"{}")
    finally:
        absolute_target.unlink(missing_ok=True)

    _assert_no_output_temporaries(tmp_path, "relative-phase1-poc.json")


def test_owner_only_output_writer_rejects_symlinked_parent(tmp_path: Path) -> None:
    safe_parent = tmp_path / "safe-parent"
    safe_parent.mkdir(mode=0o700)
    symlink_parent = tmp_path / "safe-parent-link"
    symlink_parent.symlink_to(safe_parent, target_is_directory=True)
    output = symlink_parent / "phase1-poc.json"

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ):
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert output.exists() is False
    _assert_no_output_temporaries(safe_parent, output.name)


def test_owner_only_output_writer_rejects_unsafe_parent_mode(tmp_path: Path) -> None:
    unsafe_parent = tmp_path / "unsafe-parent"
    unsafe_parent.mkdir(mode=0o700)
    os.chmod(unsafe_parent, 0o777)
    output = unsafe_parent / "phase1-poc.json"

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ):
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert output.exists() is False
    _assert_no_output_temporaries(unsafe_parent, output.name)


def test_owner_only_output_writer_cleans_temp_after_partial_write_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"
    calls = 0

    def partial_then_zero(_fd: int, raw: bytes) -> int:
        nonlocal calls
        calls += 1
        return 1 if calls == 1 and raw else 0

    monkeypatch.setattr(_adapter_os_module(), "write", partial_then_zero)

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ):
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert output.exists() is False
    _assert_no_output_temporaries(tmp_path, output.name)


def test_owner_only_output_writer_cleans_temp_after_file_fsync_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"

    def fail_fsync(_fd: int) -> None:
        raise OSError(PRIVATE_SENTINEL)

    monkeypatch.setattr(_adapter_os_module(), "fsync", fail_fsync)

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ) as raised:
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert raised.value.__cause__ is None
    assert PRIVATE_SENTINEL not in str(raised.value)
    assert output.exists() is False
    _assert_no_output_temporaries(tmp_path, output.name)


def test_owner_only_output_writer_cleans_temp_after_close_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"
    real_close = _adapter_os_module().close
    failed = False

    def fail_first_close(fd: int) -> None:
        nonlocal failed
        if not failed:
            failed = True
            raise OSError(PRIVATE_SENTINEL)
        real_close(fd)

    monkeypatch.setattr(_adapter_os_module(), "close", fail_first_close)

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ) as raised:
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert raised.value.__cause__ is None
    assert PRIVATE_SENTINEL not in str(raised.value)
    assert output.exists() is False
    _assert_no_output_temporaries(tmp_path, output.name)


def test_owner_only_output_writer_cleans_temp_after_link_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"

    def fail_link(_src: object, _dst: object, **_kwargs: object) -> None:
        raise OSError(PRIVATE_SENTINEL)

    monkeypatch.setattr(_adapter_os_module(), "link", fail_link)

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ) as raised:
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert raised.value.__cause__ is None
    assert PRIVATE_SENTINEL not in str(raised.value)
    assert output.exists() is False
    _assert_no_output_temporaries(tmp_path, output.name)


def test_owner_only_output_writer_removes_final_after_directory_fsync_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"

    def fail_directory_fsync(_path: Path) -> None:
        raise OSError(PRIVATE_SENTINEL)

    monkeypatch.setattr(harness_adapter, "_fsync_owner_private_directory", fail_directory_fsync)

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-rejected$",
    ) as raised:
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert raised.value.__cause__ is None
    assert PRIVATE_SENTINEL not in str(raised.value)
    assert output.exists() is False
    _assert_no_output_temporaries(tmp_path, output.name)


def test_owner_only_output_writer_does_not_overwrite_destination_race(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"
    existing = b"existing-owner-private-output"

    def race_existing_destination(_src: object, dst: object, **_kwargs: object) -> None:
        Path(cast(str, dst)).write_bytes(existing)
        os.chmod(cast(str, dst), 0o600)
        raise FileExistsError

    monkeypatch.setattr(_adapter_os_module(), "link", race_existing_destination)

    with pytest.raises(
        Phase1PocHardwareHarnessError,
        match="^phase1-poc-output-exists$",
    ):
        write_owner_only_phase1_poc_evidence(output, b"{}")

    assert output.read_bytes() == existing
    _assert_no_output_temporaries(tmp_path, output.name)


def test_owner_only_output_writer_publishes_canonical_envelope_atomically(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    assert (
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )
        == 0
    )

    opened = output.stat(follow_symlinks=False)
    assert stat.S_ISREG(opened.st_mode)
    assert stat.S_IMODE(opened.st_mode) == 0o600
    assert opened.st_uid == os.geteuid()
    assert opened.st_nlink == 1
    _parse_untrusted_envelope(output.read_bytes())
    _assert_no_output_temporaries(tmp_path, output.name)
    assert capsys.readouterr().out == "phase1-poc-hardware-evidence=written-untrusted\n"


def test_script_rejects_relative_owner_private_artifact_paths(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )
    relative_journal_path = Path(os.path.relpath(journal_path, Path.cwd()))

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                relative_journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


@pytest.mark.parametrize(
    "bad_journal",
    (
        b"{",
        json.dumps(_journal_value(), indent=2, sort_keys=True).encode("utf-8") + b"\n",
        b'{"schema_version":"tuntun.phase1-poc-run-journal.v1","schema_version":"shadow"}',
    ),
)
def test_script_rejects_malformed_noncanonical_or_duplicate_key_journal(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_journal: bytes,
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path,
        journal_raw=bad_journal,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


@pytest.mark.parametrize(
    "bad_report",
    (
        b"{",
        json.dumps(_report_value("4" * 64), indent=2, sort_keys=True).encode("utf-8") + b"\n",
        b'{"schema_version":"tuntun.phase1-poc-collector-report.v1","schema_version":"shadow"}',
    ),
)
def test_script_rejects_malformed_noncanonical_or_duplicate_key_report(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_report: bytes,
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path,
        report_raw=bad_report,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_rejects_owner_private_artifact_hash_mismatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, _journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                "0" * 64,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_rejects_collector_report_bound_to_different_journal_hash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    report_raw = canonical_mapping_bytes(_report_value("4" * 64))
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path,
        report_raw=report_raw,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


@pytest.mark.parametrize("artifact", ("journal", "report"))
def test_script_rejects_oversized_owner_private_artifact(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    artifact: str,
) -> None:
    output = tmp_path / "phase1-poc.json"
    oversized_raw = b"{" + (b" " * 262_144)
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path,
        journal_raw=oversized_raw if artifact == "journal" else None,
        report_raw=oversized_raw if artifact == "report" else None,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


@pytest.mark.parametrize("artifact", ("journal", "report"))
def test_script_rejects_owner_private_artifact_with_unsafe_mode(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    artifact: str,
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path,
        journal_mode=0o644 if artifact == "journal" else 0o600,
        report_mode=0o644 if artifact == "report" else 0o600,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_rejects_owner_private_artifact_with_unsafe_owner(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )
    real_euid = os.geteuid()
    fake_euid = real_euid + 1 if real_euid != 65_534 else real_euid - 1
    monkeypatch.setattr(os, "geteuid", lambda: fake_euid)

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_rejects_owner_private_artifact_in_unsafe_parent_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    unsafe_parent = tmp_path / "unsafe-parent"
    unsafe_parent.mkdir(mode=0o700)
    os.chmod(unsafe_parent, 0o777)
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        unsafe_parent
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_rejects_owner_private_artifact_symlink(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )
    symlink = tmp_path / "phase1-poc-collector-report-link.json"
    symlink.symlink_to(report_path)

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                symlink,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_rejects_owner_private_artifact_symlinked_ancestor(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    artifact_root = tmp_path / "artifact-root"
    artifact_root.mkdir(mode=0o700)
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        artifact_root
    )
    symlinked_root = tmp_path / "artifact-root-link"
    symlinked_root.symlink_to(artifact_root, target_is_directory=True)

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                symlinked_root / journal_path.name,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


@pytest.mark.parametrize(
    "forbidden_update",
    (
        {"raw_audio": "private household speech"},
        {"turn_records": [{**_journal_record("turn_records"), "transcript": "hello"}]},
        {"provider_attempts": [{**_journal_record("provider_attempts"), "provider_body": {}}]},
    ),
)
def test_script_rejects_forbidden_owner_private_content_fields(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    forbidden_update: dict[str, object],
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal = _journal_value()
    journal.update(forbidden_update)
    journal_raw = canonical_mapping_bytes(journal)
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path,
        journal_raw=journal_raw,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    assert raised.value.code == 70
    assert output.exists() is False
    assert capsys.readouterr().err == "phase1-poc-owner-private-input-rejected\n"


def test_script_normalizes_owner_private_artifact_failures_without_private_text(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "phase1-poc.json"
    private_path = tmp_path / PRIVATE_SENTINEL.replace(" ", "-")
    private_path.mkdir(mode=0o700)
    report = _report_value("4" * 64)
    report["private_note"] = PRIVATE_SENTINEL
    report_raw = canonical_mapping_bytes(report)
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        private_path,
        report_raw=report_raw,
    )

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )

    captured = capsys.readouterr()
    assert raised.value.code == 70
    assert output.exists() is False
    assert captured.err == "phase1-poc-owner-private-input-rejected\n"
    assert PRIVATE_SENTINEL not in captured.err
    assert str(private_path) not in captured.err
    assert PRIVATE_SENTINEL not in captured.out
    assert str(private_path) not in captured.out


def test_script_writes_untrusted_evidence_from_explicit_owner_private_artifacts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"
    journal_path, journal_sha256, report_path, report_sha256 = _write_owner_private_artifacts(
        tmp_path
    )

    assert (
        collector_script.main(
            _arguments_with_artifacts(
                output,
                journal_path,
                journal_sha256,
                report_path,
                report_sha256,
            ),
            environ=_gate_env(),
        )
        == 0
    )

    assert output.exists()
    assert output.stat().st_mode & 0o777 == 0o600
    raw = output.read_bytes()
    assert b"owner-private-untrusted" in raw
    assert b"missing-production-emitter-seam" in raw
    with pytest.raises(Phase1PocEvidenceError, match="phase1-poc-evidence-rejected"):
        verify_phase1_poc_evidence(
            raw,
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
        )
    envelope = _parse_untrusted_envelope(raw)
    assert envelope.trust_state == "owner-private-untrusted"
    assert envelope.production_emitter_status == "missing-production-emitter-seam"
    assert (
        envelope.phase1_poc_evidence_sha256
        == sha256(canonical_bytes(envelope.evidence)).hexdigest()
    )
    _assert_embedded_evidence_verifies(envelope)
    with pytest.raises(Phase1PocEvidenceError, match="phase1-poc-evidence-rejected"):
        verify_phase1_poc_evidence(
            canonical_bytes(envelope.evidence),
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
            require_accepted=True,
        )
    assert capsys.readouterr().out == "phase1-poc-hardware-evidence=written-untrusted\n"


def test_untrusted_evidence_envelope_rejects_tampered_hash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    assert (
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )
        == 0
    )

    envelope = _parse_untrusted_envelope(output.read_bytes())
    tampered = envelope.model_dump(mode="python")
    tampered["phase1_poc_evidence_sha256"] = "0" * 64
    with pytest.raises(ContractParseError, match="contract JSON schema rejected"):
        _parse_untrusted_envelope(canonical_mapping_bytes(tampered))
    assert capsys.readouterr().out == "phase1-poc-hardware-evidence=written-untrusted\n"


def test_untrusted_evidence_envelope_rejects_tampered_embedded_evidence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    assert (
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )
        == 0
    )

    envelope = _parse_untrusted_envelope(output.read_bytes())
    tampered = envelope.model_dump(mode="python")
    evidence = cast(dict[str, object], tampered["evidence"])
    evidence["source_commit"] = "f" * 40
    with pytest.raises(ContractParseError, match="contract JSON schema rejected"):
        _parse_untrusted_envelope(canonical_mapping_bytes(tampered))
    assert capsys.readouterr().out == "phase1-poc-hardware-evidence=written-untrusted\n"


def test_script_writes_owner_only_untrusted_envelope_from_injected_collector(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "phase1-poc.json"

    assert (
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )
        == 0
    )

    assert output.exists()
    assert output.stat().st_mode & 0o777 == 0o600
    assert b"secret family utterance" not in output.read_bytes()
    with pytest.raises(Phase1PocEvidenceError, match="phase1-poc-evidence-rejected"):
        verify_phase1_poc_evidence(
            output.read_bytes(),
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
        )
    envelope = _parse_untrusted_envelope(output.read_bytes())
    _assert_embedded_evidence_verifies(envelope)
    with pytest.raises(Phase1PocEvidenceError, match="phase1-poc-evidence-rejected"):
        verify_phase1_poc_evidence(
            canonical_bytes(envelope.evidence),
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
            require_accepted=True,
        )
    assert capsys.readouterr().out == "phase1-poc-hardware-evidence=written-untrusted\n"


@pytest.mark.parametrize(
    "collector_factory",
    (_PrivateRuntimeErrorCollector, _PrivateBaseExceptionCollector),
)
def test_script_normalizes_collector_failures_without_private_text(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    collector_factory: collector_script.CollectorFactory,
) -> None:
    output = tmp_path / "phase1-poc.json"

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=collector_factory,
        )

    captured = capsys.readouterr()
    assert raised.value.code == 70
    assert output.exists() is False
    assert captured.err == "phase1-poc-hardware-evidence-rejected\n"
    assert PRIVATE_SENTINEL not in captured.err
    assert PRIVATE_SENTINEL not in captured.out


@pytest.mark.parametrize(
    "exception",
    (
        asyncio.CancelledError(PRIVATE_SENTINEL),
        KeyboardInterrupt(PRIVATE_SENTINEL),
        SystemExit(31),
        GeneratorExit(PRIVATE_SENTINEL),
    ),
)
def test_script_reraises_collector_control_flow_exceptions(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    exception: BaseException,
) -> None:
    output = tmp_path / "phase1-poc.json"

    class Collector:
        def collect(self) -> Phase1PocHardwareObservations:
            raise exception

    with pytest.raises(type(exception)) as raised:
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=Collector,
        )

    captured = capsys.readouterr()
    assert output.exists() is False
    assert captured.out == ""
    assert captured.err == ""
    if isinstance(exception, SystemExit):
        assert isinstance(raised.value, SystemExit)
        assert raised.value.code == 31


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO support required")
def test_script_refuses_existing_output_node(tmp_path: Path) -> None:
    output = tmp_path / "phase1-poc.fifo"
    os.mkfifo(output, mode=0o600)

    with pytest.raises(SystemExit) as raised:
        collector_script.main(
            _arguments(output),
            environ=_gate_env(),
            collector_factory=_Collector,
        )

    assert raised.value.code == 70
