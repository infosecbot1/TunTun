from __future__ import annotations

import asyncio
import base64
import inspect
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import pytest
import tuntun_core.bootstrap.installed_live_cloud_production as installed_production
import tuntun_core.services.providers.openai_speech_activation_commissioning as commissioning
from tuntun_core.bootstrap.installed_live_cloud_production import (
    _current_openai_speech_activation,
    _InstalledAccess,
    _InstalledPaths,
    _PolicyBoundActivationEvidenceSource,
    _read_current_openai_speech_activation,
    _require_existing_installation_root,
    _run_without_active_loop,
)
from tuntun_core.bootstrap.live_cloud_poc import run_live_cloud_simulated_managed
from tuntun_core.resources.live_cloud_bundle import (
    LiveCloudPocResourceBundle,
    load_live_cloud_poc_resource_bundle_from_paths,
    repository_live_cloud_resource_paths,
)
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAISpeechActivationPolicySnapshot,
    openai_speech_activation_snapshot_uuid,
)
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    CloudRequestBoundTtsEvidence,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)

NOW = datetime(2026, 9, 9, 9, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[3]


class _PrivateInstalledFailure(Exception):
    pass


def _policy(**overrides: object) -> OpenAISpeechActivationPolicySnapshot:
    values: dict[str, object] = {
        "provider": "openai",
        "endpoint": "https://api.openai.com/v1",
        "region": "global",
        "review_version": 7,
        "project_id_commitment_sha256": "a" * 64,
        "provider_review_canonical_sha256": "b" * 64,
        "provider_review_source_sha256": "c" * 64,
        "provider_review_expires_at": NOW + timedelta(days=1),
        "hard_limit_settings_commitment_sha256": "d" * 64,
        "hard_limit_dashboard_evidence_sha256": "e" * 64,
        "hard_limit_threshold_micros_usd": 100_000_000,
        "hard_limit_currency": "USD",
        "hard_limit_interval": "provider_month",
        "hard_limit_enforcement_status": "enforcing",
        "runtime_credential_kind": "project_service_account",
        "runtime_admin_key_present": False,
        "stt_model": "gpt-transcribe",
        "tts_model": "tts-1",
    }
    values.update(overrides)
    return OpenAISpeechActivationPolicySnapshot(**cast(Any, values))


def _sha(byte: int) -> str:
    return base64.b64encode(bytes([byte]) * 32).decode("ascii")


def _speech_pair(
    policy: OpenAISpeechActivationPolicySnapshot,
) -> tuple[CloudRequestBoundSttEvidence, CloudRequestBoundTtsEvidence]:
    review_id = openai_speech_activation_snapshot_uuid("review", policy)
    issued_at = NOW
    expires_at = NOW + timedelta(minutes=5)
    stt = CloudRequestBoundSttEvidence(
        review_receipt_id=review_id,
        provenance_receipt_id=openai_speech_activation_snapshot_uuid("stt-provenance", policy),
        measured_at=NOW,
        provider="openai",
        model="gpt-transcribe",
        purpose="cloud_stt",
        endpoint_path="/audio/transcriptions",
        method="POST",
        provider_request_id="req_stt_activation_probe",
        request_transport="multipart/form-data",
        request_file_container="wav",
        request_file_content_type="audio/wav",
        request_file_name="turn.wav",
        source_sample_format="s16le",
        source_sample_rate_hz=16_000,
        source_channels=1,
        source_interleaved=False,
        source_channel_layout="mono",
        max_audio_bytes=8_388_608,
        max_audio_millis=90_000,
        language_hints_parameter="languages",
        language_hints_max_count=2,
        chunking_strategy_parameter_sent=False,
        keywords_parameter_sent=False,
        known_speaker_names_parameter_sent=False,
        known_speaker_references_parameter_sent=False,
        language_parameter_sent=False,
        response_format="json",
        stream_parameter_sent=False,
        include_parameter_sent=False,
        prompt_parameter_sent=False,
        timestamp_granularities_parameter_sent=False,
        response_usage_basis="duration",
        response_max_bytes=1_048_576,
        request_capture_sha256_b64=_sha(1),
        response_capture_sha256_b64=_sha(2),
        schema_version="tuntun.cloud-stt-activation-evidence.v1",
        receipt_id=UUID(int=101),
        issued_at=issued_at,
        expires_at=expires_at,
        receipt_hmac_key_id="cloud-activation-hmac-v1",
        receipt_hmac_b64=_sha(3),
    )
    tts = CloudRequestBoundTtsEvidence(
        review_receipt_id=review_id,
        provenance_receipt_id=openai_speech_activation_snapshot_uuid("tts-provenance", policy),
        measured_at=NOW,
        provider="openai",
        model="tts-1",
        provider_request_id="req_tts_activation_probe",
        accounting_basis="request_bound_exact",
        binary_response_has_usage=False,
        character_limit=4_096,
        response_format="pcm",
        pcm_evidence_kind="owner_retained_binary_capture",
        pcm_sample_format="s16le",
        pcm_sample_rate_hz=24_000,
        pcm_channels=1,
        pcm_interleaved=False,
        pcm_container="raw",
        request_capture_sha256_b64=_sha(4),
        pcm_capture_sha256_b64=_sha(5),
        schema_version="tuntun.cloud-tts-activation-evidence.v1",
        receipt_id=UUID(int=102),
        issued_at=issued_at,
        expires_at=expires_at,
        receipt_hmac_key_id="cloud-activation-hmac-v1",
        receipt_hmac_b64=_sha(6),
    )
    return stt, tts


def test_current_speech_activation_requires_one_policy_bound_pair() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)

    current = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)

    assert current.policy is policy
    assert current.stt is stt
    assert current.tts is tts
    assert current.generation == policy.review_version
    assert current.observed_at == NOW
    assert current.authority_id.startswith("openai-speech:")
    assert "req_" not in current.authority_id


