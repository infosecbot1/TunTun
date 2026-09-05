from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AssuranceLevel, PolicyDecision, PolicyEffect
from tuntun_contracts.ports import TurnInput
from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch, TimerArguments
from tuntun_core.offline.actions import (
    MAX_OFFLINE_ACTION_PROPOSAL_EXPIRY_CACHE,
    MAX_OFFLINE_ACTION_PROPOSAL_TTL,
    OfflineActionRouter,
    OfflineGuestConsentChallengeService,
    OfflineLocalActionProvenance,
    OfflinePreemptivePrivacyService,
    OfflineQueryService,
    OfflineTimerDraftMapper,
    OfflineTimerTargetService,
    OfflineTurnActionContext,
    OfflineTurnRequestContextFactory,
    SqlLiveConsentChallengeSource,
    _duration_display,
    _mapping,
    _require_action_context,
    _require_confirmation_decision,
    _require_future_expiry,
    _require_match,
    _require_proposal_context,
    _require_registered_intent,
    _require_validated,
    _safe_current_subject_id,
    row_text,
    row_uuid,
)
from tuntun_core.services.personalized_turn_context import ActiveSessionContext
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 9, 5, 12, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


def _proposal_context(*, subject_id: UUID | None = None) -> ProposalContext:
    resolved = subject_id if subject_id is not None else uuid4()
    return ProposalContext(
        household_id=uuid4(),
        subject_id=resolved,
        actor_subject_id=resolved,
        session_id=uuid4(),
        turn_id=uuid4(),
    )


def _binding(context: ProposalContext) -> ActionBinding:
    return ActionBinding(
        household_id=context.household_id,
        proposal_id=uuid4(),
        turn_id=context.turn_id,
        idempotency_key=uuid4(),
        action_name="timer.cancel",
        resource_type="timer",
        resource_id=uuid4(),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="offline-defensive-v1",
            value_b64="AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=",
        ),
        policy_version="phase1-v1",
        session_id=context.session_id,
        subject_id=context.actor_subject_id,
    )


def test_offline_turn_auth_requires_exact_same_subject_scope() -> None:
    proposal = _proposal_context()
    context = OfflineTurnActionContext(proposal, _Clock(), NOW + timedelta(minutes=5))
    binding = _binding(proposal)

    auth = context.auth_for_binding(binding)

    assert auth.subject_id == proposal.actor_subject_id
    assert auth.assurance is AssuranceLevel.IDENTIFIED
    assert auth.consumed_at == NOW

    for field in ("household_id", "turn_id", "session_id", "subject_id"):
        with pytest.raises(PermissionError, match="action_binding_scope_mismatch"):
            context.auth_for_binding(binding.model_copy(update={field: uuid4()}))
    with pytest.raises(PermissionError, match="action_binding_scope_mismatch"):
        context.auth_for_binding(object())  # type: ignore[arg-type]


def test_offline_turn_auth_rejects_guest_and_split_actor_subject() -> None:
    proposal = _proposal_context().model_copy(update={"subject_id": None, "actor_subject_id": None})
    context = OfflineTurnActionContext(proposal, _Clock(), NOW + timedelta(minutes=5))
    with pytest.raises(PermissionError, match="action_binding_scope_mismatch"):
        context.auth_for_binding(_binding(proposal))

    subject = uuid4()
    split = proposal.model_copy(update={"subject_id": subject, "actor_subject_id": uuid4()})
    context = OfflineTurnActionContext(split, _Clock(), NOW + timedelta(minutes=5))
    with pytest.raises(PermissionError, match="action_binding_scope_mismatch"):
        context.auth_for_binding(_binding(split))


