from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol

from tuntun_core.services.audit.ledger import MAX_AUDIT_ORDINAL

AuditRetentionStatus = Literal["available", "degraded"]
AuditChainStatus = Literal["healthy", "degraded", "unhealthy"]

DEFAULT_AUDIT_WINDOW_DAYS = 180
_MAX_AUDIT_ROWS = 500
_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_LEGACY_PSEUDONYM_RE = re.compile(r"^(?P<kind>actor|resource)_pseudo_[0-9]{2}$")
_PSEUDONYM_RE = re.compile(r"^(?P<kind>actor|resource):pseudonym:v1:(?P<token>[A-Za-z0-9+/]{43}=)$")
_UUID_TEXT_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_RETENTION_CLASSES = frozenset(
    {
        "audit_integrity",
        "budget",
        "data_lifecycle",
        "lifecycle_tombstone",
        "privacy_receipt",
        "provider_usage",
        "retention_action",
        "security_event",
    }
)
_ACTION_CODES = frozenset(
    (
        "action.source",
        "auth.local_presence",
        "identity",
        "privacy.post_response.reconciled",
        "privacy.post_response.request_recorded",
        "profile.export",
        "provider.response.receipt.created",
        "timer",
        "unknown",
    )
)
_OUTCOMES = frozenset(
    (
        "active",
        "allow",
        "ambiguous",
        "completed",
        "degraded_local_blocked",
        "deny",
        "executed",
        "prepared",
        "recorded",
        "sent",
        "staged",
        "succeeded",
        "unknown",
    )
)
_REASON_CODES = frozenset(
    (
        "action",
        "action.source",
        "auth.local_presence",
        "adult_local_presence_required",
        "exact_action_source",
        "identity",
        "interactive_local_console_required",
        "ok",
        "privacy_post_response:queued_job",
        "privacy_post_response:global_sweep_required",
        "privacy_post_response:startup_global_sweep",
        "local_presence_subject_binding_required",
        "timer",
        "unknown",
        "validated_assistant_turn",
    )
)
_SERVICE_ACTOR_PSEUDONYMS = frozenset(
    (
        "actor:guest",
        "actor:system:identity",
        "authenticated-subject",
        "privacy-shield",
        "provider-output",
        "system",
    )
)
_ASSURANCES = frozenset(("system_verified",))
_POLICY_VERSIONS = frozenset(("phase1-policy-v1",))
_CONFIG_VERSIONS = frozenset(("phase1-config-v1",))
_CHAIN_FAILURE_REASONS = frozenset(("ordinal_gap", "reader_unavailable", "chain_health_invalid"))
_VERIFIER_VERSIONS = frozenset(("audit-verifier-v1", "audit-retention-view-v1"))
_CHAIN_FAILURE_VIEW_REASON = frozenset(("audit_chain_unhealthy",))
_INTERNAL_VIEW_REASONS = frozenset(
    (
        "audit_retention_unavailable",
        "audit_retention_record_invalid",
        "audit_retention_record_sanitized",
        "audit_chain_invalid",
        "audit_chain_unhealthy",
    )
)
_ACTION_PROJECTIONS: tuple[tuple[str, str], ...] = (
    ("action.source.", "action.source"),
    ("auth.local_presence.", "auth.local_presence"),
    ("consent.", "identity"),
    ("guest.consent.", "identity"),
    ("identity.", "identity"),
    ("profile.", "identity"),
    ("timer.", "timer"),
)
_REASON_PROJECTIONS: tuple[tuple[str, str], ...] = (
    ("external_claim_", "action"),
    ("local_presence_", "auth.local_presence"),
    ("confirmed_timer_", "timer"),
    ("timer_", "timer"),
    ("fixed_prompt_", "timer"),
)
_ACTION_PROPOSAL_REASON_SUFFIX = "_action_proposal_staged"
_UNKNOWN_ACTION = "unknown"
_UNKNOWN_OUTCOME = "unknown"
_UNKNOWN_REASON = "unknown"
_UNKNOWN_ACTOR = "actor:unknown"
_UNKNOWN_RESOURCE = "resource:unknown"


class Clock(Protocol):
    def now(self) -> datetime: ...


class AuditRetentionReader(Protocol):
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult: ...