def test_shared_current_speech_activation_requires_same_policy_bound_pair() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    assert hasattr(
        commissioning,
        "require_current_openai_speech_activation",
    ), "shared OpenAI speech activation helper required"

    current = commissioning.require_current_openai_speech_activation(
        policy,
        stt,
        tts,
        observed_at=NOW,
    )

    assert hasattr(
        commissioning,
        "CurrentOpenAISpeechActivation",
    ), "shared OpenAI speech activation result required"
    assert type(current) is commissioning.CurrentOpenAISpeechActivation
    assert current.policy is policy
    assert current.stt is stt
    assert current.tts is tts
    assert current.generation == policy.review_version
    assert current.observed_at == NOW
    assert current.authority_id.startswith("openai-speech:")


def test_shared_current_speech_activation_requires_exact_utc_observation() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    non_utc = NOW.astimezone(timezone(timedelta(hours=1)))

    with pytest.raises(
        PermissionError,
        match="openai_speech_activation_commissioning_unavailable",
    ):
        commissioning.require_current_openai_speech_activation(
            policy,
            stt,
            tts,
            observed_at=non_utc,
        )


@pytest.mark.parametrize(
    "mutation",
    (
        lambda policy, stt, tts: (stt, replace(tts, review_receipt_id=UUID(int=901))),
        lambda policy, stt, tts: (
            stt,
            replace(tts, measured_at=tts.measured_at + timedelta(microseconds=1)),
        ),
        lambda policy, stt, tts: (stt, replace(tts, receipt_id=stt.receipt_id)),
        lambda policy, stt, tts: (
            replace(stt, provenance_receipt_id=UUID(int=902)),
            tts,
        ),
    ),
    ids=("review", "measurement", "receipt-replay", "provenance"),
)
def test_current_speech_activation_rejects_unbound_pair(mutation: Any) -> None:
    policy = _policy()
    stt, tts = mutation(policy, *_speech_pair(policy))

    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)


def test_existing_installation_probe_never_creates_missing_root(tmp_path: Path) -> None:
    missing = tmp_path / "Tuntun"

    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        _require_existing_installation_root(missing)

    assert not missing.exists()