@pytest.mark.parametrize(
    ("kwargs", "message"),
    (
        ({"proposal_ttl": timedelta(0)}, "offline_action_proposal_ttl_invalid"),
        (
            {"proposal_ttl": MAX_OFFLINE_ACTION_PROPOSAL_TTL + timedelta(microseconds=1)},
            "offline_action_proposal_ttl_invalid",
        ),
        ({"max_cached_proposal_expiries": True}, "offline_action_proposal_expiry_cache_invalid"),
        ({"max_cached_proposal_expiries": 0}, "offline_action_proposal_expiry_cache_invalid"),
        (
            {"max_cached_proposal_expiries": MAX_OFFLINE_ACTION_PROPOSAL_EXPIRY_CACHE + 1},
            "offline_action_proposal_expiry_cache_invalid",
        ),
    ),
)
def test_turn_context_factory_rejects_unsafe_cache_and_expiry_bounds(
    kwargs: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        OfflineTurnRequestContextFactory(
            sessions=object(),  # type: ignore[arg-type]
            identity=object(),  # type: ignore[arg-type]
            clock=_Clock(),
            **kwargs,  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_turn_context_factory_rejects_invalid_turn_before_session_lookup() -> None:
    factory = OfflineTurnRequestContextFactory(
        sessions=object(),  # type: ignore[arg-type]
        identity=object(),  # type: ignore[arg-type]
        clock=_Clock(),
    )

    with pytest.raises(TypeError, match="turn must be an exact TurnInput"):
        await factory.build_for_turn(object())  # type: ignore[arg-type]


def test_turn_context_factory_prunes_and_bounds_process_local_expiry_cache() -> None:
    factory = OfflineTurnRequestContextFactory(
        sessions=object(),  # type: ignore[arg-type]
        identity=object(),  # type: ignore[arg-type]
        clock=_Clock(),
        max_cached_proposal_expiries=1,
    )
    retain = (uuid4(), uuid4(), uuid4())
    expired = (uuid4(), uuid4(), uuid4())
    current = (uuid4(), uuid4(), uuid4())
    factory._proposal_expiries = {  # noqa: SLF001
        expired: NOW,
        current: NOW + timedelta(minutes=1),
        retain: NOW,
    }

    factory._prune_expired_proposal_expiries(NOW, retain=retain)  # noqa: SLF001

    assert expired not in factory._proposal_expiries  # noqa: SLF001
    assert set(factory._proposal_expiries) == {current, retain}  # noqa: SLF001
    factory._trim_proposal_expiry_cache(retain=retain)  # noqa: SLF001
    assert set(factory._proposal_expiries) == {retain}  # noqa: SLF001

    factory._proposal_expiries = {retain: NOW, current: NOW}  # noqa: SLF001
    factory._trim_proposal_expiry_cache(retain=retain)  # noqa: SLF001
    assert len(factory._proposal_expiries) == 2  # noqa: SLF001


@pytest.mark.asyncio
async def test_turn_context_factory_rejects_invalid_session_and_challenge_shapes() -> None:
    household_id = uuid4()
    turn = TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4())

    class LeaseContext:
        def __init__(self, value: object) -> None:
            self.value = value

        async def __aenter__(self) -> object:
            return self.value

        async def __aexit__(self, *args: object) -> bool:
            return False

    class Lease:
        def __init__(self, value: object) -> None:
            self.value = value

        def active_context_lease(self, turn_id: UUID) -> LeaseContext:
            del turn_id
            return LeaseContext(self.value)

    class Identity:
        async def require_current_for_turn(self, turn_id: UUID) -> IdentityDecision:
            del turn_id
            return IdentityDecision(
                status=IdentityStatus.UNKNOWN,
                subject_id=None,
                reason_code="unknown",
                expires_at=NOW + timedelta(seconds=1),
            )

    for session in (
        object(),
        ActiveSessionContext(id=uuid4(), household_id=uuid4()),
    ):
        factory = OfflineTurnRequestContextFactory(
            sessions=Lease(session),  # type: ignore[arg-type]
            identity=Identity(),
            clock=_Clock(),
        )
        with pytest.raises(PermissionError, match="offline_action_context_scope_mismatch"):
            await factory.build_for_turn(turn)

    class Challenges:
        async def active_for_turn(
            self,
            supplied_turn: TurnInput,
            session: ActiveSessionContext,
        ) -> object:
            del supplied_turn, session
            return object()

    valid_session = ActiveSessionContext(id=uuid4(), household_id=household_id)
    factory = OfflineTurnRequestContextFactory(
        sessions=Lease(valid_session),  # type: ignore[arg-type]
        identity=Identity(),
        clock=_Clock(),
        consent_challenges=Challenges(),  # type: ignore[arg-type]
    )
    with pytest.raises(TypeError, match="offline_consent_challenge_invalid"):
        await factory.build_for_turn(turn)


class _Timers:
    def __init__(self, value: object) -> None:
        self.value = value
        self.calls: list[tuple[UUID, UUID | None]] = []

    async def status(self, household_id: UUID, subject_id: UUID | None) -> Any:
        self.calls.append((household_id, subject_id))
        return self.value


@pytest.mark.asyncio
async def test_offline_query_service_bounds_timer_status_shape() -> None:
    proposal = _proposal_context()
    context = SimpleNamespace(proposal_context=proposal)
    timer_id = uuid4()
    timers = _Timers((SimpleNamespace(timer_id=timer_id),))

    result = await OfflineQueryService(timers=timers).answer(
        OfflineMatch(intent="timer_status", confidence_micros=1_000_000),
        context,
    )

    assert result.resource_id == timer_id
    assert timers.calls == [(proposal.household_id, proposal.actor_subject_id)]

    bad_values: tuple[object, ...] = ([], (SimpleNamespace(timer_id="raw"),))
    for bad in bad_values:
        with pytest.raises(TypeError, match="offline_timer_status_invalid"):
            await OfflineQueryService(timers=_Timers(bad)).answer(
                OfflineMatch(intent="timer_status", confidence_micros=1_000_000),
                context,
            )


@pytest.mark.asyncio
async def test_offline_query_and_preemptive_services_reject_cross_partition_intents() -> None:
    context = SimpleNamespace(proposal_context=_proposal_context())
    query = OfflineQueryService()
    preemptive = OfflinePreemptivePrivacyService()

    assert (
        await query.answer(OfflineMatch(intent="time_now", confidence_micros=1_000_000), context)
    ).intent == "time_now"
    assert (
        await preemptive.execute(
            OfflineMatch(intent="privacy_on", confidence_micros=1_000_000), context
        )
    ).intent == "privacy_on"

    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        await query.answer(OfflineMatch(intent="privacy_on", confidence_micros=1_000_000), context)
    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        await preemptive.execute(
            OfflineMatch(intent="time_now", confidence_micros=1_000_000), context
        )


class _GuestConsents:
    def __init__(self, result: object = None, error: RuntimeError | None = None) -> None:
        self.result = result
        self.error = error
        self.calls: list[tuple[UUID, str, datetime]] = []

    async def accept_challenge(
        self,
        challenge_id: UUID,
        response: str,
        now: datetime,
    ) -> object:
        self.calls.append((challenge_id, response, now))
        if self.error is not None:
            raise self.error
        return self.result


def _challenge_context(
    purpose: str = "cloud_stt",
    challenge_id: UUID | None = None,
) -> tuple[UUID, SimpleNamespace]:
    resolved = challenge_id or uuid4()
    challenge = ConsentChallenge(
        purpose=purpose,  # type: ignore[arg-type]
        challenge_id=resolved,
        disclosure_version="phase1-v1",
    )
    return resolved, SimpleNamespace(consent_challenge=challenge)


@pytest.mark.asyncio
async def test_guest_consent_resolves_only_the_exact_live_challenge() -> None:
    challenge_id, context = _challenge_context()
    receipt_id = uuid4()
    guest_consents = _GuestConsents(SimpleNamespace(id=receipt_id))
    service = OfflineGuestConsentChallengeService(
        guest_consents=guest_consents,
        clock=_Clock(),
    )

    result = await service.resolve_exact_live_challenge(
        OfflineMatch(
            intent="cloud_stt_consent_yes",
            confidence_micros=1_000_000,
            challenge_id=challenge_id,
        ),
        context,
    )

    assert result.outcome == "accepted"
    assert result.receipt_id == receipt_id
    assert guest_consents.calls == [(challenge_id, "yes", NOW)]

    for bad_context in (
        SimpleNamespace(consent_challenge=None),
        _challenge_context(challenge_id=uuid4())[1],
        _challenge_context(purpose="cloud_tts", challenge_id=challenge_id)[1],
    ):
        with pytest.raises(PermissionError, match="active_guest_disclosure_challenge_required"):
            await service.resolve_exact_live_challenge(
                OfflineMatch(
                    intent="cloud_stt_consent_yes",
                    confidence_micros=1_000_000,
                    challenge_id=challenge_id,
                ),
                bad_context,
            )


@pytest.mark.asyncio
async def test_guest_consent_maps_exact_decline_and_rejects_bad_receipt() -> None:
    challenge_id, context = _challenge_context()
    declined = OfflineGuestConsentChallengeService(
        guest_consents=_GuestConsents(error=RuntimeError("guest_disclosure_declined")),
        clock=_Clock(),
    )
    result = await declined.resolve_exact_live_challenge(
        OfflineMatch(
            intent="cloud_stt_consent_no",
            confidence_micros=1_000_000,
            challenge_id=challenge_id,
        ),
        context,
    )
    assert result.outcome == "declined"

    failed_yes = OfflineGuestConsentChallengeService(
        guest_consents=_GuestConsents(error=RuntimeError("storage_failed")),
        clock=_Clock(),
    )
    with pytest.raises(RuntimeError, match="storage_failed"):
        await failed_yes.resolve_exact_live_challenge(
            OfflineMatch(
                intent="cloud_stt_consent_yes",
                confidence_micros=1_000_000,
                challenge_id=challenge_id,
            ),
            context,
        )

    invalid = OfflineGuestConsentChallengeService(
        guest_consents=_GuestConsents(SimpleNamespace(id=str(uuid4()))),
        clock=_Clock(),
    )
    with pytest.raises(TypeError, match="offline_consent_receipt_invalid"):
        await invalid.resolve_exact_live_challenge(
            OfflineMatch(
                intent="cloud_stt_consent_yes",
                confidence_micros=1_000_000,
                challenge_id=challenge_id,
            ),
            context,
        )

    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        await invalid.resolve_exact_live_challenge(
            OfflineMatch(intent="no_match", confidence_micros=0),
            context,
        )


@pytest.mark.asyncio
async def test_timer_target_requires_exactly_one_typed_active_timer() -> None:
    proposal = _proposal_context()
    context = SimpleNamespace(proposal_context=proposal)
    timer_id = uuid4()

    service = OfflineTimerTargetService(_Timers((SimpleNamespace(timer_id=timer_id),)))
    assert await service.require_active_timer_id(context) == timer_id

    with pytest.raises(TypeError, match="offline_timer_service_required"):
        OfflineTimerTargetService(object())  # type: ignore[arg-type]
    for value, error in (
        ([], TypeError),
        ((), PermissionError),
        ((object(), object()), PermissionError),
        ((SimpleNamespace(timer_id="raw"),), TypeError),
    ):
        with pytest.raises(error):
            await OfflineTimerTargetService(_Timers(value)).require_active_timer_id(context)


class _Rows:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.rows = rows

    def fetchall(self) -> tuple[object, ...]:
        return self.rows


class _Transaction:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.rows = rows

    def exec_driver_sql(self, statement: str, parameters: tuple[object, ...]) -> _Rows:
        assert "LIMIT 2" in statement
        assert len(parameters) == 4
        return _Rows(self.rows)


class _ReadUow:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.transaction = _Transaction(rows)
        self.rolled_back = False

    async def run_sync(self, fn: Callable[[_Transaction], object]) -> object:
        return fn(self.transaction)

    async def rollback(self) -> None:
        self.rolled_back = True


class _ReadContext:
    def __init__(self, uow: _ReadUow) -> None:
        self.uow = uow

    async def __aenter__(self) -> _ReadUow:
        return self.uow

    async def __aexit__(self, *args: object) -> bool:
        return False


class _ReadFactory:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.uow = _ReadUow(rows)

    def __call__(self) -> AbstractAsyncContextManager[_ReadUow]:
        return _ReadContext(self.uow)


def _challenge_row(**updates: object) -> SimpleNamespace:
    values: dict[str, object] = {
        "id": str(uuid4()),
        "purpose": "cloud_stt",
        "disclosure_version": "phase1-v1",
        "issued_at": utc_storage(NOW - timedelta(seconds=1)),
        "expires_at": utc_storage(NOW + timedelta(minutes=1)),
    }
    values.update(updates)
    return SimpleNamespace(_mapping=values)


@pytest.mark.asyncio
async def test_sql_challenge_source_rejects_scope_empty_and_corrupt_rows() -> None:
    household_id = uuid4()
    turn = TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4())
    session = ActiveSessionContext(id=uuid4(), household_id=household_id)

    empty_factory = _ReadFactory(())
    assert (
        await SqlLiveConsentChallengeSource(empty_factory, _Clock()).active_for_turn(turn, session)
        is None
    )
    assert empty_factory.uow.rolled_back is True

    bad_turn: Any = object()
    with pytest.raises(TypeError, match="offline_consent_challenge_scope_invalid"):
        await SqlLiveConsentChallengeSource(empty_factory, _Clock()).active_for_turn(
            bad_turn, session
        )
    with pytest.raises(PermissionError, match="offline_consent_challenge_scope_mismatch"):
        await SqlLiveConsentChallengeSource(empty_factory, _Clock()).active_for_turn(
            turn,
            ActiveSessionContext(id=uuid4(), household_id=uuid4()),
        )

    corruptions = (
        (_challenge_row(purpose="face"), "offline_consent_challenge_invalid"),
        (
            _challenge_row(issued_at=utc_storage(NOW + timedelta(seconds=1))),
            "offline_consent_challenge_invalid",
        ),
        (
            _challenge_row(expires_at=utc_storage(NOW)),
            "offline_consent_challenge_invalid",
        ),
        (SimpleNamespace(no_mapping={}), "offline_consent_challenge_row_invalid"),
    )
    for row, message in corruptions:
        with pytest.raises((PermissionError, ValueError), match=message):
            await SqlLiveConsentChallengeSource(_ReadFactory((row,)), _Clock()).active_for_turn(
                turn, session
            )