@dataclass(frozen=True, slots=True)
class AuditRetentionViewQuery:
    start_at: datetime | None = None
    end_at: datetime | None = None
    after_ordinal: int | None = None
    limit: int = 50
    retention_classes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= _MAX_AUDIT_ROWS:
            raise ValueError("audit retention page size out of bounds")
        if self.after_ordinal is not None and (
            type(self.after_ordinal) is not int
            or self.after_ordinal < 1
            or self.after_ordinal > MAX_AUDIT_ORDINAL
        ):
            raise TypeError("audit retention cursor must be a positive integer")
        if self.start_at is not None:
            _require_aware_time(self.start_at, "audit retention start")
        if self.end_at is not None:
            _require_aware_time(self.end_at, "audit retention end")
        if self.start_at is not None and self.end_at is not None:
            if self.start_at > self.end_at:
                raise ValueError("audit retention window invalid")
            if self.end_at - self.start_at > timedelta(days=DEFAULT_AUDIT_WINDOW_DAYS):
                raise ValueError("audit retention window exceeds default bound")
        if type(self.retention_classes) is not tuple or any(
            type(value) is not str for value in self.retention_classes
        ):
            raise TypeError("audit retention classes must be an exact tuple of strings")
        invalid_classes = [
            value for value in self.retention_classes if value not in _RETENTION_CLASSES
        ]
        if invalid_classes:
            raise ValueError("audit retention class is invalid")


@dataclass(frozen=True, slots=True)
class AuditChainHealth:
    status: AuditChainStatus
    failure_reason: str | None
    verified_through_ordinal: int
    evidence_at: datetime
    verifier_version: str


@dataclass(frozen=True, slots=True)
class AuditRetentionRecord:
    ordinal: int
    occurred_at: datetime
    action_code: str
    outcome: str
    reason_code: str
    actor_pseudonym: str
    resource_pseudonym: str
    assurance: str
    policy_version: str
    config_version: str
    retention_class: str


@dataclass(frozen=True, slots=True)
class AuditRetentionResult:
    records: tuple[AuditRetentionRecord, ...]
    chain_health: AuditChainHealth


@dataclass(frozen=True, slots=True)
class AuditRetentionView:
    schema_version: Literal["tuntun.audit-retention-view.v1"]
    generated_at: datetime
    status: AuditRetentionStatus
    start_at: datetime
    end_at: datetime
    default_window_days: int
    after_ordinal: int | None
    limit: int
    chain_health: AuditChainHealth
    records: tuple[AuditRetentionRecord, ...]
    reason_codes: tuple[str, ...]


class AuditRetentionViewService:
    def __init__(self, *, reader: AuditRetentionReader, clock: Clock) -> None:
        self._reader = reader
        self._clock = clock

    async def view(self, query: AuditRetentionViewQuery | None = None) -> AuditRetentionView:
        now = _require_aware_time(self._clock.now(), "audit retention clock")
        bounded_query = _resolve_query(query or AuditRetentionViewQuery(), now)
        try:
            result = await self._reader.list_records(bounded_query)
        except Exception:
            return _degraded(
                bounded_query,
                now,
                _chain(now, "degraded", "reader_unavailable"),
                ("audit_retention_unavailable",),
            )
        if type(result) is not AuditRetentionResult or not _chain_is_content_safe(
            result.chain_health,
            now,
        ):
            return _degraded(
                bounded_query,
                now,
                _chain(now, "degraded", "chain_health_invalid"),
                ("audit_chain_invalid",),
            )
        records = result.records
        if (
            type(records) is not tuple
            or len(records) > bounded_query.limit
            or not _records_fit_query_and_chain(records, bounded_query, result.chain_health)
        ):
            return _degraded(
                bounded_query,
                now,
                result.chain_health,
                ("audit_retention_record_invalid",),
            )
        projected_records: list[AuditRetentionRecord] = []
        sanitized = False
        for record in records:
            projected = _project_record(record)
            if projected is None:
                return _degraded(
                    bounded_query,
                    now,
                    result.chain_health,
                    ("audit_retention_record_invalid",),
                )
            projected_record, record_sanitized = projected
            projected_records.append(projected_record)
            sanitized = sanitized or record_sanitized
        chain_reason = _chain_reason(result.chain_health)
        reason_codes = []
        if chain_reason is not None:
            reason_codes.append(chain_reason)
        if sanitized:
            reason_codes.append("audit_retention_record_sanitized")
        return AuditRetentionView(
            schema_version="tuntun.audit-retention-view.v1",
            generated_at=now,
            status="degraded" if reason_codes else "available",
            start_at=_require_resolved_time(bounded_query.start_at),
            end_at=_require_resolved_time(bounded_query.end_at),
            default_window_days=DEFAULT_AUDIT_WINDOW_DAYS,
            after_ordinal=bounded_query.after_ordinal,
            limit=bounded_query.limit,
            chain_health=result.chain_health,
            records=tuple(projected_records),
            reason_codes=tuple(reason_codes),
        )


