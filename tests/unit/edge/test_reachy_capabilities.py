from __future__ import annotations

import builtins
import importlib
import os
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
import tuntun_edge.diagnostics.capability as task0_capability
from pydantic import ValidationError
from tuntun_contracts.base import ContractModel, canonical_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_contracts.speech import AudioFormat
from tuntun_edge.config import (
    EdgeConfig,
    ReachyHardwareConfig,
    ReachyNetworkConfigV1,
    load_edge_config,
)
from tuntun_edge.reachy.probe import (
    REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT,
    TUNTUN_TRANSPORT_AUDIO_FORMAT,
    CapabilityReport,
    ReachyCapabilityEvidenceV1,
    ReachyCapabilityEvidenceV2,
    ReachyCapabilityReportV1,
    ReachyHardwareNotAllowedError,
    ReachyHardwareProbeUnavailableError,
    ReachyMediaFacts,
    ReachyRtcFacts,
    probe_reachy_capabilities,
    probe_reachy_hardware_capabilities,
    synthetic_reachy_capabilities,
)

probe_module = importlib.import_module("tuntun_edge.reachy.probe")

_PathFileArgument = str | bytes | os.PathLike[str] | os.PathLike[bytes]
_FileArgument = int | _PathFileArgument

PRIVATE_TOKENS = (
    "kitchen-reachy",
    "192.168.1.42",
    "aa:bb:cc:dd:ee:ff",
    "reachy-serial",
    "sanjay",
    "/Users/sanjay",
    "HomeWifi",
    "ssh-ed25519",
    "BEGIN OPENSSH PRIVATE KEY",
    "transcript",
    "RIFF",
    "operator note",
)


class RawFakeSource:
    sdk_version = "1.2.3"
    daemon_version = "4.5.6"
    native_capture_media = ReachyMediaFacts(
        sample_format="float32_le",
        sample_rate_hz=16000,
        channels=2,
        interleaved=True,
        channel_layout="stereo",
        evidence_basis="physical_observed",
    )
    native_playback_media = ReachyMediaFacts(
        sample_format="float32_le",
        sample_rate_hz=16000,
        channels=2,
        interleaved=True,
        channel_layout="stereo",
        evidence_basis="physical_observed",
    )
    aec_available = True
    doa_available = False
    daemon_ports: tuple[int, ...] = (8000, 8001)
    secure_key_storage_available = True
    managed_app_lock_available = True
    competing_controller_detectable = True
    stop_during_playback_tested = True
    rtc_available = True
    rtc_cold_boot_retains_utc = True
    rtc_max_drift_seconds_30d: float | None = 5.0


class HostileProvenanceSource(RawFakeSource):
    source = "synthetic"
    probe_version = "999.999.999"


def _synthetic_report_dict() -> dict[str, object]:
    return synthetic_reachy_capabilities().model_dump()


def _legacy_v1_report_dict() -> dict[str, object]:
    return {
        "schema_version": "tuntun.reachy-capability-report.v1",
        "source": "hardware",
        "probe_version": "0.1.0",
        "sdk_version": "1.2.3",
        "daemon_version": "4.5.6",
        "input_rate_hz": 16000,
        "input_channels": 1,
        "output_rate_hz": 16000,
        "output_channels": 1,
        "aec_available": True,
        "doa_available": False,
        "daemon_ports": (8000, 8001),
        "secure_key_storage_available": True,
        "managed_app_lock_available": True,
        "competing_controller_detectable": True,
        "stop_during_playback_tested": True,
        "rtc_available": True,
        "rtc_cold_boot_retains_utc": True,
        "rtc_max_drift_seconds_30d": 5.0,
        "rtc_qualified": True,
    }


def _valid_hardware_report_dict() -> dict[str, object]:
    report = probe_module._build_capability_report(RawFakeSource(), report_source="hardware")

    assert type(report) is CapabilityReport
    return report.model_dump()


def _rtc_fact_dict() -> dict[str, object]:
    return {
        "rtc_available": True,
        "unplugged_cold_boot_retained": True,
        "real_drift_measurement_days": 30,
        "max_observed_drift_seconds": 5.0,
        "rtc_qualified": True,
    }


def _task0_version_observation(
    value: str,
    source: task0_capability.RuntimeVersionSource,
) -> task0_capability.RuntimeVersionObservation:
    return task0_capability.RuntimeVersionObservation(
        source=source,
        raw=f"{value}\n".encode("ascii"),
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
    )


