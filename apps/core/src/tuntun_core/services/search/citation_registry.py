from __future__ import annotations

import base64
import secrets
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.ports import ClockPort
from tuntun_contracts.search import NormalizedSearchExcerpt, SearchSourceCandidate
from tuntun_core.services.search.normalizer import NormalizedSourceMaterial
from tuntun_core.services.search.source_gate import ValidatedSearchSource

_CITATION_TTL = timedelta(minutes=10)
_CITATION_TOKEN_BYTES = 24
_MAX_CITATIONS = 20
_MAX_ISSUE_BATCH = 8
_MAX_ID_ATTEMPTS = 16
_CLOSE_REASONS = frozenset({"cancel", "privacy_shield", "restart", "session_end", "stop"})


class CitationRejected(PermissionError):
    """A citation is not valid for the current private turn registry."""


@dataclass(frozen=True, slots=True)
class CitationRecord:
    citation_id: str
    session_id: UUID
    turn_id: UUID
    source: ValidatedSearchSource = field(repr=False)
    excerpt: NormalizedSearchExcerpt = field(repr=False)
    text_commitment: Commitment = field(repr=False)
    provider_review_version: str
    policy_version: str
    issued_at: datetime
    generation: int


def _trusted_now(clock: ClockPort) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("citation registry clock must return an aware datetime")
    return value.astimezone(UTC)


def _bounded_version(value: object, label: str) -> str:
    if type(value) is not str or value != value.strip() or not 1 <= len(value) <= 128:
        raise ValueError(f"{label} must be a bounded non-empty string")
    normalized = unicodedata.normalize("NFC", value)
    if normalized != value or any(
        unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for character in value
    ):
        raise ValueError(f"{label} contains invalid characters")
    return value