class _Commitments:
    def commit_private(self, purpose: str, payload: bytes) -> Commitment:
        assert purpose == "action.parameters"
        assert payload
        return Commitment(
            algorithm="HMAC-SHA-256",
            key_id="offline-defensive-v1",
            value_b64="AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=",
        )


@pytest.mark.asyncio
async def test_timer_mapper_rejects_missing_payload_target_and_unknown_intent() -> None:
    context = SimpleNamespace(
        proposal_context=_proposal_context(),
        action_proposal_expires_at=NOW + timedelta(minutes=5),
    )
    mapper = OfflineTimerDraftMapper(commitments=_Commitments(), clock=_Clock())

    forged_create = OfflineMatch(
        intent="timer_create",
        confidence_micros=1_000_000,
        timer=TimerArguments(duration_seconds=60),
    ).model_copy(update={"timer": None})
    with pytest.raises(PermissionError, match="offline_timer_payload_required"):
        await mapper.map(forged_create, context)
    with pytest.raises(RuntimeError, match="offline_timer_target_required"):
        await mapper.map(OfflineMatch(intent="timer_cancel", confidence_micros=1_000_000), context)
    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        await mapper.map(OfflineMatch(intent="time_now", confidence_micros=1_000_000), context)

    with pytest.raises(ValueError, match="offline_action_proposal_ttl_invalid"):
        OfflineTimerDraftMapper(
            commitments=_Commitments(),
            clock=_Clock(),
            proposal_ttl=timedelta(0),
        )

    class BadTarget:
        async def require_active_timer_id(self, supplied_context: object) -> str:
            del supplied_context
            return "raw-id"

    with pytest.raises(TypeError, match="offline_timer_target_invalid"):
        await OfflineTimerDraftMapper(
            commitments=_Commitments(),
            clock=_Clock(),
            timer_targets=BadTarget(),  # type: ignore[arg-type]
        ).map(OfflineMatch(intent="timer_cancel", confidence_micros=1_000_000), context)

    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        mapper.display(object())