def _task0_runtime_artifact(
    *,
    distribution: str,
    version: str,
    source: task0_capability.RuntimeVersionSource,
    artifact: bytes,
) -> task0_capability.RuntimeArtifactObservation:
    return task0_capability.RuntimeArtifactObservation(
        distribution=distribution,
        version=_task0_version_observation(version, source),
        artifact=artifact,
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
    )


def _trusted_task0_runtime_builder() -> task0_capability.RuntimeObservationBuilder:
    observed = task0_capability.ObservedEvidence(observation="observed")
    return task0_capability.RuntimeObservationBuilder(
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
        daemon_evidence=observed,
        sdk_evidence=observed,
        interpreter_evidence=observed,
        sdk_artifact=_task0_runtime_artifact(
            distribution="reachy-mini",
            version="1.2.3",
            source=task0_capability.RuntimeVersionSource.PACKAGE_METADATA,
            artifact=b"trusted-reachy-mini-runtime",
        ),
        daemon_artifact=_task0_runtime_artifact(
            distribution="reachy-daemon",
            version="4.5.6",
            source=task0_capability.RuntimeVersionSource.DAEMON_PROTOCOL,
            artifact=b"trusted-loopback-daemon-status",
        ),
        interpreter=task0_capability.InterpreterVersionObservation(
            version=(3, 12, 14),
            abi="cp312",
            constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
        ),
        dependencies=(
            _task0_runtime_artifact(
                distribution="websockets",
                version="15.0.1",
                source=task0_capability.RuntimeVersionSource.PACKAGE_METADATA,
                artifact=b"trusted-websockets-runtime",
            ),
        ),
        daemon_available=task0_capability.CheckStatus.PASSED,
        sdk_daemon_match=task0_capability.CheckStatus.PASSED,
        interpreter_supported=task0_capability.CheckStatus.PASSED,
    )


def _trusted_task0_media_builder() -> task0_capability.MediaObservationBuilder:
    observed = task0_capability.ObservedEvidence(observation="observed")
    native_format = AudioFormat(
        sample_format="float32_le",
        sample_rate_hz=16_000,
        channels=2,
        interleaved=True,
        channel_layout="stereo",
    )
    return task0_capability.MediaObservationBuilder(
        task0_capability.MediaObservation(
            native_input_evidence=observed,
            native_output_evidence=observed,
            native_input_format=native_format,
            native_output_format=native_format,
            microphone_capture=task0_capability.CheckStatus.PASSED,
            speaker_playback=task0_capability.CheckStatus.PASSED,
            camera_frame_observed=task0_capability.CheckStatus.PASSED,
            playback_stop=task0_capability.CheckStatus.PASSED,
            aec=task0_capability.CapabilityStatus.UNAVAILABLE,
            doa=task0_capability.CapabilityStatus.UNAVAILABLE,
        ),
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
    )


def _trusted_task0_safety_builder() -> task0_capability.SafetyObservationBuilder:
    return task0_capability.SafetyObservationBuilder(
        task0_capability.SafetyObservation(
            movement_enumerated=task0_capability.CheckStatus.PASSED,
            motion_stop=task0_capability.CheckStatus.PASSED,
            app_lock=task0_capability.CheckStatus.PASSED,
            controller_detection=task0_capability.CheckStatus.PASSED,
            controller_collision_clear=task0_capability.CheckStatus.PASSED,
            local_capture_input=task0_capability.CapabilityStatus.AVAILABLE,
            local_stop_input=task0_capability.CapabilityStatus.AVAILABLE,
        ),
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
    )


def _trusted_task0_host_builder() -> task0_capability.HostObservationBuilder:
    return task0_capability.HostObservationBuilder(
        task0_capability.HostObservation(
            resource_evidence=task0_capability.ObservedEvidence(observation="observed"),
            network_topology=task0_capability.CheckStatus.PASSED,
            bind_surface=task0_capability.CheckStatus.PASSED,
            ssh_boundary=task0_capability.CheckStatus.PASSED,
            resource_limits=task0_capability.CheckStatus.PASSED,
            report_privacy=task0_capability.CheckStatus.PASSED,
            rtc=task0_capability.CapabilityStatus.UNAVAILABLE,
            logical_cpu_count=4,
            memory_bytes=2_147_483_648,
            temperature_millicelsius=45_000,
        ),
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
    )


