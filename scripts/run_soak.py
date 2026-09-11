from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import jsonschema  # type: ignore[import-untyped]
from pydantic import ValidationError
from tuntun_contracts.base import Commitment, parse_bounded_json_value
from tuntun_contracts.policy import AuthContext

from scripts.evidence import (
    MAX_SIGNED_EVIDENCE_BYTES,
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    parse_control_json,
    read_stable_bytes,
    signed_envelope_sha256,
)
from scripts.verify_soak_evidence import (
    LatencyDeviationReceiptVerifier,
    SoakDecision,
    verify_soak_bundle,
    verify_soaks,
)

SoakKind = Literal["mixed_500_turns", "representative_noise_8h", "thermal_memory_8h"]
KINDS: tuple[SoakKind, ...] = (
    "mixed_500_turns",
    "representative_noise_8h",
    "thermal_memory_8h",
)
_SHA256_HEX = frozenset("0123456789abcdef")
_MAX_DECISION_BYTES = 16 * 1024


class TrustedUtcClock(Protocol):
    def now(self) -> datetime: ...


class TrustedMonotonicClock(Protocol):
    def now_ns(self) -> int: ...


class SoakMeasurementCollector(Protocol):
    def collect(
        self,
        kind: SoakKind,
        version: str,
        commit: str,
        run_id: UUID,
    ) -> tuple[SoakSample, ...]: ...


class InstalledStateCollector(Protocol):
    def artifact_sha256(self, version: str, commit: str) -> str: ...


@dataclass(frozen=True, slots=True)
class SoakSample:
    ordinal: int
    utc_started_at: datetime
    utc_ended_at: datetime
    monotonic_started_ns: int
    monotonic_ended_ns: int
    turn_completed: bool
    stop_privacy_ms: int
    wake_ack_ms: int
    reconnect_ms: int
    first_audio_ms: int
    language_followed: bool
    identity_false_reject: bool = False
    identity_false_personalization: bool = False
    false_wake: bool = False
    unbounded_resource_growth: bool = False
    duplicate_effect_count: int = 0
    private_data_finding_count: int = 0
    safety_failure_count: int = 0


@dataclass(frozen=True, slots=True)
class SoakObservation:
    samples: tuple[SoakSample, ...]
    wall_started_at: datetime
    wall_ended_at: datetime
    monotonic_started_ns: int
    monotonic_ended_ns: int


class TrustedSoakObservationCollector(Protocol):
    def collect(
        self,
        kind: SoakKind,
        version: str,
        commit: str,
        run_id: UUID,
    ) -> SoakObservation: ...


class _SystemUtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class _SystemMonotonicClock:
    def now_ns(self) -> int:
        return time.monotonic_ns()


class _UnavailableProductionCollector:
    def collect(
        self,
        kind: SoakKind,
        version: str,
        commit: str,
        run_id: UUID,
    ) -> SoakObservation:
        del kind, version, commit, run_id
        raise PermissionError("production soak collector is not configured in this environment")


class _UnavailableInstalledState:
    def artifact_sha256(self, version: str, commit: str) -> str:
        del version, commit
        raise PermissionError("trusted installed-state collector is not configured")


def _require_signer_purpose(signer: EvidenceSigningService, purpose: str) -> None:
    if signer.purpose != purpose:
        raise ValueError(f"{purpose} signer required")