@pytest.mark.asyncio
async def test_router_rejects_no_match_and_routes_consent_without_mutation() -> None:
    class Consents:
        async def resolve_exact_live_challenge(
            self,
            match: OfflineMatch,
            context: object,
        ) -> object:
            del context
            return match.intent

    router = OfflineActionRouter(
        proposals=object(),  # type: ignore[arg-type]
        draft_mapper=object(),  # type: ignore[arg-type]
        executor=object(),  # type: ignore[arg-type]
        policy=object(),  # type: ignore[arg-type]
        policy_requests=object(),  # type: ignore[arg-type]
        confirmation=object(),  # type: ignore[arg-type]
        queries=object(),  # type: ignore[arg-type]
        preemptive=object(),  # type: ignore[arg-type]
        consents=Consents(),
        local_provenance=object(),  # type: ignore[arg-type]
    )

    with pytest.raises(PermissionError, match="offline_no_match_not_executable"):
        await router.execute(OfflineMatch(intent="no_match", confidence_micros=0), object())

    challenge_id = uuid4()
    assert (
        await router.execute(
            OfflineMatch(
                intent="cloud_stt_consent_yes",
                confidence_micros=1_000_000,
                challenge_id=challenge_id,
            ),
            object(),
        )
        == "cloud_stt_consent_yes"
    )