def _resolve_query(
    query: AuditRetentionViewQuery,
    now: datetime,
) -> AuditRetentionViewQuery:
    end_at = query.end_at or now
    start_at = query.start_at or end_at - timedelta(days=DEFAULT_AUDIT_WINDOW_DAYS)
    return AuditRetentionViewQuery(
        start_at=start_at,
        end_at=end_at,
        after_ordinal=query.after_ordinal,
        limit=query.limit,
        retention_classes=query.retention_classes,
    )


def _degraded(
    query: AuditRetentionViewQuery,
    now: datetime,
    chain_health: AuditChainHealth,
    reason_codes: tuple[str, ...],
) -> AuditRetentionView:
    return AuditRetentionView(
        schema_version="tuntun.audit-retention-view.v1",
        generated_at=now,
        status="degraded",
        start_at=_require_resolved_time(query.start_at),
        end_at=_require_resolved_time(query.end_at),
        default_window_days=DEFAULT_AUDIT_WINDOW_DAYS,
        after_ordinal=query.after_ordinal,
        limit=query.limit,
        chain_health=chain_health,
        records=(),
        reason_codes=reason_codes,
    )


def _project_record(
    record: AuditRetentionRecord,
) -> tuple[AuditRetentionRecord, bool] | None:
    if type(record) is not AuditRetentionRecord:
        return None
    if type(record.ordinal) is not int or not 1 <= record.ordinal <= MAX_AUDIT_ORDINAL:
        return None
    try:
        occurred_at = _require_aware_time(record.occurred_at, "audit retention occurred_at")
    except TypeError:
        return None
    if (
        type(record.action_code) is not str
        or type(record.outcome) is not str
        or type(record.reason_code) is not str
        or type(record.actor_pseudonym) is not str
        or type(record.resource_pseudonym) is not str
        or type(record.assurance) is not str
        or type(record.policy_version) is not str
        or type(record.config_version) is not str
        or type(record.retention_class) is not str
        or record.assurance not in _ASSURANCES
        or record.policy_version not in _POLICY_VERSIONS
        or record.config_version not in _CONFIG_VERSIONS
        or record.retention_class not in _RETENTION_CLASSES
    ):
        return None
    action_code = _project_action_code(record.action_code)
    outcome = record.outcome if record.outcome in _OUTCOMES else _UNKNOWN_OUTCOME
    reason_code = _project_reason_code(record.reason_code)
    actor_pseudonym = _project_pseudonym(record.actor_pseudonym, "actor")
    resource_pseudonym = _project_pseudonym(record.resource_pseudonym, "resource")
    if actor_pseudonym is None or resource_pseudonym is None:
        return None
    projected = AuditRetentionRecord(
        ordinal=record.ordinal,
        occurred_at=occurred_at,
        action_code=action_code,
        outcome=outcome,
        reason_code=reason_code,
        actor_pseudonym=actor_pseudonym,
        resource_pseudonym=resource_pseudonym,
        assurance=record.assurance,
        policy_version=record.policy_version,
        config_version=record.config_version,
        retention_class=record.retention_class,
    )
    return projected, projected != record


def _project_action_code(value: str) -> str:
    if value in _ACTION_CODES:
        return value
    for prefix, projection in _ACTION_PROJECTIONS:
        if value.startswith(prefix):
            return projection
    return _UNKNOWN_ACTION


def _project_reason_code(value: str) -> str:
    if value in _REASON_CODES:
        return value
    if value.endswith(_ACTION_PROPOSAL_REASON_SUFFIX):
        return "action"
    for prefix, projection in _REASON_PROJECTIONS:
        if value.startswith(prefix):
            return projection
    return _UNKNOWN_REASON


def _project_pseudonym(value: str, kind: Literal["actor", "resource"]) -> str | None:
    if _is_safe_pseudonym(value, kind):
        return value
    if kind == "actor":
        return _UNKNOWN_ACTOR
    return _UNKNOWN_RESOURCE