def _trusted_task0_privacy_builder() -> task0_capability.PrivacyEvidenceBuilder:
    evidence_class = task0_capability.PrivacyEvidenceClass
    source = task0_capability.PrivacyAcquisitionSource
    empty = task0_capability.PrivacyCollectionStatus.COMPLETE_EMPTY
    coverage_type = task0_capability.PrivacyEvidenceCoverage
    return task0_capability.PrivacyEvidenceBuilder(
        task0_capability.PrivacyScanEvidence(
            provenance="delivered_reachy_probe_v1",
            coverage=(
                coverage_type(
                    evidence_class=evidence_class.HOSTNAME,
                    acquisition_source=source.SOCKET_IDENTITY,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.FQDN,
                    acquisition_source=source.SOCKET_IDENTITY,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.IP_ADDRESS,
                    acquisition_source=source.NETWORK_INTERFACES,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.MAC_ADDRESS,
                    acquisition_source=source.NETWORK_INTERFACES,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.PRINCIPAL,
                    acquisition_source=source.LOGIN_ACCOUNT,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.HOME_PATH,
                    acquisition_source=source.LOGIN_ACCOUNT,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.SERIAL,
                    acquisition_source=source.DEVICE_METADATA,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.SSID,
                    acquisition_source=source.NETWORK_CONFIGURATION,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.KEY_MATERIAL,
                    acquisition_source=source.COMMISSIONING_CREDENTIALS,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.FINGERPRINT,
                    acquisition_source=source.COMMISSIONING_CREDENTIALS,
                    status=empty,
                ),
                coverage_type(
                    evidence_class=evidence_class.CONTENT_BUFFER,
                    acquisition_source=source.BOUNDED_PROBE_BUFFERS,
                    status=empty,
                ),
            ),
            hostnames=(),
            fqdns=(),
            ip_addresses=(),
            mac_addresses=(),
            principals=(),
            home_paths=(),
            serials=(),
            ssids=(),
            key_material=(),
            fingerprints=(),
            content_buffers=(),
        ),
        constructor=task0_capability._COMPOSITION_ROOT_CONSTRUCTOR,
    )


def _install_trusted_task0_builders(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_runtime_observation",
        _trusted_task0_runtime_builder,
        raising=False,
    )
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_media_observation",
        _trusted_task0_media_builder,
        raising=False,
    )
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_safety_observation",
        _trusted_task0_safety_builder,
        raising=False,
    )
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_host_observation",
        _trusted_task0_host_builder,
        raising=False,
    )
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_privacy_evidence",
        _trusted_task0_privacy_builder,
        raising=False,
    )
    monkeypatch.setattr(
        probe_module,
        "_task0_observed_at",
        lambda: datetime(2026, 9, 9, 8, 0, tzinfo=UTC),
        raising=False,
    )


class _FakeDistributionPackagePath:
    def __init__(self, rendered: str, located: Path) -> None:
        self._rendered = rendered
        self._located = located

    def __str__(self) -> str:
        return self._rendered

    def locate(self) -> Path:
        return self._located


class _FakeDistribution:
    def __init__(self, root: Path, files: tuple[_FakeDistributionPackagePath, ...]) -> None:
        self._root = root
        self.files = files

    def locate_file(self, path: object) -> Path:
        rendered = str(path)
        if rendered in {"", "."}:
            return self._root
        return self._root / rendered


def _recorded_sensitive_file_accesses(
    monkeypatch: pytest.MonkeyPatch,
    *sensitive_paths: Path,
) -> list[Path]:
    accessed: list[Path] = []
    sensitive = {(path.stat().st_dev, path.stat().st_ino): path for path in sensitive_paths}
    real_open = builtins.open
    real_os_read = cast(Callable[[int, int], bytes], probe_module.os.read)

    def record_if_sensitive_path(path: Path) -> None:
        try:
            status = path.stat()
        except OSError:
            return
        sensitive_path = sensitive.get((status.st_dev, status.st_ino))
        if sensitive_path is not None:
            accessed.append(sensitive_path)

    def record_if_sensitive_fd(file_descriptor: int) -> None:
        try:
            status = probe_module.os.fstat(file_descriptor)
        except OSError:
            return
        sensitive_path = sensitive.get((status.st_dev, status.st_ino))
        if sensitive_path is not None:
            accessed.append(sensitive_path)

    def recording_open(file: _FileArgument, *args: Any, **kwargs: Any) -> Any:
        if isinstance(file, int):
            record_if_sensitive_fd(file)
            return real_open(file, *args, **kwargs)
        rendered = os.fsdecode(os.fspath(file))
        opened_path = Path(rendered)
        record_if_sensitive_path(opened_path)
        return real_open(file, *args, **kwargs)

    def recording_read(file_descriptor: int, length: int, /) -> bytes:
        record_if_sensitive_fd(file_descriptor)
        return real_os_read(file_descriptor, length)

    monkeypatch.setattr(builtins, "open", recording_open)
    monkeypatch.setattr(probe_module.os, "read", recording_read)
    return accessed


