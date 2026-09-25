"""Pure owner projection of retained privacy observations."""

from datetime import datetime, timedelta
from uuid import UUID

from tuntun_core.api.operational_dtos import (
    PRIVACY_EFFECT_IDS,
    PrivacyEffectStatusView,
    PrivacyView,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckRequest,
)
from tuntun_core.services.privacy.observations import (
    PrivacyComponentObservation,
    PrivacyRuntimeObservation,
)
from tuntun_privacy_atomic import decode_word

_ABSENT_CODES = (
    "privacy_home_dispatch_not_installed",
    "privacy_camera_outcomes_not_installed",
    "privacy_room_media_not_installed",
    "privacy_private_ai_desktop_robot_not_installed",
    "privacy_remote_plugin_not_installed",
    "privacy_shared_display_not_installed",
)
_TICK_FAILURE_CODES = (
    "privacy_close_tick_unavailable",
    "privacy_close_return_unavailable",
    "privacy_close_post_cas_unavailable",
)


def _utc(value: datetime | None) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("owner_privacy_observation_time_invalid")
    return value


def project_owner_privacy(snapshot: PrivacyRuntimeObservation) -> PrivacyView:
    """Project only exact, healthy retained evidence; never sample a clock."""
    if type(snapshot) is not PrivacyRuntimeObservation:
        raise TypeError("owner_privacy_observation_invalid")
    authority = snapshot.authority
    if (
        type(authority) is not PrivacyAuthorityObservation
        or type(authority.process_epoch) is not UUID
        or type(authority.closed) is not bool
        or type(authority.generation) is not int
        or not 1 <= authority.generation <= 9_007_199_254_740_991
        or type(authority.raw_word) is not int
        or type(snapshot.revision) is not int
        or snapshot.revision < 1
        or snapshot.clock_healthy is not True
        or type(snapshot.origin) is not str
        or snapshot.origin not in ("initial_closed", "activation_close", "verified_owner_reopen")
        or authority.closed != (snapshot.origin != "verified_owner_reopen")
        or type(snapshot.components) is not tuple
        or len(snapshot.components) != len(ACK_NAMES)
    ):
        raise ValueError("owner_privacy_observation_invalid")
    closed, _, generation = decode_word(authority.raw_word)
    if closed is not authority.closed or generation != authority.generation:
        raise ValueError("owner_privacy_native_observation_invalid")
    if snapshot.closed_monotonic_ns is not None and (
        type(snapshot.closed_monotonic_ns) is not int or snapshot.closed_monotonic_ns < 0
    ):
        raise ValueError("owner_privacy_close_tick_invalid")
    if snapshot.tick_failure_code is not None and (
        type(snapshot.tick_failure_code) is not str
        or snapshot.tick_failure_code not in _TICK_FAILURE_CODES
    ):
        raise ValueError("owner_privacy_close_tick_invalid")
    if snapshot.origin != "activation_close" and (
        snapshot.closed_monotonic_ns is not None or snapshot.tick_failure_code is not None
    ):
        raise ValueError("owner_privacy_close_tick_invalid")
    if snapshot.closed_monotonic_ns is not None and snapshot.tick_failure_code is not None:
        raise ValueError("owner_privacy_close_tick_invalid")
    authority_at, observed_at = _utc(snapshot.authority_observed_at), _utc(snapshot.observed_at)
    if authority_at > observed_at:
        raise ValueError("owner_privacy_observation_time_invalid")
    valid_acks: list[bool] = []
    requests: list[datetime] = []
    acknowledgements: list[datetime] = []
    for name, component in zip(ACK_NAMES, snapshot.components, strict=True):
        if component is None:
            valid_acks.append(False)
            continue
        if type(component) is not PrivacyComponentObservation or not authority.closed:
            raise TypeError("owner_privacy_component_invalid")
        request = component.request
        if type(request) is not PrivacyComponentAckRequest:
            raise TypeError("owner_privacy_request_invalid")
        request.__post_init__()
        if request.component_code != name or request.authority_generation != generation:
            raise ValueError("owner_privacy_request_scope_invalid")
        requested_at = component.requested_at
        acknowledged_at = component.acknowledged_at
        if requested_at is not None:
            requested_at = _utc(requested_at)
            if not authority_at <= requested_at <= observed_at:
                raise ValueError("owner_privacy_request_time_invalid")
            requests.append(requested_at)
        if acknowledged_at is not None:
            acknowledged_at = _utc(acknowledged_at)
            if not authority_at <= acknowledged_at <= observed_at or (
                requested_at is not None and acknowledged_at < requested_at
            ):
                raise ValueError("owner_privacy_ack_time_invalid")
            acknowledgements.append(acknowledged_at)
        receipt = component.downstream_receipt_id
        if receipt is not None and type(receipt) is not UUID:
            raise TypeError("owner_privacy_receipt_invalid")
        valid_acks.append(
            requested_at is not None and acknowledged_at is not None and receipt is not None
        )
    if not authority.closed:
        return PrivacyView(
            state="inactive",
            local_authority_closed=False,
            edge_acknowledged=False,
            updated_at=observed_at,
        )
    missing = tuple(name for name, valid in zip(ACK_NAMES, valid_acks, strict=True) if not valid)
    stop_at = max(requests) if len(requests) == len(ACK_NAMES) else None
    ack_at = max(acknowledgements) if not missing else None
    suffix = "ack_incomplete" if missing else "acknowledged"
    codes = (f"privacy_{snapshot.origin}_{suffix}", *_ABSENT_CODES)
    effects = tuple(
        PrivacyEffectStatusView(
            effect_id=effect_id,
            privacy_generation=generation,
            state="acknowledged" if index == 0 and not missing else "unverified",
            authority_revoked_at=authority_at,
            stop_requested_at=stop_at if index == 0 else None,
            acknowledged_at=ack_at if index == 0 else None,
            controller="core",
            reason_code=code,
            safe_message_id=code,
        )
        for index, (effect_id, code) in enumerate(zip(PRIVACY_EFFECT_IDS, codes, strict=True))
    )
    return PrivacyView(
        state="degraded_local_blocked" if missing else "active",
        local_authority_closed=True,
        edge_acknowledged=valid_acks[0],
        missing_acknowledgements=missing,
        privacy_effects=effects,
        updated_at=observed_at,
    )
