from __future__ import annotations

import asyncio
import importlib
import inspect
import sys
from types import SimpleNamespace
from typing import cast

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import ContractModel, canonical_bytes
from tuntun_edge.config import (
    EdgeConfig,
    ReachyHardwareConfig,
    ReachyNetworkConfigV1,
    load_edge_config,
)
from tuntun_edge.reachy import probe as exported_probe
from tuntun_edge.reachy.probe import (
    REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT,
    TUNTUN_TRANSPORT_AUDIO_FORMAT,
    CapabilityReport,
    LocalRuntimeCompatibility,
    ProbeSource,
    ReachyCapabilityEvidenceV1,
    ReachyCapabilityEvidenceV2,
    ReachyCapabilityReportV1,
    ReachyHardwareNotAllowedError,
    ReachyHardwareProbeUnavailableError,
    ReachyMediaFacts,
    ReachyRtcFacts,
    probe,
    probe_reachy_capabilities,
    probe_reachy_hardware_capabilities,
)

probe_module = importlib.import_module("tuntun_edge.reachy.probe")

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


class _ProbeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _HardwareArray:
    def __init__(
        self,
        *,
        nbytes: int,
        ndim: int = 2,
        shape: tuple[int, ...] = (1, 2),
        dtype_name: str = "float32",
    ) -> None:
        self.nbytes = nbytes
        self.ndim = ndim
        self.shape = shape
        self.dtype = SimpleNamespace(name=dtype_name, byteorder="<", itemsize=4)

    def tolist(self) -> list[list[float]]:
        return [[0.0, 0.0]]

    def __repr__(self) -> str:
        return "private audio transcript 192.168.50.22"


class _HardwareFrame:
    def __init__(self, *, nbytes: int) -> None:
        self.nbytes = nbytes

    def __repr__(self) -> str:
        return "private camera frame kitchen-reachy"


_DEFAULT_HARDWARE_SAMPLE = object()


class _HardwareMedia:
    def __init__(
        self,
        calls: list[object],
        *,
        audio_sample: object | None = _DEFAULT_HARDWARE_SAMPLE,
        camera_frame: object | None = _DEFAULT_HARDWARE_SAMPLE,
        fail_on: set[str] | None = None,
        advance_on: dict[str, float] | None = None,
        clock: _ProbeClock | None = None,
        input_rate_hz: int = 16_000,
        input_channels: int = 2,
        output_rate_hz: int = 16_000,
        output_channels: int = 2,
    ) -> None:
        self._calls = calls
        self._audio_sample = (
            _HardwareArray(nbytes=8)
            if audio_sample is _DEFAULT_HARDWARE_SAMPLE
            else audio_sample
        )
        self._camera_frame = (
            _HardwareFrame(nbytes=1024)
            if camera_frame is _DEFAULT_HARDWARE_SAMPLE
            else camera_frame
        )
        self._fail_on = set() if fail_on is None else set(fail_on)
        self._advance_on = {} if advance_on is None else dict(advance_on)
        self._clock = clock
        self._input_rate_hz = input_rate_hz
        self._input_channels = input_channels
        self._output_rate_hz = output_rate_hz
        self._output_channels = output_channels

    def _record(self, name: str) -> None:
        self._calls.append(name)
        if self._clock is not None:
            self._clock.advance(self._advance_on.get(name, 0.0))
        if name in self._fail_on:
            raise RuntimeError("private media failure at 192.168.50.22 with transcript")

    def start_recording(self) -> None:
        self._record("media.start_recording")

    def get_audio_sample(self) -> object | None:
        self._record("media.get_audio_sample")
        return self._audio_sample

    def stop_recording(self) -> None:
        self._record("media.stop_recording")

    def get_frame(self) -> object | None:
        self._record("media.get_frame")
        return self._camera_frame

    def start_playing(self) -> None:
        self._record("media.start_playing")

    def stop_playing(self) -> None:
        self._record("media.stop_playing")

    def get_input_audio_samplerate(self) -> int:
        self._record("media.get_input_audio_samplerate")
        return self._input_rate_hz

    def get_input_channels(self) -> int:
        self._record("media.get_input_channels")
        return self._input_channels

    def get_output_audio_samplerate(self) -> int:
        self._record("media.get_output_audio_samplerate")
        return self._output_rate_hz

    def get_output_channels(self) -> int:
        self._record("media.get_output_channels")
        return self._output_channels

    def get_DoA(self) -> tuple[float, bool]:
        self._record("media.get_DoA")
        return (0.0, False)