class CitationRegistry:
    """Turn-private, memory-only citation capability registry."""

    def __init__(
        self,
        *,
        session_id: UUID,
        clock: ClockPort,
        provider_review_version: str,
        policy_version: str,
        token_bytes: Callable[[int], bytes] = secrets.token_bytes,
    ) -> None:
        if type(session_id) is not UUID:
            raise TypeError("session_id must be an exact UUID")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("citation registry clock required")
        if not callable(token_bytes):
            raise TypeError("citation token factory required")
        self._session_id = session_id
        self._clock = clock
        self._provider_review_version = _bounded_version(
            provider_review_version,
            "provider_review_version",
        )
        self._policy_version = _bounded_version(policy_version, "policy_version")
        self._token_bytes = token_bytes
        self._records: dict[str, CitationRecord] = {}
        self._issued_ids: set[str] = set()
        self._active_turn_id: UUID | None = None
        self._generation = 1
        self._closed_reason: str | None = None

    @property
    def count(self) -> int:
        return len(self._records)

    @property
    def session_id(self) -> UUID:
        return self._session_id

    @property
    def generation(self) -> int:
        return self._generation

    def begin_turn(self, *, turn_id: UUID) -> None:
        """Invalidate prior capabilities before any work for a replacement turn begins."""

        self._require_open()
        if type(turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if self._active_turn_id != turn_id or self._records:
            self._records.clear()
            self._generation += 1
        self._active_turn_id = turn_id

    def issue(
        self,
        *,
        turn_id: UUID,
        sources: Sequence[NormalizedSourceMaterial],
    ) -> tuple[NormalizedSearchExcerpt, ...]:
        self._require_open()
        if type(turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if type(sources) not in {tuple, list} or not 1 <= len(sources) <= _MAX_ISSUE_BATCH:
            raise TypeError("sources must be a bounded exact tuple or list")
        if any(type(source) is not NormalizedSourceMaterial for source in sources):
            raise TypeError("exact normalized source material required")

        now = _trusted_now(self._clock)
        existing = self._records if self._active_turn_id in {None, turn_id} else {}
        if len(existing) + len(sources) > _MAX_CITATIONS:
            raise CitationRejected("citation_cap_exceeded")
        source_identities = [source.source_commitment.value_b64 for source in sources]
        if len(source_identities) != len(set(source_identities)):
            raise CitationRejected("duplicate_source")
        existing_identities = {
            record.excerpt.source_commitment.value_b64 for record in existing.values()
        }
        if existing_identities.intersection(source_identities):
            raise CitationRejected("duplicate_source")

        occupied_ids = set(self._issued_ids)
        staged: dict[str, CitationRecord] = {}
        for source in sources:
            observed_at = source.source.candidate.observed_at.astimezone(UTC)
            if observed_at > now:
                raise CitationRejected("source_observation_future")
            valid_until = observed_at + _CITATION_TTL
            if valid_until <= now:
                raise CitationRejected("source_observation_stale")
            citation_id = self._new_citation_id(occupied_ids | set(staged))
            excerpt = NormalizedSearchExcerpt(
                schema_version="1.0",
                citation_id=citation_id,
                source_commitment=source.source_commitment,
                domain_commitment=source.domain_commitment,
                normalized_text=source.normalized_text,
                observed_at=observed_at,
                valid_until=valid_until,
            )
            staged[citation_id] = CitationRecord(
                citation_id=citation_id,
                session_id=self._session_id,
                turn_id=turn_id,
                source=source.source,
                excerpt=excerpt,
                text_commitment=source.text_commitment,
                provider_review_version=self._provider_review_version,
                policy_version=self._policy_version,
                issued_at=now,
                generation=self._generation,
            )

        if self._active_turn_id is not None and self._active_turn_id != turn_id:
            self._records.clear()
            self._generation += 1
            staged = {
                citation_id: CitationRecord(
                    citation_id=record.citation_id,
                    session_id=record.session_id,
                    turn_id=record.turn_id,
                    source=record.source,
                    excerpt=record.excerpt,
                    text_commitment=record.text_commitment,
                    provider_review_version=record.provider_review_version,
                    policy_version=record.policy_version,
                    issued_at=record.issued_at,
                    generation=self._generation,
                )
                for citation_id, record in staged.items()
            }
        self._active_turn_id = turn_id
        self._records.update(staged)
        self._issued_ids.update(staged)
        return tuple(record.excerpt for record in staged.values())

    def validate(
        self,
        *,
        turn_id: UUID,
        session_id: UUID,
        citation_ids: Sequence[str],
        provider_review_version: str | None = None,
        policy_version: str | None = None,
    ) -> tuple[NormalizedSearchExcerpt, ...]:
        records = self._require_records(
            citation_ids=citation_ids,
            turn_id=turn_id,
            session_id=session_id,
            provider_review_version=provider_review_version,
            policy_version=policy_version,
        )
        return tuple(record.excerpt for record in records)

    def minimize_after_presentation(self, *, turn_id: UUID) -> None:
        """Erase copied provider text while preserving the local link-inspection capability."""

        self._require_open()
        if type(turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if self._active_turn_id != turn_id:
            raise CitationRejected("wrong_turn")
        minimized: dict[str, CitationRecord] = {}
        for citation_id, record in self._records.items():
            source = record.source
            candidate = SearchSourceCandidate(
                schema_version="1.0",
                source_url=source.canonical_url,
                observed_at=source.candidate.observed_at,
                title=None,
                cited_text=None,
            )
            minimized[citation_id] = replace(
                record,
                source=ValidatedSearchSource(
                    candidate=candidate,
                    canonical_url=source.canonical_url,
                    hostname=source.hostname,
                    port=source.port,
                    pinned_addresses=source.pinned_addresses,
                ),
                excerpt=record.excerpt.model_copy(update={"normalized_text": ""}),
            )
        self._records = minimized

    def resolve_for_inspection(
        self,
        *,
        citation_id: str,
        turn_id: UUID,
        session_id: UUID,
    ) -> CitationRecord:
        return self._require_records(
            citation_ids=(citation_id,),
            turn_id=turn_id,
            session_id=session_id,
        )[0]

    def dismiss(self, *, turn_id: UUID) -> None:
        if type(turn_id) is not UUID:
            raise TypeError("turn_id must be an exact UUID")
        if self._active_turn_id != turn_id:
            return
        self._records.clear()
        self._active_turn_id = None
        self._generation += 1

    def close(self, *, reason: str) -> None:
        if type(reason) is not str or reason not in _CLOSE_REASONS:
            raise ValueError("citation registry close reason invalid")
        self._records.clear()
        self._active_turn_id = None
        self._generation += 1
        if self._closed_reason is None:
            self._closed_reason = reason

    def _new_citation_id(self, occupied: set[str]) -> str:
        for _ in range(_MAX_ID_ATTEMPTS):
            try:
                random_value = self._token_bytes(_CITATION_TOKEN_BYTES)
            except Exception as error:
                raise CitationRejected("citation_id_generation_failed") from error
            if type(random_value) is not bytes or len(random_value) != _CITATION_TOKEN_BYTES:
                raise CitationRejected("citation_id_generation_failed")
            citation_id = base64.urlsafe_b64encode(random_value).decode("ascii").rstrip("=")
            if citation_id not in occupied:
                return citation_id
        raise CitationRejected("citation_id_collision")

    def _require_records(
        self,
        *,
        citation_ids: Sequence[str],
        turn_id: UUID,
        session_id: UUID,
        provider_review_version: str | None = None,
        policy_version: str | None = None,
    ) -> tuple[CitationRecord, ...]:
        self._require_open()
        if type(turn_id) is not UUID or type(session_id) is not UUID:
            raise TypeError("turn_id and session_id must be exact UUIDs")
        if session_id != self._session_id:
            raise CitationRejected("wrong_session")
        if type(citation_ids) not in {tuple, list} or not citation_ids:
            raise CitationRejected("citation_ids_invalid")
        if any(type(value) is not str or not 16 <= len(value) <= 128 for value in citation_ids):
            raise CitationRejected("citation_ids_invalid")
        if len(citation_ids) != len(set(citation_ids)):
            raise CitationRejected("duplicate_citation")
        now = _trusted_now(self._clock)
        expected_provider_review = (
            None
            if provider_review_version is None
            else _bounded_version(provider_review_version, "provider_review_version")
        )
        expected_policy = (
            None if policy_version is None else _bounded_version(policy_version, "policy_version")
        )
        records: list[CitationRecord] = []
        for citation_id in citation_ids:
            record = self._records.get(citation_id)
            if record is None:
                raise CitationRejected("unknown_citation")
            if record.session_id != session_id:
                raise CitationRejected("wrong_session")
            if record.turn_id != turn_id:
                raise CitationRejected("wrong_turn")
            if record.excerpt.valid_until <= now:
                self._records.pop(citation_id, None)
                raise CitationRejected("citation_expired")
            if (
                expected_provider_review is not None
                and record.provider_review_version != expected_provider_review
            ):
                raise CitationRejected("provider_review_changed")
            if expected_policy is not None and record.policy_version != expected_policy:
                raise CitationRejected("policy_changed")
            records.append(record)
        return tuple(records)

    def _require_open(self) -> None:
        if self._closed_reason is not None:
            raise CitationRejected(f"registry_closed:{self._closed_reason}")


__all__ = (
    "CitationRecord",
    "CitationRegistry",
    "CitationRejected",
)