def test_existing_installation_probe_never_creates_missing_database(tmp_path: Path) -> None:
    root = tmp_path / "Tuntun"
    data = root / "data"
    root.mkdir(mode=0o700)
    data.mkdir(mode=0o700)

    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        _require_existing_installation_root(root)

    assert not (data / "tuntun.db").exists()


class _Guard:
    def __init__(self, *policies: OpenAISpeechActivationPolicySnapshot) -> None:
        self._policies = list(policies)

    async def require_current(self) -> OpenAISpeechActivationPolicySnapshot:
        return self._policies.pop(0)


class _Store:
    def __init__(self, raw: bytes) -> None:
        self._raw = raw
        self.keys: list[str] = []

    async def read_current(self, key: str) -> bytes:
        self.keys.append(key)
        return self._raw


class _PairStore:
    def __init__(self, pair: tuple[bytes, bytes]) -> None:
        self._pair = pair
        self.reads = 0

    async def read_current_openai_speech_pair(self) -> tuple[bytes, bytes]:
        self.reads += 1
        return self._pair


class _CancellingPairStore:
    async def read_current_openai_speech_pair(self) -> tuple[bytes, bytes]:
        raise asyncio.CancelledError


class _NowClock:
    def now(self) -> datetime:
        return NOW


def _source_access(guard: _Guard, store: _Store) -> _InstalledAccess:
    return _InstalledAccess(
        paths=_InstalledPaths(
            root=Path("/private/tmp/Tuntun"),
            data=Path("/private/tmp/Tuntun/data"),
            database=Path("/private/tmp/Tuntun/data/tuntun.db"),
            models=Path("/private/tmp/Tuntun/models"),
        ),
        engine=cast(Any, object()),
        uow_factory=cast(Any, object()),
        clock=cast(Any, object()),
        task1_keys=cast(Any, object()),
        runtime_identities=cast(Any, object()),
        policy_guard=cast(Any, guard),
        evidence_store=cast(Any, store),
    )


def _pair_access(guard: _Guard, store: object) -> _InstalledAccess:
    return _InstalledAccess(
        paths=cast(Any, object()),
        engine=cast(Any, object()),
        uow_factory=cast(Any, object()),
        clock=cast(Any, _NowClock()),
        task1_keys=cast(Any, object()),
        runtime_identities=cast(Any, object()),
        policy_guard=cast(Any, guard),
        evidence_store=cast(Any, store),
    )


@pytest.mark.asyncio
async def test_current_activation_read_binds_one_atomic_pair_between_policy_reads() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(stt),
            encode_cloud_tts_activation_evidence(tts),
        )
    )

    current = await _read_current_openai_speech_activation(
        _pair_access(_Guard(policy, policy), store)
    )

    assert current.stt == stt
    assert current.tts == tts
    assert store.reads == 1


@pytest.mark.asyncio
async def test_current_activation_recheck_accepts_same_authority_with_advancing_clock() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(stt),
            encode_cloud_tts_activation_evidence(tts),
        )
    )
    access = _pair_access(_Guard(policy, policy, policy, policy), store)
    expected = await _read_current_openai_speech_activation(access)

    class LaterClock:
        def now(self) -> datetime:
            return NOW + timedelta(seconds=1)

    access = replace(access, clock=cast(Any, LaterClock()))
    actual = await _read_current_openai_speech_activation(access, expected=expected)

    assert actual.observed_at == NOW + timedelta(seconds=1)
    assert actual.authority_id == expected.authority_id
    assert actual.stt == expected.stt
    assert actual.tts == expected.tts
    assert store.reads == 2


@pytest.mark.asyncio
async def test_current_activation_recheck_accepts_equal_time() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(stt),
            encode_cloud_tts_activation_evidence(tts),
        )
    )
    access = _pair_access(_Guard(policy, policy, policy, policy), store)
    expected = await _read_current_openai_speech_activation(access)

    actual = await _read_current_openai_speech_activation(access, expected=expected)

    assert actual == expected
    assert store.reads == 2