@pytest.mark.parametrize(
    ("seconds", "display"),
    (
        (3_600, "1 hour"),
        (7_200, "2 hours"),
        (60, "1 minute"),
        (120, "2 minutes"),
        (1, "1 second"),
        (2, "2 seconds"),
    ),
)
def test_duration_display_has_stable_singular_and_plural_units(
    seconds: int,
    display: str,
) -> None:
    assert _duration_display(seconds) == display


def test_offline_validation_helpers_fail_closed_on_malformed_values() -> None:
    proposal = _proposal_context()
    context = SimpleNamespace(proposal_context=proposal)
    assert _require_proposal_context(context) is proposal
    assert _require_registered_intent(SimpleNamespace(intent="stop")) == "stop"
    match = OfflineMatch(intent="stop", confidence_micros=1_000_000)
    assert _require_match(match) is match

    with pytest.raises(TypeError, match="offline_match_required"):
        _require_match(SimpleNamespace(intent="stop"))
    with pytest.raises(TypeError, match="offline_action_context_required"):
        _require_proposal_context(SimpleNamespace(proposal_context={}))
    with pytest.raises(TypeError, match="offline_action_context_required"):
        _require_action_context(SimpleNamespace(proposal_context=proposal))
    for value in (None, 1, "stop", SimpleNamespace(intent="privacy_off")):
        with pytest.raises(PermissionError, match="unregistered_offline_intent"):
            _require_registered_intent(value)