def test_distribution_metadata_accepts_installed_websockets_console_script() -> None:
    distribution = probe_module.importlib.metadata.distribution("websockets")
    files = tuple(str(path) for path in distribution.files or ())
    assert "../../../bin/websockets" in files

    artifact = probe_module._distribution_metadata_artifact("websockets")

    assert b"../../../bin/websockets" in artifact


def test_distribution_metadata_accepts_declared_console_script_inside_environment_prefix(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    environment_root = tmp_path / "venv"
    distribution_root = environment_root / "lib" / "python3.12" / "site-packages"
    scripts_dir = environment_root / "bin"
    distribution_root.mkdir(parents=True)
    scripts_dir.mkdir()
    console_script = scripts_dir / "websockets"
    console_script.write_text("#!/usr/bin/env python\n", encoding="utf-8")
    fake_distribution = _FakeDistribution(
        distribution_root,
        (_FakeDistributionPackagePath("../../../bin/websockets", console_script),),
    )
    monkeypatch.setattr(probe_module.sys, "prefix", str(environment_root))
    monkeypatch.setattr(
        probe_module.importlib.metadata,
        "distribution",
        lambda distribution_name: fake_distribution,
    )

    artifact = probe_module._distribution_metadata_artifact("websockets")

    assert b"../../../bin/websockets" in artifact


def test_distribution_metadata_rejects_parent_traversal_outside_environment_prefix(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    environment_root = tmp_path / "venv"
    distribution_root = environment_root / "lib" / "python3.12" / "site-packages"
    distribution_root.mkdir(parents=True)
    private_file = tmp_path / "private-outside-prefix.txt"
    private_file.write_text("private hostname\n", encoding="utf-8")
    fake_distribution = _FakeDistribution(
        distribution_root,
        (_FakeDistributionPackagePath("../../../../private-outside-prefix.txt", private_file),),
    )
    monkeypatch.setattr(probe_module.sys, "prefix", str(environment_root))
    monkeypatch.setattr(
        probe_module.importlib.metadata,
        "distribution",
        lambda distribution_name: fake_distribution,
    )
    private_accesses = _recorded_sensitive_file_accesses(monkeypatch, private_file)

    with pytest.raises(
        probe_module.ReachyRuntimeCompatibilityError,
        match="unsafe Reachy runtime compatibility",
    ):
        probe_module._distribution_metadata_artifact("websockets")

    assert private_accesses == []


def test_hash_distribution_file_rejects_noncanonical_parent_components(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = tmp_path / "venv"
    package_dir = root / "pkg"
    package_dir.mkdir(parents=True)
    private_file = root / "secret"
    private_file.write_text("private token\n", encoding="utf-8")
    private_accesses = _recorded_sensitive_file_accesses(monkeypatch, private_file)

    with pytest.raises(
        probe_module.ReachyRuntimeCompatibilityError,
        match="unsafe Reachy runtime compatibility",
    ):
        probe_module._hash_distribution_file(root, "pkg/../secret")

    assert private_accesses == []


def test_distribution_metadata_rejects_parent_traversal_before_private_file_open(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = tmp_path / "approved-distribution"
    root.mkdir()
    private_file = tmp_path / "private-hostname.txt"
    private_file.write_text("kitchen-reachy.local\n", encoding="utf-8")
    fake_distribution = _FakeDistribution(
        root,
        (_FakeDistributionPackagePath("../private-hostname.txt", private_file),),
    )
    monkeypatch.setattr(
        probe_module.importlib.metadata,
        "distribution",
        lambda distribution_name: fake_distribution,
    )
    private_accesses = _recorded_sensitive_file_accesses(monkeypatch, private_file)

    with pytest.raises(
        probe_module.ReachyRuntimeCompatibilityError,
        match="unsafe Reachy runtime compatibility",
    ):
        probe_module._distribution_metadata_artifact("reachy-mini")

    assert private_accesses == []


def test_distribution_metadata_rejects_symlinked_package_file_before_private_file_open(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = tmp_path / "approved-distribution"
    root.mkdir()
    private_file = tmp_path / "private-principal.txt"
    private_file.write_text("private-principal\n", encoding="utf-8")
    package_file = root / "reachy_mini.py"
    package_file.symlink_to(private_file)
    fake_distribution = _FakeDistribution(
        root,
        (_FakeDistributionPackagePath("reachy_mini.py", package_file),),
    )
    monkeypatch.setattr(
        probe_module.importlib.metadata,
        "distribution",
        lambda distribution_name: fake_distribution,
    )
    private_accesses = _recorded_sensitive_file_accesses(monkeypatch, private_file)

    with pytest.raises(
        probe_module.ReachyRuntimeCompatibilityError,
        match="unsafe Reachy runtime compatibility",
    ):
        probe_module._distribution_metadata_artifact("reachy-mini")

    assert private_accesses == []


def test_legacy_v1_capability_report_is_explicitly_not_the_current_schema() -> None:
    legacy = ReachyCapabilityEvidenceV1.model_validate(_legacy_v1_report_dict())

    assert legacy.schema_version == "tuntun.reachy-capability-report.v1"
    assert ReachyCapabilityEvidenceV1 is ReachyCapabilityReportV1
    assert ReachyCapabilityEvidenceV2 is CapabilityReport
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(_legacy_v1_report_dict())


def test_reachy_package_exports_no_caller_authored_hardware_probe_path() -> None:
    reachy_package = importlib.import_module("tuntun_edge.reachy")

    assert "probe" not in reachy_package.__all__
    assert "ProbeSource" not in reachy_package.__all__
    assert not callable(getattr(reachy_package, "probe", None))
    assert not hasattr(reachy_package, "ProbeSource")


def test_reachy_probe_module_exposes_no_caller_authored_hardware_probe_path() -> None:
    assert "probe" not in vars(probe_module)
    assert "ProbeSource" not in vars(probe_module)


def test_synthetic_capability_report_is_strict_contract_and_sanitized() -> None:
    report = probe_reachy_capabilities(mode="synthetic")

    assert isinstance(report, ContractModel)
    assert isinstance(report, CapabilityReport)
    assert ReachyCapabilityEvidenceV2 is CapabilityReport
    assert report.schema_version == "tuntun.reachy-capability-report.v2"
    assert report.source == "synthetic"
    assert report.probe_version == "0.1.0"
    assert report.sdk_version == "0.0.0"
    assert report.daemon_version == "0.0.0"
    assert report.native_capture_media == ReachyMediaFacts(
        sample_format="float32_le",
        sample_rate_hz=16000,
        channels=2,
        interleaved=True,
        channel_layout="stereo",
        evidence_basis="sdk_declared",
    )
    assert report.native_playback_media == ReachyMediaFacts(
        sample_format="float32_le",
        sample_rate_hz=16000,
        channels=2,
        interleaved=True,
        channel_layout="stereo",
        evidence_basis="sdk_declared",
    )
    assert report.tuntun_transport_media.model_dump() == {
        "sample_format": "s16le",
        "sample_rate_hz": 16000,
        "channels": 1,
        "interleaved": False,
        "channel_layout": "mono",
    }
    assert report.native_capture_media.model_dump(exclude={"evidence_basis"}) == (
        REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT.model_dump()
    )
    assert report.native_playback_media.model_dump(exclude={"evidence_basis"}) == (
        REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT.model_dump()
    )
    assert report.tuntun_transport_media.model_dump() == TUNTUN_TRANSPORT_AUDIO_FORMAT.model_dump()
    assert "input_rate_hz" not in report.model_dump()
    assert "input_channels" not in report.model_dump()
    assert "output_rate_hz" not in report.model_dump()
    assert "output_channels" not in report.model_dump()
    assert report.aec_available is False
    assert report.doa_available is False
    assert report.daemon_ports == (8000, 8001)
    assert 22 not in report.daemon_ports
    assert report.secure_key_storage_available is False
    assert report.managed_app_lock_available is False
    assert report.competing_controller_detectable is False
    assert report.stop_during_playback_tested is False
    assert report.rtc_available is False
    assert report.rtc_cold_boot_retains_utc is False
    assert report.rtc_max_drift_seconds_30d is None
    assert report.rtc_qualified is False

    rendered = canonical_bytes(report).decode("ascii")
    assert "physical_observed" not in rendered
    for token in PRIVATE_TOKENS:
        assert token not in rendered

    raw = report.model_dump()
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate({**raw, **_legacy_v1_report_dict()})
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate({**raw, "hostname": "kitchen-reachy"})
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate({**raw, "operator_notes": "operator note"})
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(
            {
                **raw,
                "native_capture_media": {
                    **report.native_capture_media.model_dump(),
                    "operator_notes": "operator note",
                },
            }
        )
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(
            {
                **raw,
                "native_capture_media": {
                    **report.native_capture_media.model_dump(),
                    "evidence_basis": b"sdk_declared",
                },
            }
        )
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(
            {
                **raw,
                "native_capture_media": {
                    **report.native_capture_media.model_dump(),
                    "evidence_basis": "physical_observed",
                },
            }
        )


@pytest.mark.parametrize(
    "field",
    (
        "schema_version",
        "source",
        "probe_version",
        "sdk_version",
        "daemon_version",
        "native_capture_media",
        "native_playback_media",
        "tuntun_transport_media",
        "aec_available",
        "doa_available",
        "daemon_ports",
        "secure_key_storage_available",
        "managed_app_lock_available",
        "competing_controller_detectable",
        "stop_during_playback_tested",
        "rtc_available",
        "rtc_cold_boot_retains_utc",
        "rtc_max_drift_seconds_30d",
        "rtc_qualified",
    ),
)
def test_capability_report_rejects_missing_required_fields(field: str) -> None:
    raw = _synthetic_report_dict()
    raw.pop(field)

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


@pytest.mark.parametrize(
    "version",
    ("1.2", "1.2.3.dev0", "1.2.3-alpha", "01.2.3", "latest", ""),
)
def test_capability_report_rejects_non_stable_semver(version: str) -> None:
    raw = _synthetic_report_dict()
    raw["sdk_version"] = version

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


@pytest.mark.parametrize("field", ("sdk_version", "daemon_version"))
def test_capability_report_rejects_overlong_stable_semver(field: str) -> None:
    raw = _synthetic_report_dict()
    raw[field] = f"1.2.{'3' * 64}"

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        (
            "native_capture_media",
            {
                **cast(
                    dict[str, object],
                    _synthetic_report_dict()["native_capture_media"],
                ),
                "channels": 1,
            },
        ),
        (
            "native_playback_media",
            {
                **cast(
                    dict[str, object],
                    _synthetic_report_dict()["native_playback_media"],
                ),
                "interleaved": False,
            },
        ),
        (
            "tuntun_transport_media",
            {
                **cast(
                    dict[str, object],
                    _synthetic_report_dict()["tuntun_transport_media"],
                ),
                "channels": 2,
            },
        ),
    ),
)
def test_capability_report_rejects_unsupported_or_non_strict_media_facts(
    field: str,
    value: object,
) -> None:
    raw = _synthetic_report_dict()
    raw[field] = value

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


def test_unknown_native_media_descriptor_carries_no_contradictory_format_claims() -> None:
    unknown = ReachyMediaFacts(evidence_basis="unknown")

    assert unknown.model_dump() == {
        "sample_format": None,
        "sample_rate_hz": None,
        "channels": None,
        "interleaved": None,
        "channel_layout": None,
        "evidence_basis": "unknown",
    }
    with pytest.raises(ValidationError):
        ReachyMediaFacts(
            sample_format="float32_le",
            sample_rate_hz=16000,
            channels=2,
            interleaved=True,
            channel_layout="stereo",
            evidence_basis="unknown",
        )


@pytest.mark.parametrize(
    "ports",
    (
        (),
        (22, 22),
        (8080, 22),
        tuple(range(1, 18)),
        (True,),
        (0,),
        (65536,),
    ),
)
def test_capability_report_rejects_empty_unsorted_duplicate_or_non_strict_ports(
    ports: tuple[object, ...],
) -> None:
    raw = _synthetic_report_dict()
    raw["daemon_ports"] = ports

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


@pytest.mark.parametrize(
    "updates",
    (
        {"rtc_available": False, "rtc_qualified": True},
        {"rtc_cold_boot_retains_utc": False, "rtc_qualified": True},
        {"rtc_max_drift_seconds_30d": None, "rtc_qualified": True},
        {"rtc_max_drift_seconds_30d": 5.1, "rtc_qualified": True},
        {"rtc_qualified": False},
    ),
)
def test_capability_report_requires_rtc_qualification_to_match_facts(
    updates: dict[str, object],
) -> None:
    raw = _valid_hardware_report_dict()
    raw.update(updates)

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


@pytest.mark.parametrize(
    "updates",
    (
        {
            "rtc_available": False,
            "rtc_cold_boot_retains_utc": True,
            "rtc_max_drift_seconds_30d": None,
            "rtc_qualified": False,
        },
        {
            "rtc_available": False,
            "rtc_cold_boot_retains_utc": False,
            "rtc_max_drift_seconds_30d": 5.0,
            "rtc_qualified": False,
        },
        {
            "rtc_available": True,
            "rtc_cold_boot_retains_utc": False,
            "rtc_max_drift_seconds_30d": 5.0,
            "rtc_qualified": False,
        },
    ),
)
def test_capability_report_rejects_impossible_rtc_fact_combinations(
    updates: dict[str, object],
) -> None:
    raw = _synthetic_report_dict()
    raw.update(updates)

    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(raw)


def test_capability_report_accepts_exact_safe_rtc_qualification() -> None:
    report = CapabilityReport.model_validate(_valid_hardware_report_dict())

    assert report.rtc_available is True
    assert report.rtc_cold_boot_retains_utc is True
    assert report.rtc_max_drift_seconds_30d == 5.0
    assert report.rtc_qualified is True


@pytest.mark.parametrize(
    "updates",
    (
        {
            "rtc_available": False,
            "unplugged_cold_boot_retained": True,
            "real_drift_measurement_days": 0,
            "max_observed_drift_seconds": None,
            "rtc_qualified": False,
        },
        {
            "rtc_available": False,
            "unplugged_cold_boot_retained": False,
            "real_drift_measurement_days": 30,
            "max_observed_drift_seconds": 5.0,
            "rtc_qualified": False,
        },
        {
            "rtc_available": True,
            "unplugged_cold_boot_retained": False,
            "real_drift_measurement_days": 30,
            "max_observed_drift_seconds": 5.0,
            "rtc_qualified": False,
        },
    ),
)
def test_reachy_rtc_facts_reject_impossible_fact_combinations(
    updates: dict[str, object],
) -> None:
    raw = _rtc_fact_dict()
    raw.update(updates)

    with pytest.raises(ValidationError):
        ReachyRtcFacts.model_validate(raw)


def test_reachy_rtc_facts_requires_qualification_to_match_strict_facts() -> None:
    raw = _rtc_fact_dict()
    raw["rtc_qualified"] = False

    with pytest.raises(ValidationError):
        ReachyRtcFacts.model_validate(raw)


def test_hardware_probe_requires_explicit_opt_in_before_sdk_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ImportBlocker:
        def find_spec(self, fullname: str, path: object, target: object | None = None) -> object:
            if fullname.startswith("reachy"):
                raise AssertionError("Reachy SDK import was attempted before hardware opt-in")
            return None

    monkeypatch.setattr(sys, "meta_path", [ImportBlocker(), *sys.meta_path])

    with pytest.raises(ReachyHardwareNotAllowedError, match="TUNTUN_ALLOW_REACHY_HARDWARE"):
        probe_reachy_hardware_capabilities(environ={})


def test_hardware_probe_rejects_legacy_report_until_canonical_probed_capability_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        probe_module,
        "_collect_production_reachy_hardware_capabilities",
        synthetic_reachy_capabilities,
    )

    with pytest.raises(
        ReachyHardwareProbeUnavailableError,
        match="canonical_task0_evidence_unavailable",
    ):
        probe_reachy_hardware_capabilities(environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"})


def test_hardware_probe_mints_canonical_task0_capability_from_trusted_builders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_trusted_task0_builders(monkeypatch)

    capability = probe_reachy_hardware_capabilities(environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"})

    assert type(capability) is task0_capability.ProbedCapability
    report = capability.report
    decision = task0_capability.decide_capability(capability)
    assert report.schema_version == "tuntun.reachy-a05-capability.v1"
    assert report.observed_at == datetime(2026, 9, 9, 8, 0, tzinfo=UTC)
    assert report.runtime.sdk_version == "1.2.3"
    assert report.runtime.daemon_version == "4.5.6"
    assert report.runtime.python_version == "3.12.14"
    assert report.media.native_input_format == REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT
    assert report.media.native_output_format == REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT
    assert report.host.report_privacy is task0_capability.CheckStatus.PASSED
    assert decision.outcome is task0_capability.CapabilityOutcome.ACCEPTED
    assert decision.input_mode is PttInputMode.REACHY_LOCAL


def test_hardware_probe_sanitizes_task0_collector_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_with_private_detail() -> task0_capability.RuntimeObservationBuilder:
        raise RuntimeError("private host 192.168.1.42 leaked by dependency")

    _install_trusted_task0_builders(monkeypatch)
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_runtime_observation",
        fail_with_private_detail,
        raising=False,
    )

    with pytest.raises(ReachyHardwareProbeUnavailableError) as raised:
        probe_reachy_hardware_capabilities(environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"})

    assert str(raised.value) == (
        "Reachy hardware capability probing failed closed: task0_observation_unavailable"
    )
    assert "192.168.1.42" not in str(raised.value)
    assert "dependency" not in str(raised.value)


def test_hardware_probe_fails_closed_until_complete_privacy_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    default_host_collector = probe_module._collect_task0_host_observation
    default_privacy_collector = probe_module._collect_task0_privacy_evidence
    _install_trusted_task0_builders(monkeypatch)
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_host_observation",
        default_host_collector,
        raising=False,
    )
    monkeypatch.setattr(
        probe_module,
        "_collect_task0_privacy_evidence",
        default_privacy_collector,
        raising=False,
    )

    with pytest.raises(ReachyHardwareProbeUnavailableError) as raised:
        probe_reachy_hardware_capabilities(environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"})

    assert str(raised.value) == (
        "Reachy hardware capability probing failed closed: task0_observation_unavailable"
    )


def test_hardware_probe_with_opt_in_sanitizes_sdk_import_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ImportBlocker:
        def find_spec(self, fullname: str, path: object, target: object | None = None) -> object:
            if fullname.startswith("reachy"):
                raise AssertionError("private Reachy import failure detail")
            return None

    monkeypatch.setattr(sys, "meta_path", [ImportBlocker(), *sys.meta_path])

    with pytest.raises(ReachyHardwareProbeUnavailableError) as raised:
        probe_reachy_hardware_capabilities(environ={"TUNTUN_ALLOW_REACHY_HARDWARE": "1"})

    assert str(raised.value) == (
        "Reachy hardware capability probing failed closed: task0_observation_unavailable"
    )
    assert "private" not in str(raised.value)


def test_edge_config_parses_hardware_gate_without_importing_reachy_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ImportBlocker:
        def find_spec(self, fullname: str, path: object, target: object | None = None) -> object:
            if fullname.startswith("reachy"):
                raise AssertionError("Reachy SDK import should be lazy")
            return None

    monkeypatch.setattr(sys, "meta_path", [ImportBlocker(), *sys.meta_path])

    defaults = load_edge_config({})
    assert defaults == EdgeConfig(
        media_backend="local",
        gateway_port=7443,
        telemetry_enabled=False,
        controller_violation_fails_safe=True,
        reachy=ReachyHardwareConfig(allow_hardware=False),
    )
    assert load_edge_config({"TUNTUN_ALLOW_REACHY_HARDWARE": "1"}).reachy == (
        ReachyHardwareConfig(allow_hardware=True)
    )

    settings = load_edge_config({"TUNTUN_ALLOW_REACHY_HARDWARE": "0"})
    assert isinstance(settings, EdgeConfig)
    assert settings.reachy.allow_hardware is False


@pytest.mark.parametrize(
    "environ",
    (
        {"TUNTUN_ALLOW_REACHY_HARDWARE": "true"},
        {"TUNTUN_ALLOW_REACHY_HARDWARE": "1\nTUNTUN_ALLOW_LIVE_CLOUD=1"},
        {"TUNTUN_ALLOW_REACHY_HARDWARE": " 1"},
    ),
)
def test_edge_config_rejects_injected_hardware_gate_strings(environ: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="TUNTUN_ALLOW_REACHY_HARDWARE"):
        load_edge_config(environ)


@pytest.mark.parametrize(
    "kwargs",
    (
        {"media_backend": "cloud"},
        {"gateway_port": 7444},
        {"telemetry_enabled": True},
        {"controller_violation_fails_safe": False},
    ),
)
def test_edge_config_rejects_unsafe_alternate_defaults(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        EdgeConfig.model_validate(kwargs)


def test_reachy_network_config_serializes_direct_safe_interface_key() -> None:
    config = ReachyNetworkConfigV1(
        schema_version="tuntun.reachy-network-config.v1",
        generation=1,
        reachy_ingress_interface="en0",
    )

    assert isinstance(config, ContractModel)
    assert config.reachy_ingress_interface == "en0"
    assert config.model_dump() == {
        "schema_version": "tuntun.reachy-network-config.v1",
        "generation": 1,
        "reachy_ingress_interface": "en0",
    }

    with pytest.raises(ValidationError):
        ReachyNetworkConfigV1.model_validate({**config.model_dump(), "peer_ip": "192.168.1.42"})
    with pytest.raises(ValidationError):
        ReachyNetworkConfigV1.model_validate({**config.model_dump(), "hostname": "kitchen-reachy"})


@pytest.mark.parametrize(
    "name",
    ("", "en 0", "en0;rm", "../../en0", "a" * 16, "$en0", "en0:1"),
)
def test_reachy_ingress_interface_rejects_injection_strings(name: str) -> None:
    raw = {
        "schema_version": "tuntun.reachy-network-config.v1",
        "generation": 1,
        "reachy_ingress_interface": name,
    }

    with pytest.raises(ValidationError):
        ReachyNetworkConfigV1.model_validate(raw)