@pytest.mark.asyncio
async def test_current_activation_recheck_rejects_backwards_time() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(stt),
            encode_cloud_tts_activation_evidence(tts),
        )
    )
    access = _pair_access(_Guard(policy, policy, policy, policy), store)

    class AdmissionClock:
        def now(self) -> datetime:
            return NOW + timedelta(seconds=2)

    access = replace(access, clock=cast(Any, AdmissionClock()))
    expected = await _read_current_openai_speech_activation(access)

    class EarlierClock:
        def now(self) -> datetime:
            return NOW + timedelta(seconds=1)

    access = replace(access, clock=cast(Any, EarlierClock()))
    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        await _read_current_openai_speech_activation(access, expected=expected)

    assert store.reads == 2


@pytest.mark.asyncio
async def test_current_activation_recheck_rejects_receipt_expiry() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(stt),
            encode_cloud_tts_activation_evidence(tts),
        )
    )
    access = _pair_access(_Guard(policy, policy, policy, policy), store)
    expected = await _read_current_openai_speech_activation(access)

    class ExpiryClock:
        def now(self) -> datetime:
            return NOW + timedelta(minutes=5)

    access = replace(access, clock=cast(Any, ExpiryClock()))
    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        await _read_current_openai_speech_activation(access, expected=expected)

    assert store.reads == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("replacement", ("pair", "policy"), ids=("pair", "policy"))
async def test_current_activation_recheck_rejects_valid_replacement(
    replacement: str,
) -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    expected = await _read_current_openai_speech_activation(
        _pair_access(
            _Guard(policy, policy),
            _PairStore(
                (
                    encode_cloud_stt_activation_evidence(stt),
                    encode_cloud_tts_activation_evidence(tts),
                )
            ),
        )
    )
    if replacement == "pair":
        current_policy = policy
        current_stt = replace(stt, receipt_id=UUID(int=201))
        current_tts = replace(tts, receipt_id=UUID(int=202))
    else:
        current_policy = _policy(review_version=policy.review_version + 1)
        current_stt, current_tts = _speech_pair(current_policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(current_stt),
            encode_cloud_tts_activation_evidence(current_tts),
        )
    )

    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        await _read_current_openai_speech_activation(
            _pair_access(_Guard(current_policy, current_policy), store),
            expected=expected,
        )

    assert store.reads == 1


def test_same_activation_rejects_each_changed_authority_field() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    current = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)

    for changed in (
        replace(current, authority_id="openai-speech:" + "0" * 64),
        replace(current, generation=current.generation + 1),
        replace(current, policy=replace(current.policy, review_version=8)),
        replace(current, stt=replace(current.stt, request_capture_sha256_b64=_sha(7))),
        replace(current, tts=replace(current.tts, pcm_capture_sha256_b64=_sha(8))),
    ):
        assert not installed_production._same_activation(current, changed)


@pytest.mark.asyncio
async def test_current_activation_read_rejects_policy_drift_after_atomic_pair() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    store = _PairStore(
        (
            encode_cloud_stt_activation_evidence(stt),
            encode_cloud_tts_activation_evidence(tts),
        )
    )

    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        await _read_current_openai_speech_activation(
            _pair_access(
                _Guard(policy, _policy(review_version=policy.review_version + 1)),
                store,
            )
        )


@pytest.mark.asyncio
async def test_current_activation_read_preserves_cancellation() -> None:
    policy = _policy()

    with pytest.raises(asyncio.CancelledError):
        await _read_current_openai_speech_activation(
            _pair_access(_Guard(policy), _CancellingPairStore())
        )


@pytest.mark.asyncio
async def test_policy_bound_source_rereads_policy_around_exact_evidence() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    expected = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)
    raw = encode_cloud_stt_activation_evidence(stt)
    store = _Store(raw)
    source = _PolicyBoundActivationEvidenceSource(
        _source_access(_Guard(policy, policy), store),
        expected,
    )

    assert await source.read_current("provider.openai.cloud_stt.activation.current") == raw
    assert store.keys == ["provider.openai.cloud_stt.activation.current"]


