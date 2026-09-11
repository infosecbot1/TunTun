from __future__ import annotations

import asyncio
import base64
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Any, Self, cast
from uuid import UUID

import pytest
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAIProviderProbeCapture,
    OpenAISpeechActivationApproval,
    OpenAISpeechActivationCommissioner,
    OpenAISpeechActivationGovernanceReceipt,
    OpenAISpeechActivationPolicySnapshot,
    SqlOpenAISpeechActivationCommissioningGateway,
    SqlOpenAISpeechActivationPolicyGuard,
    openai_speech_activation_snapshot_uuid,
)
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.providers.tts_activation import (
    parse_cloud_stt_activation_evidence,
    parse_cloud_tts_activation_evidence,
)

NOW = datetime(2026, 9, 9, 9, 0, tzinfo=UTC)
ROOT = bytes(range(32))
KEY_ID = "cloud-activation-hmac-v1"
PRIVATE_AUDIO = b"private child speech pcm"
PRIVATE_TEXT = "private child says hello"
STT_BODY = b'{"text":"Tuntun activation probe.","usage":{"seconds":1,"type":"duration"}}'
TTS_PCM = bytes(range(1, 97)) * 200


class FixedClock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class Guard:
    def __init__(self, *values: object) -> None:
        self.values = list(values)
        self.calls = 0

    async def require_current(self) -> OpenAISpeechActivationPolicySnapshot:
        self.calls += 1
        value = self.values.pop(0)
        if isinstance(value, BaseException):
            raise value
        return cast(OpenAISpeechActivationPolicySnapshot, value)