def test_expiry_and_identity_helpers_require_current_exact_utc_evidence() -> None:
    assert _require_future_expiry(NOW + timedelta(minutes=1), observed_at=NOW) == NOW + timedelta(
        minutes=1
    )
    for expiry, observed, error in (
        (object(), NOW, TypeError),
        (NOW.replace(tzinfo=None), NOW, TypeError),
        (NOW, NOW.replace(tzinfo=None), TypeError),
        (NOW, NOW, PermissionError),
        (NOW + MAX_OFFLINE_ACTION_PROPOSAL_TTL + timedelta(microseconds=1), NOW, PermissionError),
        (NOW.astimezone(timezone(timedelta(hours=1))), NOW, TypeError),
    ):
        with pytest.raises(error):
            _require_future_expiry(expiry, observed_at=observed)

    subject_id = uuid4()
    verified = IdentityDecision(
        status=IdentityStatus.VERIFIED,
        subject_id=subject_id,
        reason_code="matched",
        expires_at=NOW + timedelta(seconds=1),
    )
    assert _safe_current_subject_id(verified, NOW) == subject_id
    assert _safe_current_subject_id(object(), NOW) is None
    assert (
        _safe_current_subject_id(
            IdentityDecision(
                status=IdentityStatus.UNKNOWN,
                subject_id=None,
                reason_code="unknown",
                expires_at=NOW + timedelta(seconds=1),
            ),
            NOW,
        )
        is None
    )
    assert _safe_current_subject_id(verified.model_copy(update={"expires_at": NOW}), NOW) is None
    assert _safe_current_subject_id(verified.model_copy(update={"subject_id": "raw"}), NOW) is None