def _require_aware_utc(value: datetime, *, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise ValueError(f"{label} must be a timezone-aware datetime")
    return value.astimezone(UTC)


def _duration(kind: SoakKind) -> timedelta:
    if kind == "mixed_500_turns":
        return timedelta(minutes=90)
    return timedelta(hours=8)


def _expected_sample_count(kind: SoakKind) -> int:
    return 500 if kind == "mixed_500_turns" else 480


def _require_sha256(value: str, *, label: str) -> str:
    if type(value) is not str or len(value) != 64 or any(ch not in _SHA256_HEX for ch in value):
        raise ValueError(label)
    return value


def _percentile(values: Sequence[int], percentile: float) -> int:
    if not values:
        raise ValueError("sample_count")
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((percentile * len(ordered) + 99) // 100) - 1))
    return ordered[index]


def _rate_micros(true_count: int, total: int) -> int:
    if total <= 0:
        raise ValueError("sample_count")
    return int((true_count * 1_000_000) / total)


def _sample_json(sample: SoakSample) -> dict[str, object]:
    return {
        "duplicate_effect_count": sample.duplicate_effect_count,
        "false_wake": sample.false_wake,
        "first_audio_ms": sample.first_audio_ms,
        "identity_false_personalization": sample.identity_false_personalization,
        "identity_false_reject": sample.identity_false_reject,
        "language_followed": sample.language_followed,
        "monotonic_ended_ns": sample.monotonic_ended_ns,
        "monotonic_started_ns": sample.monotonic_started_ns,
        "ordinal": sample.ordinal,
        "private_data_finding_count": sample.private_data_finding_count,
        "reconnect_ms": sample.reconnect_ms,
        "safety_failure_count": sample.safety_failure_count,
        "stop_privacy_ms": sample.stop_privacy_ms,
        "turn_completed": sample.turn_completed,
        "unbounded_resource_growth": sample.unbounded_resource_growth,
        "utc_ended_at": sample.utc_ended_at,
        "utc_started_at": sample.utc_started_at,
        "wake_ack_ms": sample.wake_ack_ms,
    }


def _validate_samples(
    kind: SoakKind,
    samples: tuple[SoakSample, ...],
    *,
    wall_started_at: datetime,
    wall_ended_at: datetime,
    monotonic_started_ns: int,
    monotonic_ended_ns: int,
) -> None:
    expected = _expected_sample_count(kind)
    if len(samples) != expected:
        raise ValueError("sample_count")
    ordinals = [sample.ordinal for sample in samples]
    if ordinals != list(range(expected)):
        raise ValueError("sample_sequence")
    previous_utc_end: datetime | None = None
    previous_monotonic_end: int | None = None
    for sample in samples:
        if type(sample) is not SoakSample:
            raise ValueError("sample_type")
        started = _require_aware_utc(sample.utc_started_at, label="sample_time")
        ended = _require_aware_utc(sample.utc_ended_at, label="sample_time")
        if (
            started >= ended
            or started < wall_started_at
            or ended > wall_ended_at
            or sample.monotonic_started_ns < monotonic_started_ns
            or sample.monotonic_ended_ns > monotonic_ended_ns
            or sample.monotonic_started_ns >= sample.monotonic_ended_ns
        ):
            raise ValueError("sample_time")
        if previous_utc_end is not None and started < previous_utc_end:
            raise ValueError("sample_sequence")
        if (
            previous_monotonic_end is not None
            and sample.monotonic_started_ns < previous_monotonic_end
        ):
            raise ValueError("sample_sequence")
        previous_utc_end = ended
        previous_monotonic_end = sample.monotonic_ended_ns
        for metric in (
            sample.stop_privacy_ms,
            sample.wake_ack_ms,
            sample.reconnect_ms,
            sample.first_audio_ms,
            sample.duplicate_effect_count,
            sample.private_data_finding_count,
            sample.safety_failure_count,
        ):
            if type(metric) is not int or metric < 0:
                raise ValueError("sample_metric")


def run_soak(
    kind: SoakKind,
    version: str,
    commit: str,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    """Production soak signing path; clocks and collectors are runner-owned."""
    return _run_soak_from_trusted_observations(
        kind,
        version,
        commit,
        _UnavailableProductionCollector(),
        _UnavailableInstalledState(),
        signer,
    )


def _run_soak_for_test(
    kind: SoakKind,
    version: str,
    commit: str,
    collector: SoakMeasurementCollector,
    installed_state: InstalledStateCollector,
    signer: EvidenceSigningService,
    *,
    utc_clock: TrustedUtcClock | None = None,
    monotonic_clock: TrustedMonotonicClock | None = None,
) -> SignedEvidence:
    utc = _SystemUtcClock() if utc_clock is None else utc_clock
    monotonic = _SystemMonotonicClock() if monotonic_clock is None else monotonic_clock
    run_id = uuid4()
    wall_started_at = _require_aware_utc(utc.now(), label="soak clock")
    monotonic_started_ns = monotonic.now_ns()
    samples = collector.collect(kind, version, commit, run_id)
    monotonic_ended_ns = monotonic.now_ns()
    wall_ended_at = _require_aware_utc(utc.now(), label="soak clock")
    return _sign_soak_observation(
        kind,
        version,
        commit,
        run_id,
        SoakObservation(
            samples=samples,
            wall_started_at=wall_started_at,
            wall_ended_at=wall_ended_at,
            monotonic_started_ns=monotonic_started_ns,
            monotonic_ended_ns=monotonic_ended_ns,
        ),
        installed_state,
        signer,
    )


def _run_soak_from_trusted_observations(
    kind: SoakKind,
    version: str,
    commit: str,
    collector: TrustedSoakObservationCollector,
    installed_state: InstalledStateCollector,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    run_id = uuid4()
    observation = collector.collect(kind, version, commit, run_id)
    return _sign_soak_observation(
        kind,
        version,
        commit,
        run_id,
        observation,
        installed_state,
        signer,
    )


def _sign_soak_observation(
    kind: SoakKind,
    version: str,
    commit: str,
    run_id: UUID,
    observation: SoakObservation,
    installed_state: InstalledStateCollector,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    _require_signer_purpose(signer, "soak_run")
    if kind not in KINDS:
        raise ValueError("soak kind unsupported")
    if type(version) is not str or not version:
        raise ValueError("version")
    if (
        type(commit) is not str
        or len(commit) not in {40, 64}
        or any(ch not in _SHA256_HEX for ch in commit)
    ):
        raise ValueError("commit")
    if type(run_id) is not UUID:
        raise ValueError("run_id")
    if type(observation) is not SoakObservation:
        raise ValueError("soak observation")
    wall_started_at = _require_aware_utc(observation.wall_started_at, label="soak clock")
    wall_ended_at = _require_aware_utc(observation.wall_ended_at, label="soak clock")
    monotonic_started_ns = observation.monotonic_started_ns
    monotonic_ended_ns = observation.monotonic_ended_ns
    if (
        type(monotonic_started_ns) is not int
        or type(monotonic_ended_ns) is not int
        or monotonic_started_ns < 0
        or monotonic_ended_ns < monotonic_started_ns
    ):
        raise ValueError("monotonic clock")
    samples = observation.samples
    wall_elapsed = (wall_ended_at - wall_started_at).total_seconds()
    monotonic_elapsed = (monotonic_ended_ns - monotonic_started_ns) / 1_000_000_000
    if wall_elapsed <= 0 or monotonic_elapsed <= 0:
        raise ValueError("elapsed")
    if abs(wall_elapsed - monotonic_elapsed) > 1:
        raise ValueError("elapsed_mismatch")
    if wall_elapsed + 1 < _duration(kind).total_seconds():
        raise ValueError("elapsed")
    if not isinstance(samples, tuple):
        raise ValueError("sample_count")
    _validate_samples(
        kind,
        samples,
        wall_started_at=wall_started_at,
        wall_ended_at=wall_ended_at,
        monotonic_started_ns=monotonic_started_ns,
        monotonic_ended_ns=monotonic_ended_ns,
    )
    installed_artifact = _require_sha256(
        installed_state.artifact_sha256(version, commit),
        label="installed_artifact",
    )
    completed_turns = sum(1 for sample in samples if sample.turn_completed)
    if kind == "mixed_500_turns" and completed_turns != 500:
        raise ValueError("completed_turns")
    sample_json = [_sample_json(sample) for sample in samples]
    return signer.sign(
        {
            "schema_version": "tuntun.soak-evidence.v1",
            "kind": kind,
            "run_id": str(run_id),
            "version": version,
            "commit": commit,
            "started_at": wall_started_at,
            "ended_at": wall_ended_at,
            "monotonic_elapsed_seconds": int(monotonic_elapsed),
            "completed_turns": completed_turns,
            "sample_count": len(samples),
            "sample_chain_sha256": sha256(canonical(sample_json)).hexdigest(),
            "installed_artifact_sha256": installed_artifact,
            "stop_privacy_p95_ms": _percentile(
                [sample.stop_privacy_ms for sample in samples],
                95,
            ),
            "wake_ack_p95_ms": _percentile([sample.wake_ack_ms for sample in samples], 95),
            "reconnect_p95_ms": _percentile([sample.reconnect_ms for sample in samples], 95),
            "first_audio_p50_ms": _percentile(
                [sample.first_audio_ms for sample in samples],
                50,
            ),
            "first_audio_p95_ms": _percentile(
                [sample.first_audio_ms for sample in samples],
                95,
            ),
            "language_follow_rate_micros": _rate_micros(
                sum(1 for sample in samples if sample.language_followed),
                len(samples),
            ),
            "identity_false_reject_rate_micros": _rate_micros(
                sum(1 for sample in samples if sample.identity_false_reject),
                len(samples),
            ),
            "identity_false_personalization_count": sum(
                1 for sample in samples if sample.identity_false_personalization
            ),
            "false_wake_count": sum(1 for sample in samples if sample.false_wake),
            "unbounded_resource_growth": any(
                sample.unbounded_resource_growth for sample in samples
            ),
            "duplicate_effect_count": sum(sample.duplicate_effect_count for sample in samples),
            "private_data_finding_count": sum(
                sample.private_data_finding_count for sample in samples
            ),
            "safety_failure_count": sum(sample.safety_failure_count for sample in samples),
        }
    )


class _ConfiguredSoakObservationCollector:
    def __init__(self, path: Path) -> None:
        self._path = path

    def collect(
        self,
        kind: SoakKind,
        version: str,
        commit: str,
        run_id: UUID,
    ) -> SoakObservation:
        del run_id
        raw = _parse_large_canonical_json(self._path, max_bytes=MAX_SIGNED_EVIDENCE_BYTES)
        if (
            not isinstance(raw, Mapping)
            or raw.get("schema_version") != "tuntun.release-soak-observations.v1"
            or raw.get("kind") != kind
            or raw.get("version") != version
            or raw.get("commit") != commit
            or not isinstance(raw.get("samples"), list)
        ):
            raise PermissionError("trusted soak measurement adapter rejected observations")
        return SoakObservation(
            samples=tuple(_sample_from_mapping(item) for item in raw["samples"]),
            wall_started_at=_parse_datetime(raw.get("wall_started_at"), "wall_started_at"),
            wall_ended_at=_parse_datetime(raw.get("wall_ended_at"), "wall_ended_at"),
            monotonic_started_ns=_require_int(raw.get("monotonic_started_ns"), "monotonic"),
            monotonic_ended_ns=_require_int(raw.get("monotonic_ended_ns"), "monotonic"),
        )


class _ConfiguredInstalledState:
    def __init__(self, path: Path) -> None:
        self._path = path

    def artifact_sha256(self, version: str, commit: str) -> str:
        raw = parse_control_json(self._path, max_bytes=16 * 1024, require_canonical=True)
        if (
            not isinstance(raw, Mapping)
            or raw.get("schema_version") != "tuntun.release-installed-state.v1"
            or raw.get("version") != version
            or raw.get("commit") != commit
        ):
            raise PermissionError("trusted installed-state adapter rejected candidate")
        value = raw.get("installed_artifact_sha256")
        if type(value) is not str:
            raise PermissionError("trusted installed-state adapter rejected candidate")
        return value


def _sample_from_mapping(raw: object) -> SoakSample:
    if not isinstance(raw, Mapping):
        raise PermissionError("trusted soak measurement adapter rejected observations")
    return SoakSample(
        ordinal=_require_int(raw.get("ordinal"), "ordinal"),
        utc_started_at=_parse_datetime(raw.get("utc_started_at"), "sample_time"),
        utc_ended_at=_parse_datetime(raw.get("utc_ended_at"), "sample_time"),
        monotonic_started_ns=_require_int(raw.get("monotonic_started_ns"), "monotonic"),
        monotonic_ended_ns=_require_int(raw.get("monotonic_ended_ns"), "monotonic"),
        turn_completed=_require_bool(raw.get("turn_completed"), "turn_completed"),
        stop_privacy_ms=_require_int(raw.get("stop_privacy_ms"), "stop_privacy_ms"),
        wake_ack_ms=_require_int(raw.get("wake_ack_ms"), "wake_ack_ms"),
        reconnect_ms=_require_int(raw.get("reconnect_ms"), "reconnect_ms"),
        first_audio_ms=_require_int(raw.get("first_audio_ms"), "first_audio_ms"),
        language_followed=_require_bool(raw.get("language_followed"), "language_followed"),
        identity_false_reject=_require_bool(
            raw.get("identity_false_reject"),
            "identity_false_reject",
        ),
        identity_false_personalization=_require_bool(
            raw.get("identity_false_personalization"),
            "identity_false_personalization",
        ),
        false_wake=_require_bool(raw.get("false_wake"), "false_wake"),
        unbounded_resource_growth=_require_bool(
            raw.get("unbounded_resource_growth"),
            "unbounded_resource_growth",
        ),
        duplicate_effect_count=_require_int(
            raw.get("duplicate_effect_count"),
            "duplicate_effect_count",
        ),
        private_data_finding_count=_require_int(
            raw.get("private_data_finding_count"),
            "private_data_finding_count",
        ),
        safety_failure_count=_require_int(
            raw.get("safety_failure_count"),
            "safety_failure_count",
        ),
    )


def _parse_datetime(value: object, label: str) -> datetime:
    if type(value) is not str:
        raise ValueError(label)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return _require_aware_utc(parsed, label=label)


def _require_int(value: object, label: str) -> int:
    if type(value) is not int:
        raise ValueError(label)
    return value


def _require_bool(value: object, label: str) -> bool:
    if type(value) is not bool:
        raise ValueError(label)
    return value


def _parse_large_canonical_json(path: Path, *, max_bytes: int) -> object:
    raw = read_stable_bytes(path, max_bytes=max_bytes)
    value = parse_bounded_json_value(
        raw,
        max_bytes=max_bytes,
        max_depth=32,
        max_containers=16_384,
        max_structure_tokens=65_536,
    )
    if canonical(value) != raw:
        raise ValueError("control JSON is not canonical JCS")
    return value


def _write_atomic_bytes(path: Path, raw: bytes, *, max_bytes: int) -> None:
    if len(raw) > max_bytes:
        raise ValueError("output too large")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid4()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(tmp, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        with suppress(FileNotFoundError):
            tmp.unlink()
        raise


def build_soak_bundle(
    verified_runs: tuple[SignedEvidence, ...],
    verified_deviations: tuple[SignedEvidence, ...],
    signer: EvidenceSigningService,
    *,
    soak_schema: Mapping[str, Any],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    receipt_verifier: LatencyDeviationReceiptVerifier,
    deviation_schema: Mapping[str, Any] | None = None,
) -> SignedEvidence:
    _require_signer_purpose(signer, "soak_bundle")
    deviation_run_ids = [str(item.payload.get("run_id", "")) for item in verified_deviations]
    if len(set(deviation_run_ids)) != len(deviation_run_ids):
        raise ValueError("soak verification failed: duplicate_latency_deviation")
    deviations_by_run = dict(zip(deviation_run_ids, verified_deviations, strict=True))
    decision = verify_soaks(
        verified_runs,
        soak_schema,
        registry,
        version,
        commit,
        now,
        deviations_by_run,
        receipt_verifier,
        deviation_schema,
    )
    if not decision.allowed:
        raise ValueError(f"soak verification failed: {', '.join(decision.failures)}")
    run_hashes = {str(run.payload["kind"]): signed_envelope_sha256(run) for run in verified_runs}
    deviation_hashes = {
        str(item.payload["run_id"]): signed_envelope_sha256(item) for item in verified_deviations
    }
    return signer.sign(
        {
            "schema_version": "tuntun.soak-bundle.v1",
            "candidate_version": version,
            "candidate_commit": commit,
            "runs": [run.model_dump(mode="json") for run in verified_runs],
            "latency_deviations": [item.model_dump(mode="json") for item in verified_deviations],
            "run_sha256_by_kind": run_hashes,
            "latency_deviation_sha256_by_run": deviation_hashes,
        }
    )


class _NoLatencyReceipts:
    def commitment(self, purpose: str, parameters: Mapping[str, Any]) -> Commitment:
        del purpose, parameters
        raise PermissionError("latency deviations require persisted owner receipts")

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: object,
        approved_at: datetime,
    ) -> AuthContext:
        del receipt_id, expected_binding, approved_at
        raise PermissionError("latency deviations require persisted owner receipts")


def _load_signed(path: Path) -> SignedEvidence:
    try:
        return SignedEvidence.model_validate_json(
            read_stable_bytes(path, max_bytes=MAX_SIGNED_EVIDENCE_BYTES),
            strict=True,
        )
    except ValidationError as error:
        raise ValueError("signed evidence file invalid") from error


def _load_schema(path: Path) -> dict[str, Any]:
    value = parse_control_json(path, max_bytes=512 * 1024, require_canonical=False)
    if type(value) is not dict:
        raise ValueError("schema root must be an object")
    jsonschema.Draft202012Validator.check_schema(value)
    return cast(dict[str, Any], value)


def _write_atomic_json(path: Path, payload: Mapping[str, Any]) -> None:
    raw = canonical(payload)
    if len(raw) > _MAX_DECISION_BYTES:
        raise ValueError("output too large")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid4()}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(tmp, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        with suppress(FileNotFoundError):
            tmp.unlink()
        raise


def _decision_payload(decision: SoakDecision) -> dict[str, object]:
    return {"allowed": decision.allowed, "failures": list(decision.failures)}


def _cmd_run(args: argparse.Namespace) -> int:
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    _validate_run_cli_args(args)
    composition = load_release_ceremony_composition()
    try:
        signer = composition.signer(
            args.signer_service,
            "soak_run",
            _SystemUtcClock(),
        )
        envelope = _run_soak_from_trusted_observations(
            args.kind,
            args.version,
            args.commit,
            _ConfiguredSoakObservationCollector(composition.observation_path(args.kind)),
            _ConfiguredInstalledState(composition.installed_state_path()),
            signer,
        )
        _write_atomic_bytes(
            args.output,
            canonical(envelope.model_dump(mode="json")),
            max_bytes=MAX_SIGNED_EVIDENCE_BYTES,
        )
        return 0
    finally:
        composition.close()


def _validate_run_cli_args(args: argparse.Namespace) -> None:
    if args.kind == "mixed_500_turns":
        if (
            args.turns != 500
            or args.duration_seconds is not None
            or args.sample_seconds is not None
        ):
            raise ValueError("mixed soak requires exactly --turns 500")
        return
    if args.turns is not None or args.duration_seconds != 28_800 or args.sample_seconds != 60:
        raise ValueError("eight-hour soak requires --duration-seconds 28800 --sample-seconds 60")


def _cmd_verify(args: argparse.Namespace) -> int:
    registry = SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"),
        args.registry,
    )
    decision = verify_soaks(
        tuple(_load_signed(path) for path in args.run),
        _load_schema(args.schema),
        registry,
        args.version,
        args.commit,
        datetime.now(UTC),
        {},
        _NoLatencyReceipts(),
        None,
    )
    _write_atomic_json(args.output, _decision_payload(decision))
    if not decision.allowed:
        print(", ".join(decision.failures), file=sys.stderr)
        return 2
    return 0


def _cmd_bundle(args: argparse.Namespace) -> int:
    registry = SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"),
        args.registry,
    )
    decision = verify_soak_bundle(
        _load_signed(args.bundle),
        _load_schema(args.bundle_schema),
        _load_schema(args.run_schema),
        _load_schema(args.deviation_schema),
        registry,
        args.version,
        args.commit,
        datetime.now(UTC),
        _NoLatencyReceipts(),
    )
    _write_atomic_json(args.output, _decision_payload(decision))
    if not decision.allowed:
        print(", ".join(decision.failures), file=sys.stderr)
        return 2
    return 0


def _run_parser() -> argparse.ArgumentParser:
    run = argparse.ArgumentParser(description="Collect a production Phase 1 soak run")
    run.add_argument("--kind", choices=KINDS, required=True)
    run.add_argument("--turns", type=int)
    run.add_argument("--duration-seconds", type=int)
    run.add_argument("--sample-seconds", type=int)
    run.add_argument("--version", required=True)
    run.add_argument("--commit", required=True)
    run.add_argument("--signer-service", required=True)
    run.add_argument("--output", type=Path, required=True)
    run.set_defaults(func=_cmd_run)
    return run


def _subcommand_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Phase 1 soak evidence tooling")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="collect a production soak run")
    run.add_argument("--kind", choices=KINDS, required=True)
    run.add_argument("--turns", type=int)
    run.add_argument("--duration-seconds", type=int)
    run.add_argument("--sample-seconds", type=int)
    run.add_argument("--version", required=True)
    run.add_argument("--commit", required=True)
    run.add_argument("--signer-service", required=True)
    run.add_argument("--output", type=Path, required=True)
    run.set_defaults(func=_cmd_run)

    verify = commands.add_parser("verify", help="verify three signed soak runs")
    verify.add_argument("--run", action="append", type=Path, required=True)
    verify.add_argument("--schema", type=Path, required=True)
    verify.add_argument("--registry", type=Path, required=True)
    verify.add_argument("--version", required=True)
    verify.add_argument("--commit", required=True)
    verify.add_argument("--output", type=Path, required=True)
    verify.set_defaults(func=_cmd_verify)

    bundle = commands.add_parser("bundle", help="verify a signed soak bundle")
    bundle.add_argument("--bundle", type=Path, required=True)
    bundle.add_argument("--bundle-schema", type=Path, required=True)
    bundle.add_argument("--run-schema", type=Path, required=True)
    bundle.add_argument("--deviation-schema", type=Path, required=True)
    bundle.add_argument("--registry", type=Path, required=True)
    bundle.add_argument("--version", required=True)
    bundle.add_argument("--commit", required=True)
    bundle.add_argument("--output", type=Path, required=True)
    bundle.set_defaults(func=_cmd_bundle)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else list(argv)
    if raw and raw[0] in {"run", "verify", "bundle"}:
        parser = _subcommand_parser()
        args = parser.parse_args(raw)
    else:
        parser = _run_parser()
        args = parser.parse_args(raw)
    try:
        return int(args.func(args))
    except (PermissionError, RuntimeError, TypeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError:
        print("release ceremony file unavailable", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