class Client:
    def __init__(
        self,
        *,
        stt: OpenAIProviderProbeCapture | BaseException | None = None,
        tts: OpenAIProviderProbeCapture | BaseException | None = None,
        close_error: BaseException | None = None,
    ) -> None:
        self.stt = stt or _capture("req_stt_live_probe", PRIVATE_AUDIO, STT_BODY)
        self.tts = tts or _capture(
            "req_tts_live_probe",
            PRIVATE_TEXT.encode(),
            TTS_PCM,
            purpose="cloud_tts",
        )
        self.close_error = close_error
        self.stt_calls = 0
        self.tts_calls = 0
        self.calls: list[str] = []
        self.close_calls = 0

    async def collect_stt_activation_evidence(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> OpenAIProviderProbeCapture:
        del policy
        self.stt_calls += 1
        self.calls.append("stt")
        if isinstance(self.stt, BaseException):
            raise self.stt
        return self.stt

    async def collect_tts_activation_evidence(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> OpenAIProviderProbeCapture:
        del policy
        self.tts_calls += 1
        self.calls.append("tts")
        if isinstance(self.tts, BaseException):
            raise self.tts
        return self.tts

    async def aclose(self) -> None:
        self.close_calls += 1
        if self.close_error is not None:
            raise self.close_error


class Store:
    def __init__(self, error: BaseException | None = None) -> None:
        self.error = error
        self.pairs: list[tuple[bytes, bytes]] = []

    async def upsert_openai_speech_pair(self, stt_evidence: bytes, tts_evidence: bytes) -> None:
        if self.error is not None:
            raise self.error
        self.pairs.append((stt_evidence, tts_evidence))


class StructuralAsyncUnitOfWork:
    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        return False

    async def run_sync(self, operation: Callable[[Any], Any]) -> Any:
        raise AssertionError("not reached")

    def signal_after_commit(self, name: str) -> None:
        raise AssertionError("not reached")

    async def commit(self) -> None:
        raise AssertionError("not reached")

    async def rollback(self) -> None:
        raise AssertionError("not reached")


class StructuralAsyncUnitOfWorkFactory:
    def __call__(self) -> StructuralAsyncUnitOfWork:
        return StructuralAsyncUnitOfWork()


class RuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        raise AssertionError(f"not reached: {provider}")


class PrimaryProviderError(RuntimeError):
    pass


class CleanupCloseError(RuntimeError):
    pass


def _exception_notes(error: BaseException | None) -> tuple[str, ...]:
    if error is None:
        return ()
    return tuple(str(note) for note in getattr(error, "__notes__", ()))


@dataclass(frozen=True, slots=True)
class MissingGovernanceCapture:
    provider_request_id: str
    request_body: bytes
    response_body: bytes


def _snapshot(**overrides: object) -> OpenAISpeechActivationPolicySnapshot:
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


def _approval(**overrides: object) -> OpenAISpeechActivationApproval:
    values: dict[str, object] = {
        "owner_explicit_activation_commissioning": True,
        "allow_paid_openai_stt_probe": True,
        "allow_paid_openai_tts_probe": True,
        "commit_current_sql_evidence": True,
    }
    values.update(overrides)
    return OpenAISpeechActivationApproval(**cast(Any, values))


def test_snapshot_uuid_is_label_and_policy_bound() -> None:
    policy = _snapshot()

    review = openai_speech_activation_snapshot_uuid("review", policy)

    assert type(review) is UUID
    assert review.version == 5
    assert review.variant == "specified in RFC 4122"
    assert review == openai_speech_activation_snapshot_uuid("review", policy)
    assert review != openai_speech_activation_snapshot_uuid("stt-provenance", policy)
    assert review != openai_speech_activation_snapshot_uuid(
        "review",
        _snapshot(review_version=policy.review_version + 1),
    )


@pytest.mark.parametrize("label", ("", "other", object()))
def test_snapshot_uuid_rejects_unknown_labels(label: object) -> None:
    with pytest.raises(PermissionError, match="openai_speech_activation_commissioning_unavailable"):
        openai_speech_activation_snapshot_uuid(cast(Any, label), _snapshot())


def test_sql_speech_activation_boundaries_accept_transaction_factory_protocol() -> None:
    factory = StructuralAsyncUnitOfWorkFactory()
    policy_guard = SqlOpenAISpeechActivationPolicyGuard(
        factory,
        RuntimeIdentities(),
        FixedClock(),
    )

    gateway = SqlOpenAISpeechActivationCommissioningGateway(
        factory,
        policy_guard=policy_guard,
        clock=FixedClock(),
    )

    assert policy_guard is not None
    assert gateway is not None


def _capture(
    provider_request_id: str,
    request_body: bytes,
    response_body: bytes,
    *,
    purpose: str = "cloud_stt",
) -> OpenAIProviderProbeCapture:
    return OpenAIProviderProbeCapture(
        provider_request_id=provider_request_id,
        request_body=request_body,
        response_body=response_body,
        governance_receipt=_governance_receipt(
            provider_request_id=provider_request_id,
            request_body=request_body,
            response_body=response_body,
            purpose=purpose,
        ),
    )


def _governance_receipt(
    *,
    provider_request_id: str,
    request_body: bytes,
    response_body: bytes,
    purpose: str,
) -> OpenAISpeechActivationGovernanceReceipt:
    is_tts = purpose == "cloud_tts"
    input_units = len(PRIVATE_TEXT) if is_tts else 1000
    return OpenAISpeechActivationGovernanceReceipt(
        purpose=cast(Any, purpose),
        provider="openai",
        model="tts-1" if is_tts else "gpt-transcribe",
        route_authorization_id=UUID(int=101 if is_tts else 201),
        budget_reservation_id=UUID(int=102 if is_tts else 202),
        attempt_id=UUID(int=103 if is_tts else 203),
        provider_call_id=UUID(int=104 if is_tts else 204),
        provider_usage_receipt_id=UUID(int=105 if is_tts else 205),
        policy_commitment_sha256=_snapshot().commitment_sha256(),
        request_capture_sha256_b64=_sha(request_body),
        response_capture_sha256_b64=_sha(response_body),
        provider_request_id=provider_request_id,
        accounting_basis="request_bound_exact" if is_tts else "provider_reported_exact",
        input_bytes=len(request_body),
        input_units=input_units,
        billable_units=input_units,
        issued_at=NOW,
        finished_at=NOW,
        expires_at=NOW + timedelta(minutes=5),
    )


def _commissioner(
    *,
    guard: Guard | None = None,
    client: Client | None = None,
    store: Store | None = None,
) -> tuple[OpenAISpeechActivationCommissioner, Guard, Client, Store]:
    selected_guard = guard or Guard(_snapshot(), _snapshot(), _snapshot())
    selected_client = client or Client()
    selected_store = store or Store()
    commissioner = OpenAISpeechActivationCommissioner(
        policy_guard=selected_guard,
        client_factory=lambda: selected_client,
        evidence_store=selected_store,
        clock=FixedClock(),
        commitment_root=ROOT,
        key_id=KEY_ID,
        receipt_id_factory=_receipt_ids(),
    )
    return commissioner, selected_guard, selected_client, selected_store


def _receipt_ids() -> Callable[[], UUID]:
    value = 10

    def next_id() -> UUID:
        nonlocal value
        value += 1
        return UUID(int=value)

    return next_id


@pytest.mark.asyncio
async def test_commissioning_requires_exact_owner_paid_write_approval_before_any_effect() -> None:
    commissioner, guard, client, store = _commissioner()

    with pytest.raises(PermissionError, match="openai_speech_activation_owner_approval_required"):
        await commissioner.commission(
            cast(
                Any,
                _approval(allow_paid_openai_tts_probe=False),
            )
        )

    assert guard.calls == 0
    assert client.stt_calls == 0
    assert client.tts_calls == 0
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_requires_current_review_and_identity_before_client_factory() -> None:
    factories = 0
    guard = Guard(PermissionError(f"stale policy {PRIVATE_TEXT}"))
    store = Store()
    client = Client()
    commissioner = OpenAISpeechActivationCommissioner(
        policy_guard=guard,
        client_factory=lambda: _record_factory(client),
        evidence_store=store,
        clock=FixedClock(),
        commitment_root=ROOT,
        key_id=KEY_ID,
        receipt_id_factory=_receipt_ids(),
    )

    def _record_factory(selected: Client) -> Client:
        nonlocal factories
        factories += 1
        return selected

    with pytest.raises(PermissionError) as caught:
        await commissioner.commission(_approval())

    assert str(caught.value) == "openai_speech_activation_commissioning_unavailable"
    assert PRIVATE_TEXT not in str(caught.value)
    assert factories == 0
    assert client.stt_calls == 0
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_revalidates_current_policy_before_each_billable_call() -> None:
    guard = Guard(_snapshot(), PermissionError("revoked before stt"))
    commissioner, _guard, client, store = _commissioner(guard=guard)

    with pytest.raises(PermissionError, match="openai_speech_activation_commissioning_unavailable"):
        await commissioner.commission(_approval())

    assert client.calls == ["tts"]
    assert client.stt_calls == 0
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_rejects_policy_drift_after_provider_calls() -> None:
    guard = Guard(_snapshot(), _snapshot(), _snapshot(review_version=8))
    commissioner, _guard, client, store = _commissioner(guard=guard)

    with pytest.raises(PermissionError, match="openai_speech_activation_commissioning_unavailable"):
        await commissioner.commission(_approval())

    assert client.stt_calls == 1
    assert client.tts_calls == 1
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_requires_governance_receipts_before_signing() -> None:
    client = Client(
        tts=cast(
            Any,
            MissingGovernanceCapture("req_tts_live_probe", PRIVATE_TEXT.encode(), TTS_PCM),
        ),
        stt=cast(Any, MissingGovernanceCapture("req_stt_live_probe", PRIVATE_AUDIO, STT_BODY)),
    )
    commissioner, _guard, _client, store = _commissioner(client=client)

    with pytest.raises(PermissionError, match="openai_speech_activation_commissioning_unavailable"):
        await commissioner.commission(_approval())

    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_rejects_invalid_tts_pcm_before_signing() -> None:
    client = Client(tts=_capture("req_tts_live_probe", PRIVATE_TEXT.encode(), b"\x00"))
    commissioner, _guard, _client, store = _commissioner(client=client)

    with pytest.raises(PermissionError, match="openai_speech_activation_commissioning_unavailable"):
        await commissioner.commission(_approval())

    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_rejects_stt_transcript_or_usage_mismatch_before_signing() -> None:
    client = Client(
        stt=_capture(
            "req_stt_live_probe",
            PRIVATE_AUDIO,
            b'{"text":"wrong phrase","usage":{"seconds":999,"type":"duration"}}',
        )
    )
    commissioner, _guard, _client, store = _commissioner(client=client)

    with pytest.raises(PermissionError, match="openai_speech_activation_commissioning_unavailable"):
        await commissioner.commission(_approval())

    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_partial_stt_or_tts_failure_never_writes_evidence() -> None:
    for client in (
        Client(stt=RuntimeError(f"stt failed {PRIVATE_AUDIO!r}")),
        Client(tts=RuntimeError(f"tts failed {PRIVATE_TEXT}")),
    ):
        commissioner, _guard, selected_client, store = _commissioner(client=client)

        with pytest.raises(
            PermissionError,
            match="openai_speech_activation_commissioning_unavailable",
        ) as caught:
            await commissioner.commission(_approval())

        assert PRIVATE_TEXT not in str(caught.value)
        assert PRIVATE_AUDIO.decode("ascii") not in str(caught.value)
        assert selected_client.close_calls == 1
        assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_cancellation_is_not_collapsed_to_closed_error() -> None:
    commissioner, _guard, client, store = _commissioner(
        client=Client(stt=asyncio.CancelledError("owner cancelled"))
    )

    with pytest.raises(asyncio.CancelledError):
        await commissioner.commission(_approval())

    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_cancelled_probe_with_failing_close_preserves_cancellation() -> None:
    commissioner, _guard, client, store = _commissioner(
        client=Client(
            stt=asyncio.CancelledError("owner cancelled"),
            close_error=CleanupCloseError("close failed private cleanup"),
        )
    )

    with pytest.raises(asyncio.CancelledError) as caught:
        await commissioner.commission(_approval())

    notes = _exception_notes(caught.value)
    assert any("client cleanup failed: CleanupCloseError" in note for note in notes)
    assert all("private" not in note for note in notes)
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_provider_failure_with_failing_close_preserves_primary() -> None:
    commissioner, _guard, client, store = _commissioner(
        client=Client(
            stt=PrimaryProviderError("stt failed private audio"),
            close_error=CleanupCloseError("close failed private cleanup"),
        )
    )

    with pytest.raises(PermissionError) as caught:
        await commissioner.commission(_approval())

    assert str(caught.value) == "openai_speech_activation_commissioning_unavailable"
    context = caught.value.__context__
    assert isinstance(context, PrimaryProviderError)
    notes = _exception_notes(context)
    assert any("client cleanup failed: CleanupCloseError" in note for note in notes)
    assert all("private" not in note for note in notes)
    assert "private" not in str(caught.value)
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_provider_failure_with_cancelled_close_preserves_primary() -> None:
    primary = PrimaryProviderError("stt failed private audio")
    commissioner, _guard, client, store = _commissioner(
        client=Client(
            stt=primary,
            close_error=asyncio.CancelledError("close cancelled private cleanup"),
        )
    )

    with pytest.raises(PermissionError) as caught:
        await commissioner.commission(_approval())

    assert str(caught.value) == "openai_speech_activation_commissioning_unavailable"
    assert caught.value.__context__ is primary
    notes = _exception_notes(primary)
    assert any("client cleanup failed: CancelledError" in note for note in notes)
    assert all("private" not in note for note in notes)
    assert "private" not in str(caught.value)
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_cancelled_probe_with_cancelled_close_preserves_original() -> None:
    primary = asyncio.CancelledError("owner cancelled original")
    commissioner, _guard, client, store = _commissioner(
        client=Client(
            stt=primary,
            close_error=asyncio.CancelledError("close cancelled private cleanup"),
        )
    )

    with pytest.raises(asyncio.CancelledError) as caught:
        await commissioner.commission(_approval())

    assert caught.value is primary
    assert str(caught.value) == "owner cancelled original"
    notes = _exception_notes(caught.value)
    assert any("client cleanup failed: CancelledError" in note for note in notes)
    assert all("private" not in note for note in notes)
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_close_only_cancellation_fails_closed_without_private_detail() -> None:
    commissioner, _guard, client, store = _commissioner(
        client=Client(close_error=asyncio.CancelledError("close cancelled private cleanup"))
    )

    with pytest.raises(PermissionError) as caught:
        await commissioner.commission(_approval())

    assert str(caught.value) == "openai_speech_activation_commissioning_unavailable"
    assert "private" not in str(caught.value)
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_close_only_failure_fails_closed_without_evidence_commit() -> None:
    commissioner, _guard, client, store = _commissioner(
        client=Client(close_error=CleanupCloseError("close failed private cleanup"))
    )

    with pytest.raises(PermissionError) as caught:
        await commissioner.commission(_approval())

    assert str(caught.value) == "openai_speech_activation_commissioning_unavailable"
    assert isinstance(caught.value.__context__, CleanupCloseError)
    assert "private" not in str(caught.value)
    assert client.close_calls == 1
    assert store.pairs == []


@pytest.mark.asyncio
async def test_commissioning_signs_current_stt_and_tts_evidence_without_payload_leak() -> None:
    commissioner, guard, client, store = _commissioner()

    result = await commissioner.commission(_approval())

    assert guard.calls == 3
    assert client.stt_calls == 1
    assert client.tts_calls == 1
    assert client.calls == ["tts", "stt"]
    assert client.close_calls == 1
    assert len(store.pairs) == 1
    stt = parse_cloud_stt_activation_evidence(store.pairs[0][0])
    tts = parse_cloud_tts_activation_evidence(store.pairs[0][1])
    assert stt.provider_request_id == "req_stt_live_probe"
    assert tts.provider_request_id == "req_tts_live_probe"
    assert stt.schema_version == "tuntun.cloud-stt-activation-evidence.v1"
    assert tts.schema_version == "tuntun.cloud-tts-activation-evidence.v1"
    assert stt.issued_at == NOW
    assert tts.issued_at == NOW
    assert stt.expires_at == NOW + timedelta(hours=24)
    assert tts.expires_at == NOW + timedelta(hours=24)
    assert stt.request_capture_sha256_b64 == _sha(PRIVATE_AUDIO)
    assert tts.request_capture_sha256_b64 == _sha(PRIVATE_TEXT.encode())
    public = result.to_public_dict()
    assert public["status"] == "commissioned"
    assert public["provider_review_canonical_sha256"] == "b" * 64
    assert public["provider_review_source_sha256"] == "c" * 64
    assert public["provider_review_expires_at"] == "2026-09-10T09:00:00.000000Z"
    assert public["hard_limit_settings_commitment_sha256"] == "d" * 64
    assert public["hard_limit_dashboard_evidence_sha256"] == "e" * 64
    assert public["hard_limit_threshold_micros_usd"] == 100_000_000
    assert public["hard_limit_currency"] == "USD"
    assert public["hard_limit_interval"] == "provider_month"
    assert public["hard_limit_enforcement_status"] == "enforcing"
    assert public["runtime_credential_kind"] == "project_service_account"
    assert public["runtime_admin_key_present"] is False
    assert public["policy_commitment_sha256"] == result.policy.commitment_sha256()
    assert public["stt_provider_request_id"] == "req_stt_live_probe"
    assert public["tts_provider_request_id"] == "req_tts_live_probe"
    assert PRIVATE_TEXT not in repr(result)
    assert PRIVATE_TEXT not in str(public)
    assert PRIVATE_AUDIO.decode("ascii") not in str(public)


def test_provider_probe_capture_repr_redacts_request_and_response_bodies() -> None:
    capture = _capture("req_redaction", PRIVATE_TEXT.encode(), PRIVATE_AUDIO)

    rendered = repr(capture)

    assert "req_redaction" in rendered
    assert PRIVATE_TEXT not in rendered
    assert PRIVATE_AUDIO.decode("ascii") not in rendered
    assert "request_body" not in rendered
    assert "response_body" not in rendered


def _sha(value: bytes) -> str:
    return base64.b64encode(hashlib.sha256(value).digest()).decode("ascii")
