from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import jsonschema  # type: ignore[import-untyped]
from pydantic import ValidationError
from tuntun_contracts.actions import (
    ActionBinding,
    LatencyDeviationActionDraft,
    latency_deviation_action_parameters,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext

from scripts.evidence import (
    MAX_SIGNED_EVIDENCE_BYTES,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    parse_control_json,
    read_stable_bytes,
    signed_envelope_sha256,
)

SoakKind = str
KINDS: tuple[SoakKind, ...] = (
    "mixed_500_turns",
    "representative_noise_8h",
    "thermal_memory_8h",
)
RELEASE_LATENCY_ACTION = "release.latency.accept"
FIRST_AUDIO_P95_LIMIT_MS = 4_000


class LatencyDeviationReceiptVerifier(Protocol):
    def commitment(self, purpose: str, parameters: Mapping[str, Any]) -> Commitment: ...

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext: ...


@dataclass(frozen=True, slots=True)
class SoakDecision:
    allowed: bool
    failures: tuple[str, ...]


def _parse_datetime(value: Any) -> datetime:
    if type(value) is not str:
        raise ValueError("datetime value must be a string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("datetime value must be timezone-aware")
    return parsed


def _require_str(value: Any, *, name: str) -> str:
    if type(value) is not str:
        raise ValueError(f"{name} must be a string")
    return value


def _require_int(value: Any, *, name: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    return value


def latency_deviation_parameters(item: Mapping[str, Any]) -> dict[str, object]:
    return dict(latency_deviation_action_parameters(item))


def _binding_raw(item: Mapping[str, Any]) -> Mapping[str, Any]:
    raw = item["auth_binding"]
    if not isinstance(raw, Mapping):
        raise ValueError("latency action binding must be an object")
    return raw


def reconstruct_latency_binding(
    item: Mapping[str, Any],
    receipt_verifier: LatencyDeviationReceiptVerifier,
) -> ActionBinding:
    raw = _binding_raw(item)
    run_id = UUID(_require_str(item["run_id"], name="run_id"))
    metric = _require_str(item["metric"], name="metric")
    if metric != "first_audio_p95_ms":
        raise ValueError("latency deviation metric mismatch")
    parameters = latency_deviation_parameters(item)
    draft = LatencyDeviationActionDraft(
        proposal_id=UUID(_require_str(raw["proposal_id"], name="proposal_id")),
        schema_version="1.0",
        resource_type="soak_run",
        resource_id=run_id,
        parameters_commitment=receipt_verifier.commitment(RELEASE_LATENCY_ACTION, parameters),
        uncertainty_micros=0,
        expires_at=_parse_datetime(item["expires_at"]),
        idempotency_key=UUID(_require_str(raw["idempotency_key"], name="idempotency_key")),
        action_name="release.latency.accept",
        candidate_version=_require_str(item["candidate_version"], name="candidate_version"),
        candidate_commit=_require_str(item["candidate_commit"], name="candidate_commit"),
        run_id=run_id,
        metric="first_audio_p95_ms",
        observed_ms=_require_int(item["observed_ms"], name="observed_ms"),
        limit_ms=_require_int(item["limit_ms"], name="limit_ms"),
        release_notes_sha256=_require_str(
            item["release_notes_sha256"], name="release_notes_sha256"
        ),
    )
    expected = ActionBinding(
        household_id=UUID(_require_str(raw["household_id"], name="household_id")),
        proposal_id=draft.proposal_id,
        turn_id=UUID(_require_str(raw["turn_id"], name="turn_id")),
        idempotency_key=draft.idempotency_key,
        action_name=draft.action_name,
        resource_type=draft.resource_type,
        resource_id=draft.resource_id,
        parameter_commitment=draft.parameters_commitment,
        policy_version=_require_str(raw["policy_version"], name="policy_version"),
        session_id=UUID(_require_str(raw["session_id"], name="session_id")),
        subject_id=UUID(_require_str(raw["subject_id"], name="subject_id")),
    )
    if canonical(raw) != canonical(expected.model_dump(mode="json")):
        raise ValueError("latency action binding mismatch")
    return expected


def verify_latency_deviation(
    envelope: SignedEvidence,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    version: str,
    commit: str,
    run: Mapping[str, Any],
    now: datetime,
    receipt_verifier: LatencyDeviationReceiptVerifier,
) -> bool:
    try:
        item = open_signed_evidence(envelope, schema, registry, "latency_deviation", now)
        expected = {
            "candidate_version": version,
            "candidate_commit": commit,
            "run_id": run["run_id"],
            "metric": "first_audio_p95_ms",
            "observed_ms": run["first_audio_p95_ms"],
            "limit_ms": FIRST_AUDIO_P95_LIMIT_MS,
        }
        if any(item.get(key) != value for key, value in expected.items()):
            return False
        approved_at = _parse_datetime(item["approved_at"])
        expires_at = _parse_datetime(item["expires_at"])
        binding = reconstruct_latency_binding(item, receipt_verifier)
        context = receipt_verifier.verify_owner(
            UUID(_require_str(item["auth_receipt_id"], name="auth_receipt_id")),
            binding,
            approved_at,
        )
    except (KeyError, TypeError, ValueError, RuntimeError, PermissionError):
        return False
    return bool(
        approved_at <= envelope.protected.signed_at <= now < expires_at
        and context.assurance == AssuranceLevel.PASSKEY_VERIFIED
        and context.assurance_source == "passkey"
        and context.subject_id == binding.subject_id
        and context.binding == binding
    )


def _open_soak_envelope(
    envelope: SignedEvidence,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    now: datetime,
) -> Mapping[str, Any] | None:
    try:
        payload: Mapping[str, Any] = open_signed_evidence(
            envelope, schema, registry, "soak_run", now
        )
        return payload
    except (RuntimeError, TypeError, ValueError):
        return None


def _elapsed_seconds(item: Mapping[str, Any]) -> float:
    return (_parse_datetime(item["ended_at"]) - _parse_datetime(item["started_at"])).total_seconds()


def _check_soak_thresholds(
    kind: str,
    item: Mapping[str, Any],
    failures: list[str],
) -> None:
    wall_elapsed = _elapsed_seconds(item)
    monotonic_elapsed = _require_int(
        item["monotonic_elapsed_seconds"],
        name="monotonic_elapsed_seconds",
    )
    if _parse_datetime(item["started_at"]) >= _parse_datetime(item["ended_at"]):
        failures.append(f"{kind}:time_window")
    if abs(wall_elapsed - monotonic_elapsed) > 1:
        failures.append(f"{kind}:elapsed_mismatch")
    if kind.endswith("_8h"):
        if wall_elapsed < 28_800 or monotonic_elapsed < 28_800:
            failures.append(f"{kind}:elapsed")
        if item["sample_count"] < 480:
            failures.append(f"{kind}:samples")
    if kind == "mixed_500_turns":
        if item["completed_turns"] < 500:
            failures.append(f"{kind}:turns")
        if item["sample_count"] < 500:
            failures.append(f"{kind}:samples")
    if item["stop_privacy_p95_ms"] > 250:
        failures.append(f"{kind}:stop_privacy_p95_ms")
    if item["wake_ack_p95_ms"] > 500:
        failures.append(f"{kind}:wake_ack_p95_ms")
    if item["reconnect_p95_ms"] > 30_000:
        failures.append(f"{kind}:reconnect_p95_ms")
    if item["language_follow_rate_micros"] < 950_000:
        failures.append(f"{kind}:language_follow_rate")
    if item["identity_false_reject_rate_micros"] > 50_000:
        failures.append(f"{kind}:identity_false_reject_rate")
    if item["identity_false_personalization_count"] != 0:
        failures.append(f"{kind}:false_personalization")
    if kind == "representative_noise_8h" and item["false_wake_count"] > 1:
        failures.append(f"{kind}:false_wakes")
    if item["unbounded_resource_growth"] is not False:
        failures.append(f"{kind}:resource_growth")
    if item["duplicate_effect_count"] != 0:
        failures.append(f"{kind}:duplicate_effects")
    if item["private_data_finding_count"] != 0 or item["safety_failure_count"] != 0:
        failures.append(f"{kind}:critical_finding")


def verify_soaks(
    envelopes: tuple[SignedEvidence, ...],
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    deviations: Mapping[str, SignedEvidence],
    receipt_verifier: LatencyDeviationReceiptVerifier,
    deviation_schema: Mapping[str, Any] | None = None,
) -> SoakDecision:
    failures: list[str] = []
    reports: list[Mapping[str, Any]] = []
    if len(envelopes) != 3:
        failures.append("run_count")
    for index, envelope in enumerate(envelopes):
        report = _open_soak_envelope(envelope, schema, registry, now)
        if report is None:
            failures.append(f"envelope:{index}:invalid")
        else:
            reports.append(report)
    try:
        kinds = [str(item["kind"]) for item in reports]
    except (KeyError, TypeError, ValueError):
        return SoakDecision(False, tuple(failures + ["run_shape"]))
    if len(set(kinds)) != len(kinds):
        failures.append("duplicate_kind")
    if set(kinds) - set(KINDS):
        failures.append("unexpected_kind")
    for missing in set(KINDS) - set(kinds):
        failures.append(f"missing:{missing}")
    try:
        run_ids = [str(item["run_id"]) for item in reports]
    except (KeyError, TypeError, ValueError):
        return SoakDecision(False, tuple(failures + ["run_shape"]))
    if len(set(run_ids)) != len(run_ids):
        failures.append("duplicate_run_id")

    required_deviation_runs: set[str] = set()
    installed_artifacts: set[str] = set()
    for item in reports:
        try:
            kind = str(item["kind"])
            if item["version"] != version:
                failures.append(f"{kind}:version")
            if item["commit"] != commit:
                failures.append(f"{kind}:commit")
            if _parse_datetime(item["ended_at"]) > now:
                failures.append(f"{kind}:time_window")
            installed_artifacts.add(
                _require_str(
                    item["installed_artifact_sha256"],
                    name="installed_artifact_sha256",
                )
            )
            _check_soak_thresholds(kind, item, failures)
            if item["first_audio_p95_ms"] > FIRST_AUDIO_P95_LIMIT_MS:
                run_id = str(item["run_id"])
                required_deviation_runs.add(run_id)
                deviation = deviations.get(run_id)
                if (
                    deviation is None
                    or deviation_schema is None
                    or not verify_latency_deviation(
                        deviation,
                        deviation_schema,
                        registry,
                        version,
                        commit,
                        item,
                        now,
                        receipt_verifier,
                    )
                ):
                    failures.append(f"{kind}:latency_deviation")
        except (KeyError, TypeError, ValueError):
            failures.append("run_shape")
    if len(installed_artifacts) > 1:
        failures.append("installed_artifact_consistency")
    unused_deviations = set(deviations) - required_deviation_runs
    if unused_deviations:
        failures.append("unused_latency_deviation")
    return SoakDecision(not failures, tuple(failures))


def _signed_evidence_from_payload_item(value: Any) -> SignedEvidence:
    return SignedEvidence.model_validate_json(canonical(value), strict=True)


def verify_soak_bundle(
    envelope: SignedEvidence,
    bundle_schema: Mapping[str, Any],
    run_schema: Mapping[str, Any],
    deviation_schema: Mapping[str, Any],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    receipt_verifier: LatencyDeviationReceiptVerifier,
) -> SoakDecision:
    try:
        bundle = open_signed_evidence(envelope, bundle_schema, registry, "soak_bundle", now)
    except ValueError:
        return SoakDecision(False, ("bundle_envelope",))
    failures: list[str] = []
    if bundle["candidate_version"] != version or bundle["candidate_commit"] != commit:
        failures.append("bundle_candidate")
    try:
        runs = tuple(_signed_evidence_from_payload_item(item) for item in bundle["runs"])
        deviations = tuple(
            _signed_evidence_from_payload_item(item) for item in bundle["latency_deviations"]
        )
    except (KeyError, TypeError, ValueError):
        return SoakDecision(False, tuple(failures + ["bundle_runs"]))
    try:
        actual_run_hashes = {
            _require_str(run.payload["kind"], name="kind"): signed_envelope_sha256(run)
            for run in runs
        }
        if actual_run_hashes != bundle["run_sha256_by_kind"]:
            failures.append("bundle_child_hashes")
        deviation_by_run = {
            _require_str(item.payload["run_id"], name="run_id"): item for item in deviations
        }
        actual_deviation_hashes = {
            run_id: signed_envelope_sha256(item) for run_id, item in deviation_by_run.items()
        }
        if len(deviation_by_run) != len(deviations):
            failures.append("bundle_deviation_duplicates")
        if actual_deviation_hashes != bundle["latency_deviation_sha256_by_run"]:
            failures.append("bundle_deviation_hashes")
        expected_deviation_runs = {
            str(run.payload["run_id"])
            for run in runs
            if run.payload["first_audio_p95_ms"] > FIRST_AUDIO_P95_LIMIT_MS
        }
        if set(deviation_by_run) != expected_deviation_runs:
            failures.append("bundle_deviation_set")
    except (KeyError, TypeError, ValueError):
        return SoakDecision(False, tuple(failures + ["bundle_runs"]))
    decision = verify_soaks(
        runs,
        run_schema,
        registry,
        version,
        commit,
        now,
        deviation_by_run,
        receipt_verifier,
        deviation_schema,
    )
    failures.extend(decision.failures)
    return SoakDecision(not failures, tuple(failures))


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
    return value


def _load_deviations(directory: Path) -> tuple[SignedEvidence, ...]:
    if not directory.exists():
        return ()
    if not directory.is_dir():
        raise ValueError("latency deviation path must be a directory")
    return tuple(_load_signed(path) for path in sorted(directory.glob("*.json")))


def _write_atomic_signed(path: Path, envelope: SignedEvidence) -> None:
    raw = canonical(envelope.model_dump(mode="json"))
    if len(raw) > MAX_SIGNED_EVIDENCE_BYTES:
        raise ValueError("signed evidence output too large")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid4()}.tmp")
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


def _cmd_bundle(args: argparse.Namespace) -> int:
    from scripts.release_ceremony_composition import load_release_ceremony_composition
    from scripts.run_soak import build_soak_bundle

    composition = load_release_ceremony_composition()
    registry = SignerRegistry.load(args.signer_registry_schema, args.signer_registry)
    deviations = _load_deviations(args.latency_deviation_dir)
    receipt_verifier = (
        composition.latency_receipt_verifier(current_candidate=(args.version, args.commit))
        if deviations
        else _NoLatencyReceipts()
    )
    typed_receipt_verifier = cast(LatencyDeviationReceiptVerifier, receipt_verifier)
    try:
        bundle = build_soak_bundle(
            tuple(_load_signed(path) for path in args.run),
            deviations,
            composition.signer(
                args.bundle_signer_service,
                "soak_bundle",
                _SystemUtcClock(),
            ),
            soak_schema=_load_schema(args.run_schema),
            registry=registry,
            version=args.version,
            commit=args.commit,
            now=datetime.now(UTC),
            receipt_verifier=typed_receipt_verifier,
            deviation_schema=_load_schema(args.latency_deviation_schema),
        )
        opened = verify_soak_bundle(
            bundle,
            _load_schema(args.bundle_schema),
            _load_schema(args.run_schema),
            _load_schema(args.latency_deviation_schema),
            registry,
            args.version,
            args.commit,
            datetime.now(UTC),
            typed_receipt_verifier,
        )
        if not opened.allowed:
            raise ValueError("soak bundle verification failed: " + ", ".join(opened.failures))
        _write_atomic_signed(args.bundle_output, bundle)
        return 0
    finally:
        close = getattr(receipt_verifier, "close", None)
        if callable(close):
            close()
        composition.close()


class _SystemUtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Phase 1 soak evidence verification tooling")
    commands = parser.add_subparsers(dest="command", required=True)
    bundle = commands.add_parser("bundle", help="build and verify a signed soak bundle")
    bundle.add_argument("--run-schema", type=Path, required=True)
    bundle.add_argument("--bundle-schema", type=Path, required=True)
    bundle.add_argument("--latency-deviation-schema", type=Path, required=True)
    bundle.add_argument("--signer-registry", type=Path, required=True)
    bundle.add_argument("--signer-registry-schema", type=Path, required=True)
    bundle.add_argument("--version", required=True)
    bundle.add_argument("--commit", required=True)
    bundle.add_argument("--latency-deviation-dir", type=Path, required=True)
    bundle.add_argument("--bundle-signer-service", required=True)
    bundle.add_argument("--bundle-output", type=Path, required=True)
    bundle.add_argument("run", nargs=3, type=Path)
    bundle.set_defaults(func=_cmd_bundle)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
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