def _chain_is_content_safe(chain_health: AuditChainHealth, now: datetime) -> bool:
    if type(chain_health) is not AuditChainHealth:
        return False
    if type(chain_health.status) is not str:
        return False
    if chain_health.status not in {"healthy", "degraded", "unhealthy"}:
        return False
    if chain_health.failure_reason is not None and type(chain_health.failure_reason) is not str:
        return False
    if (
        chain_health.failure_reason is not None
        and chain_health.failure_reason not in _CHAIN_FAILURE_REASONS
    ):
        return False
    if chain_health.status == "healthy" and chain_health.failure_reason is not None:
        return False
    if chain_health.status != "healthy" and chain_health.failure_reason is None:
        return False
    if type(chain_health.verified_through_ordinal) is not int:
        return False
    if not 0 <= chain_health.verified_through_ordinal <= MAX_AUDIT_ORDINAL:
        return False
    try:
        evidence_at = _require_aware_time(chain_health.evidence_at, "audit chain evidence")
    except TypeError:
        return False
    if evidence_at > now:
        return False
    if type(chain_health.verifier_version) is not str:
        return False
    return chain_health.verifier_version in _VERIFIER_VERSIONS


def _records_fit_query_and_chain(
    records: tuple[AuditRetentionRecord, ...],
    query: AuditRetentionViewQuery,
    chain_health: AuditChainHealth,
) -> bool:
    filtered = bool(query.retention_classes)
    if (
        query.after_ordinal is not None
        and query.after_ordinal > chain_health.verified_through_ordinal
    ):
        return False
    if any(type(record) is not AuditRetentionRecord for record in records):
        return False
    if any(
        type(record.ordinal) is not int or not 1 <= record.ordinal <= MAX_AUDIT_ORDINAL
        for record in records
    ):
        return False
    if any(type(record.retention_class) is not str for record in records):
        return False
    ordinals = tuple(record.ordinal for record in records)
    if ordinals != tuple(sorted(ordinals)) or len(set(ordinals)) != len(ordinals):
        return False
    if not filtered and any(
        right.ordinal != left.ordinal + 1 for left, right in zip(records, records[1:], strict=False)
    ):
        return False
    if query.after_ordinal is not None:
        if any(record.ordinal <= query.after_ordinal for record in records):
            return False
        if records and not filtered and records[0].ordinal != query.after_ordinal + 1:
            return False
    if any(record.ordinal > chain_health.verified_through_ordinal for record in records):
        return False
    if filtered and any(
        record.retention_class not in query.retention_classes for record in records
    ):
        return False
    start_at = _require_resolved_time(query.start_at)
    end_at = _require_resolved_time(query.end_at)
    for record in records:
        try:
            occurred_at = _require_aware_time(record.occurred_at, "audit retention occurred_at")
        except TypeError:
            return False
        if not start_at <= occurred_at <= end_at:
            return False
    return True


def _chain_reason(chain_health: AuditChainHealth) -> str | None:
    if chain_health.status == "healthy":
        return None
    return "audit_chain_unhealthy"


def _chain(
    now: datetime,
    status: AuditChainStatus,
    failure_reason: str,
) -> AuditChainHealth:
    return AuditChainHealth(
        status=status,
        failure_reason=failure_reason,
        verified_through_ordinal=0,
        evidence_at=now,
        verifier_version="audit-retention-view-v1",
    )


def _require_resolved_time(value: datetime | None) -> datetime:
    if value is None:
        raise RuntimeError("audit retention query was not resolved")
    return value


def _require_aware_time(value: datetime, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(f"{label} must be timezone-aware")
    return value


def _is_safe_label(value: object) -> bool:
    if type(value) is not str or _LABEL_RE.fullmatch(value) is None:
        return False
    return (
        value in _ACTION_CODES
        or value in _OUTCOMES
        or value in _REASON_CODES
        or value in _ASSURANCES
        or value in _POLICY_VERSIONS
        or value in _CONFIG_VERSIONS
        or value in _CHAIN_FAILURE_REASONS
        or value in _VERIFIER_VERSIONS
        or value in _SERVICE_ACTOR_PSEUDONYMS
        or value in _CHAIN_FAILURE_VIEW_REASON
        or value in _INTERNAL_VIEW_REASONS
        or value in _RETENTION_CLASSES
    )


def _is_safe_pseudonym(value: object, kind: Literal["actor", "resource"]) -> bool:
    if type(value) is not str or _UUID_TEXT_RE.fullmatch(value) is not None:
        return False
    if kind == "actor" and value in _SERVICE_ACTOR_PSEUDONYMS:
        return True
    legacy = _LEGACY_PSEUDONYM_RE.fullmatch(value)
    if legacy is not None:
        return legacy.group("kind") == kind
    pseudonym = _PSEUDONYM_RE.fullmatch(value)
    if pseudonym is None or pseudonym.group("kind") != kind:
        return False
    token = pseudonym.group("token")
    return _UUID_TEXT_RE.fullmatch(token) is None