@pytest.mark.asyncio
async def test_policy_bound_source_rejects_policy_drift_after_evidence_read() -> None:
    policy = _policy()
    stt, tts = _speech_pair(policy)
    expected = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)
    source = _PolicyBoundActivationEvidenceSource(
        _source_access(
            _Guard(policy, _policy(review_version=policy.review_version + 1)),
            _Store(encode_cloud_stt_activation_evidence(stt)),
        ),
        expected,
    )

    with pytest.raises(PermissionError, match="installed_live_cloud_composition_unavailable"):
        await source.read_current("provider.openai.cloud_stt.activation.current")


@pytest.mark.asyncio
async def test_sync_probe_rejects_active_loop_without_constructing_coroutine() -> None:
    calls = 0

    async def operation() -> int:
        nonlocal calls
        calls += 1
        return 1

    with pytest.raises(RuntimeError, match="installed_live_cloud_evidence_unavailable"):
        _run_without_active_loop(operation)

    assert calls == 0


@pytest.mark.asyncio
async def test_probe_rejects_active_loop_before_opening_installed_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def build_access() -> _InstalledAccess:
        calls.append("build")
        raise AssertionError("installed access must remain unopened")

    monkeypatch.setattr(installed_production, "_build_installed_access", build_access)

    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
        installed_production.probe_installed_live_cloud_evidence()

    assert calls == []


def test_probe_maps_unexpected_installed_failure_to_public_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def build_access() -> _InstalledAccess:
        raise _PrivateInstalledFailure("private installed-state detail")

    monkeypatch.setattr(installed_production, "_build_installed_access", build_access)

    with pytest.raises(PermissionError) as captured:
        installed_production.probe_installed_live_cloud_evidence()

    assert str(captured.value) == "installed_live_cloud_evidence_unavailable"
    assert captured.value.__cause__ is None


def test_dependency_builder_maps_unexpected_resource_failure_to_public_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def load_bundle() -> object:
        raise _PrivateInstalledFailure("private packaged-resource detail")

    monkeypatch.setattr(
        installed_production,
        "load_packaged_live_cloud_poc_resource_bundle",
        load_bundle,
    )

    with pytest.raises(PermissionError) as captured:
        installed_production.build_production_live_cloud_dependencies()

    assert str(captured.value) == "installed_live_cloud_composition_unavailable"
    assert captured.value.__cause__ is None


def _repository_bundle() -> LiveCloudPocResourceBundle:
    return load_live_cloud_poc_resource_bundle_from_paths(
        repository_live_cloud_resource_paths(ROOT),
        model_root=ROOT / "var" / "models",
    )


def test_dependency_builder_defers_installed_access_until_managed_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _repository_bundle()
    calls: list[str] = []

    def build_access() -> _InstalledAccess:
        calls.append("build")
        raise AssertionError("installed access must remain unopened")

    monkeypatch.setattr(
        installed_production,
        "load_packaged_live_cloud_poc_resource_bundle",
        lambda: bundle,
    )
    monkeypatch.setattr(
        LiveCloudPocResourceBundle,
        "require_current",
        lambda self, now: None,
    )
    monkeypatch.setattr(installed_production, "_build_installed_access", build_access)

    dependencies = installed_production.build_production_live_cloud_dependencies()

    assert dependencies is not None
    assert calls == []


class _TrackingUowClose:
    def __init__(self) -> None:
        self.calls = 0

    async def aclose(self) -> None:
        self.calls += 1


class _TrackingEngineDispose:
    def __init__(self) -> None:
        self.calls = 0

    def dispose(self) -> None:
        self.calls += 1


class _StubSecrets:
    def get(self, service: str, account: str) -> bytes:
        return b"d" * 32


class _StubTask1Keys:
    def current_keys(self) -> object:
        return object()