def test_persisted_row_and_downstream_result_helpers_reject_corruption() -> None:
    identifier = uuid4()
    row = {"id": str(identifier), "text": "ok"}
    assert row_uuid(row, "id") == identifier
    assert row_text(row, "text", maximum=2) == "ok"
    assert _mapping(SimpleNamespace(_mapping=row)) == row

    for bad in (None, "", "toolong"):
        with pytest.raises(ValueError, match="offline_consent_challenge_row_invalid"):
            row_text({"value": bad}, "value", maximum=2)
    for bad in ("not-a-uuid", str(identifier).upper()):
        with pytest.raises(ValueError, match="offline_consent_challenge_row_invalid"):
            row_uuid({"id": bad}, "id")
    with pytest.raises(ValueError, match="offline_consent_challenge_row_invalid"):
        _mapping(object())
    with pytest.raises(TypeError, match="offline_action_proposal_invalid"):
        _require_validated(SimpleNamespace(validated=object()))
    with pytest.raises(TypeError, match="offline_action_policy_decision_invalid"):
        _require_confirmation_decision(object())
    for decision in (
        PolicyDecision(
            effect=PolicyEffect.ALLOW,
            reason_code="allowed",
            policy_version="phase1-v1",
            required_assurance=None,
            expires_at=NOW + timedelta(seconds=60),
        ),
        PolicyDecision(
            effect=PolicyEffect.STEP_UP,
            reason_code="insufficient_assurance",
            policy_version="phase1-v1",
            required_assurance=AssuranceLevel.PIN_VERIFIED,
            expires_at=NOW + timedelta(seconds=60),
        ),
    ):
        with pytest.raises(PermissionError, match="offline_confirmation_policy_mismatch"):
            _require_confirmation_decision(decision)


@dataclass(slots=True)
class _ProvenanceUow:
    commit_method: Callable[[], Any] | None

    @property
    def commit(self) -> object:
        return self.commit_method


class _ProvenanceContext:
    def __init__(self, uow: object) -> None:
        self.uow = uow

    async def __aenter__(self) -> object:
        return self.uow

    async def __aexit__(self, *args: object) -> bool:
        return False


class _Sources:
    def __init__(self, replacement: UUID | None = None) -> None:
        self.replacement = replacement

    async def ensure_in_uow(
        self,
        uow: object,
        context: ProposalContext,
        *,
        origin: str,
        receipt_id: UUID,
    ) -> UUID:
        del uow, context
        assert origin == "local"
        return self.replacement or receipt_id


class _NoopProvenance:
    def attach_local(self, *args: object, **kwargs: object) -> object:
        raise AssertionError((args, kwargs))


@pytest.mark.asyncio
async def test_local_provenance_rejects_bad_context_receipt_and_uow() -> None:
    async def commit() -> None:
        return None

    context = _proposal_context()
    draft = SimpleNamespace()
    service = OfflineLocalActionProvenance(
        uow_factory=lambda: _ProvenanceContext(_ProvenanceUow(commit)),
        source_receipts=_Sources(),
        provenance=_NoopProvenance(),
    )
    with pytest.raises(TypeError, match="offline_local_provenance_context_required"):
        await service.attach(draft, object())  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="typed action proposal draft required"):
        await service.attach(draft, context)

    mapper = OfflineTimerDraftMapper(commitments=_Commitments(), clock=_Clock())
    action_context = SimpleNamespace(
        proposal_context=context,
        action_proposal_expires_at=NOW + timedelta(minutes=5),
    )
    typed_draft = await mapper.map(
        OfflineMatch(
            intent="timer_create",
            confidence_micros=1_000_000,
            timer=TimerArguments(duration_seconds=60),
        ),
        action_context,
    )
    mismatch = OfflineLocalActionProvenance(
        uow_factory=lambda: _ProvenanceContext(_ProvenanceUow(commit)),
        source_receipts=_Sources(uuid4()),
        provenance=_NoopProvenance(),
    )
    with pytest.raises(PermissionError, match="local_action_source_receipt_invalid"):
        await mismatch.attach(typed_draft, context)

    no_commit = OfflineLocalActionProvenance(
        uow_factory=lambda: _ProvenanceContext(SimpleNamespace(commit=None)),
        source_receipts=_Sources(),
        provenance=_NoopProvenance(),
    )
    with pytest.raises(TypeError, match="offline_local_provenance_uow_invalid"):
        await no_commit.attach(typed_draft, context)