class _CancellingHardwareMedia(_HardwareMedia):
    def get_audio_sample(self) -> object | None:
        self._calls.append("media.get_audio_sample")
        raise asyncio.CancelledError


class _HardwareMini:
    def __init__(
        self,
        calls: list[object],
        *,
        connection_mode: str = "localhost_only",
        media: object | None = None,
        daemon_version: str = "1.2.3",
    ) -> None:
        self._calls = calls
        self.connection_mode = connection_mode
        self.port = 8000
        self.media = _HardwareMedia(calls) if media is None else media
        self.client = SimpleNamespace(
            get_status=lambda: SimpleNamespace(version=daemon_version, robot_name="kitchen-reachy")
        )

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        del exc_type, exc_value, traceback
        self._calls.append("mini.__exit__")

    def cancel_move(self) -> None:
        raise AssertionError("hardware probe must not cancel movement")

    def disable_motors(self) -> None:
        raise AssertionError("hardware probe must not disable motors")

    def enable_motors(self) -> None:
        raise AssertionError("hardware probe must not enable motors")

    def set_target(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("hardware probe must not set movement targets")

    def goto_target(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("hardware probe must not start movement")


class _HardwareMotion:
    def __init__(
        self,
        calls: list[object],
        *,
        running_ids: tuple[str, ...] = (),
        fail_preflight: bool = False,
        fail_stop_playback: bool = False,
    ) -> None:
        self._calls = calls
        self._running_ids = running_ids
        self._fail_preflight = fail_preflight
        self._fail_stop_playback = fail_stop_playback

    async def preflight(self) -> None:
        self._calls.append("motion.preflight")
        if self._fail_preflight:
            raise RuntimeError("private controller holder bedroom-app")

    async def running_ids(self) -> tuple[str, ...]:
        self._calls.append("motion.running_ids")
        return self._running_ids

    async def stop_playback(self) -> None:
        self._calls.append("motion.stop_playback")
        if self._fail_stop_playback:
            raise RuntimeError("private stop playback trace")

    async def stop(self, movement_id: str) -> None:
        self._calls.append(("motion.stop", movement_id))
        raise AssertionError("hardware probe must not issue motion stop")


def _runtime(
    *,
    sdk: str = "1.2.3",
    daemon: str = "1.2.3",
    python_version: str = "3.12.8",
    python_abi: str = "cp312",
) -> LocalRuntimeCompatibility:
    return LocalRuntimeCompatibility(
        sdk=sdk,
        daemon=daemon,
        python_executable="/venvs/apps_venv/bin/python3",
        python_version=python_version,
        python_abi=python_abi,
        selected_wheel_tag="py3-none-any",
        target_tag_set_sha256="1" * 64,
        runtime_inventory_sha256="2" * 64,
    )


def _hardware_probe_seams(
    *,
    mini: _HardwareMini | None = None,
    media: object | None = None,
    motion: _HardwareMotion | None = None,
    runtime: LocalRuntimeCompatibility | None = None,
    clock: _ProbeClock | None = None,
) -> tuple[list[object], object]:
    calls: list[object] = []
    active_motion = _HardwareMotion(calls) if motion is None else motion
    if isinstance(media, _HardwareMedia):
        media._calls = calls
    if isinstance(active_motion, _HardwareMotion):
        active_motion._calls = calls

    def mini_class(**kwargs: object) -> _HardwareMini:
        calls.append(("ReachyMini", dict(kwargs)))
        if mini is not None:
            return mini
        return _HardwareMini(
            calls,
            connection_mode=str(kwargs.get("connection_mode", "")),
            media=media,
        )

    seams = probe_module._ReachyHardwareProbeSeams(
        reachy_mini_class=mini_class,
        runtime_probe=lambda: _runtime() if runtime is None else runtime,
        motion_factory=lambda: active_motion,
        monotonic=(_ProbeClock().monotonic if clock is None else clock.monotonic),
    )
    return calls, seams


def _synthetic_report_dict() -> dict[str, object]:
    return probe_reachy_capabilities(mode="synthetic").model_dump()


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


def _rtc_fact_dict() -> dict[str, object]:
    return {
        "rtc_available": True,
        "unplugged_cold_boot_retained": True,
        "real_drift_measurement_days": 30,
        "max_observed_drift_seconds": 5.0,
        "rtc_qualified": True,
    }


def test_legacy_v1_capability_report_is_explicitly_not_the_current_schema() -> None:
    legacy = ReachyCapabilityEvidenceV1.model_validate(_legacy_v1_report_dict())

    assert legacy.schema_version == "tuntun.reachy-capability-report.v1"
    assert ReachyCapabilityEvidenceV1 is ReachyCapabilityReportV1
    assert ReachyCapabilityEvidenceV2 is CapabilityReport
    with pytest.raises(ValidationError):
        CapabilityReport.model_validate(_legacy_v1_report_dict())


def test_probe_owns_hardware_provenance_and_reads_exact_raw_fact_names() -> None:
    source: ProbeSource = RawFakeSource()
    report = probe(source)

    assert exported_probe is probe
    assert isinstance(report, ContractModel)
    assert type(report) is CapabilityReport
    assert ReachyCapabilityEvidenceV2 is CapabilityReport
    assert report.model_dump() == {
        "schema_version": "tuntun.reachy-capability-report.v2",
        "source": "hardware",
        "probe_version": "0.1.0",
        "sdk_version": "1.2.3",
        "daemon_version": "4.5.6",
        "native_capture_media": {
            "sample_format": "float32_le",
            "sample_rate_hz": 16000,
            "channels": 2,
            "interleaved": True,
            "channel_layout": "stereo",
            "evidence_basis": "physical_observed",
        },
        "native_playback_media": {
            "sample_format": "float32_le",
            "sample_rate_hz": 16000,
            "channels": 2,
            "interleaved": True,
            "channel_layout": "stereo",
            "evidence_basis": "physical_observed",
        },
        "tuntun_transport_media": {
            "sample_format": "s16le",
            "sample_rate_hz": 16000,
            "channels": 1,
            "interleaved": False,
            "channel_layout": "mono",
        },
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


def test_probe_ignores_bogus_raw_source_provenance() -> None:
    report = probe(HostileProvenanceSource())

    assert report.source == "hardware"
    assert report.probe_version == "0.1.0"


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
    raw = probe(RawFakeSource()).model_dump()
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
    report = CapabilityReport.model_validate(probe(RawFakeSource()).model_dump())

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


def test_hardware_collector_uses_local_reachy_and_outputs_only_sanitized_evidence() -> None:
    calls, seams = _hardware_probe_seams()

    report = probe_module._probe_reachy_hardware_capabilities(seams)

    assert type(report) is CapabilityReport
    assert report.source == "hardware"
    assert report.sdk_version == "1.2.3"
    assert report.daemon_version == "1.2.3"
    assert report.native_capture_media.evidence_basis == "physical_observed"
    assert report.native_playback_media.evidence_basis == "physical_observed"
    assert report.aec_available is False
    assert report.doa_available is True
    assert report.daemon_ports == (8000,)
    assert report.managed_app_lock_available is True
    assert report.competing_controller_detectable is True
    assert report.stop_during_playback_tested is True
    assert ("ReachyMini", {"connection_mode": "localhost_only", "media_backend": "local"}) in calls
    assert calls[:2] == ["motion.preflight", "motion.running_ids"]
    assert "motion.stop_playback" in calls
    assert all(not (isinstance(call, tuple) and call[0] == "motion.stop") for call in calls)

    rendered = canonical_bytes(report).decode("ascii")
    for token in (*PRIVATE_TOKENS, "private", "kitchen-reachy", "192.168.50.22", "transcript"):
        assert token not in rendered


def test_production_hardware_collector_accepts_no_caller_authored_facts() -> None:
    signature = inspect.signature(probe_module._collect_production_reachy_hardware_capabilities)

    assert tuple(signature.parameters) == ()


def test_hardware_collector_fails_closed_on_oversized_audio_sample() -> None:
    calls, seams = _hardware_probe_seams(
        media=_HardwareMedia([], audio_sample=_HardwareArray(nbytes=65_537))
    )

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert "mini.__exit__" in calls


def test_hardware_collector_fails_closed_on_oversized_camera_frame() -> None:
    calls, seams = _hardware_probe_seams(
        media=_HardwareMedia([], camera_frame=_HardwareFrame(nbytes=8_388_609))
    )

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert "mini.__exit__" in calls


def test_hardware_collector_fails_closed_on_expired_probe_budget() -> None:
    clock = _ProbeClock()
    media = _HardwareMedia(
        [],
        advance_on={"media.get_audio_sample": 6.0},
        clock=clock,
    )
    calls, seams = _hardware_probe_seams(media=media, clock=clock)

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert "mini.__exit__" in calls


@pytest.mark.parametrize(
    "runtime",
    (
        _runtime(sdk="1.2.3", daemon="1.2.4"),
        _runtime(python_version="3.10.13", python_abi="cp310"),
    ),
)
def test_hardware_collector_rejects_unsupported_runtime_or_daemon_drift(
    runtime: LocalRuntimeCompatibility,
) -> None:
    calls, seams = _hardware_probe_seams(runtime=runtime)

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert not any(call == "media.start_recording" for call in calls)


def test_hardware_collector_rejects_sdk_api_drift_without_private_error_output() -> None:
    calls, seams = _hardware_probe_seams(media=SimpleNamespace())

    with pytest.raises(ReachyHardwareProbeUnavailableError) as captured:
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert str(captured.value) == "Reachy hardware capability probing failed closed"
    assert "private" not in repr(captured.value)
    assert "mini.__exit__" in calls


def test_hardware_collector_rejects_app_lock_collision_before_media() -> None:
    calls, seams = _hardware_probe_seams(motion=_HardwareMotion([], fail_preflight=True))

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert not any(isinstance(call, tuple) and call[0] == "ReachyMini" for call in calls)
    assert "media.start_recording" not in calls


def test_hardware_collector_rejects_running_movements_without_issuing_motion_stop() -> None:
    calls, seams = _hardware_probe_seams(
        motion=_HardwareMotion([], running_ids=("11111111-1111-4111-8111-111111111111",))
    )

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert not any(isinstance(call, tuple) and call[0] == "ReachyMini" for call in calls)
    assert all(not (isinstance(call, tuple) and call[0] == "motion.stop") for call in calls)


@pytest.mark.parametrize(
    "media",
    (
        _HardwareMedia([], fail_on={"media.get_frame"}),
        _HardwareMedia([], fail_on={"media.stop_playing"}),
    ),
)
def test_hardware_collector_cleans_up_after_media_failures(media: _HardwareMedia) -> None:
    calls, seams = _hardware_probe_seams(media=media)

    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert "media.stop_recording" in calls
    assert "media.stop_playing" in calls
    assert "mini.__exit__" in calls


def test_hardware_collector_cleans_up_and_preserves_cancellation() -> None:
    calls, seams = _hardware_probe_seams(media=_CancellingHardwareMedia([]))

    with pytest.raises(asyncio.CancelledError):
        probe_module._probe_reachy_hardware_capabilities(seams)

    assert "media.stop_recording" in calls
    assert "media.stop_playing" in calls
    assert "mini.__exit__" in calls


def test_hardware_collector_requires_physical_audio_camera_and_media_stop_evidence() -> None:
    for media in (
        _HardwareMedia([], audio_sample=None),
        _HardwareMedia([], camera_frame=None),
    ):
        calls, seams = _hardware_probe_seams(media=media)

        with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
            probe_module._probe_reachy_hardware_capabilities(seams)

        assert "mini.__exit__" in calls

    calls, seams = _hardware_probe_seams(motion=_HardwareMotion([], fail_stop_playback=True))
    with pytest.raises(ReachyHardwareProbeUnavailableError, match="failed closed"):
        probe_module._probe_reachy_hardware_capabilities(seams)
    assert "media.stop_playing" in calls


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