@pytest.mark.asyncio
async def test_installed_access_build_closes_partial_storage_on_late_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    uow = _TrackingUowClose()
    engine = _TrackingEngineDispose()
    paths = _InstalledPaths(
        root=Path("/private/tmp/Tuntun"),
        data=Path("/private/tmp/Tuntun/data"),
        database=Path("/private/tmp/Tuntun/data/tuntun.db"),
        models=Path("/private/tmp/Tuntun/models"),
    )

    def fail_after_storage(*args: object, **kwargs: object) -> object:
        raise _PrivateInstalledFailure("private post-storage construction detail")

    monkeypatch.setattr(
        installed_production,
        "_require_existing_installation_root",
        lambda root: paths,
    )
    monkeypatch.setattr(
        installed_production,
        "MacOSKeychainSecretProvider",
        _StubSecrets,
    )
    monkeypatch.setattr(
        installed_production,
        "SecretProviderTask1IdentityKeyProvider",
        lambda secrets: _StubTask1Keys(),
    )
    monkeypatch.setattr(
        installed_production,
        "create_sqlcipher_engine",
        lambda database, key: engine,
    )
    monkeypatch.setattr(
        installed_production,
        "AsyncUnitOfWorkFactory",
        lambda candidate: uow,
    )
    monkeypatch.setattr(
        installed_production,
        "_FixedPathKeychainRuntimeProviderIdentityReader",
        fail_after_storage,
    )

    with pytest.raises(
        _PrivateInstalledFailure,
        match="private post-storage construction detail",
    ):
        await installed_production._build_installed_access()

    assert uow.calls == 1
    assert engine.calls == 1


@pytest.mark.asyncio
async def test_failed_managed_start_closes_lazily_opened_installed_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = _repository_bundle()
    currentness_checks = 0
    builds = 0
    uow = _TrackingUowClose()
    engine = _TrackingEngineDispose()

    def require_current(self: LiveCloudPocResourceBundle, now: datetime) -> None:
        nonlocal currentness_checks
        currentness_checks += 1
        if currentness_checks == 3:
            raise _PrivateInstalledFailure("private post-open startup detail")

    async def build_access(
        *,
        root: Path | None = None,
        clock: object | None = None,
    ) -> _InstalledAccess:
        nonlocal builds
        builds += 1
        assert root is None
        assert clock is not None
        return _InstalledAccess(
            paths=cast(Any, object()),
            engine=cast(Any, engine),
            uow_factory=cast(Any, uow),
            clock=cast(Any, clock),
            task1_keys=cast(Any, object()),
            runtime_identities=cast(Any, object()),
            policy_guard=cast(Any, object()),
            evidence_store=cast(Any, object()),
        )

    monkeypatch.setattr(
        installed_production,
        "load_packaged_live_cloud_poc_resource_bundle",
        lambda: bundle,
    )
    monkeypatch.setattr(LiveCloudPocResourceBundle, "require_current", require_current)
    monkeypatch.setattr(installed_production, "_build_installed_access", build_access)

    dependencies = installed_production.build_production_live_cloud_dependencies()
    assert builds == 0

    with pytest.raises(_PrivateInstalledFailure, match="private post-open startup detail"):
        await run_live_cloud_simulated_managed(
            dependencies,
            capture_pcm=b"\x00\x00",
            turns=1,
        )

    assert builds == 1
    assert uow.calls == 1
    assert engine.calls == 1


class _CancellingClose:
    async def aclose(self) -> None:
        raise asyncio.CancelledError


class _FailingDispose:
    def dispose(self) -> None:
        raise RuntimeError("dispose failed")


@pytest.mark.asyncio
async def test_installed_access_close_preserves_cancellation_when_dispose_fails() -> None:
    access = _InstalledAccess(
        paths=cast(Any, object()),
        engine=cast(Any, _FailingDispose()),
        uow_factory=cast(Any, _CancellingClose()),
        clock=cast(Any, object()),
        task1_keys=cast(Any, object()),
        runtime_identities=cast(Any, object()),
        policy_guard=cast(Any, object()),
        evidence_store=cast(Any, object()),
    )

    with pytest.raises(asyncio.CancelledError) as captured:
        await access.close()

    assert captured.value.__notes__ == ["additional installed live cloud engine cleanup failure"]


def test_installed_ptt_composer_uses_closed_profile_without_placeholder_player() -> None:
    source = inspect.getsource(installed_production._InstalledProviderFreeRuntime.start)
    assert "ProductionContainer.build_guest_ptt(" in source
    assert "ProductionContainer.build(" not in source
    assert "timer_prompt_player" not in source
    assert "FixedPromptPlayer(" not in source
    assert not hasattr(installed_production, "_UnavailableFixedPromptSink")
