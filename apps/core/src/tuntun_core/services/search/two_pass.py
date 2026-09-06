from __future__ import annotations

import unicodedata
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SanitizedSearchRequest,
    SearchAnswer,
    SearchFirstPassResult,
    SearchRouteAuthorization,
)
from tuntun_core.services.search.citation_registry import CitationRegistry, CitationRejected
from tuntun_core.services.search.normalizer import NormalizationRejected, SourceNormalizer
from tuntun_core.services.search.receipts import SearchReceiptDraft
from tuntun_core.services.search.source_gate import (
    SourceGate,
    SourceRejected,
    ValidatedSearchSource,
)

SearchDecisionCode = Literal["answered_with_citations", "no_accepted_public_sources"]

_MAX_EXCERPTS = 8
_MAX_TOTAL_EXCERPT_BYTES = 16_384
_LIMITATION_BY_LOCALE: dict[str, str] = {
    "en": "I couldn't verify a current answer from safe public sources.",
    "hi": "मैं सुरक्षित सार्वजनिक स्रोतों से वर्तमान उत्तर सत्यापित नहीं कर पाया।",
    "hinglish": "Main safe public sources se current answer verify nahi kar paaya.",
}


class TwoPassSearchRejected(PermissionError):
    """The bounded search result cannot safely cross into the reasoning pass."""


class SearchPort(Protocol):
    def search(self, request: SanitizedSearchRequest) -> Awaitable[SearchFirstPassResult]: ...


class SearchReasonerPort(Protocol):
    def answer(self, request: SearchReasoningInput) -> Awaitable[SearchAnswer]: ...


class SearchReceiptWriterPort(Protocol):
    async def record(self, draft: SearchReceiptDraft) -> object: ...


def _has_prohibited_text_character(value: str) -> bool:
    return any(
        unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for character in value
    )


def _require_current_question(value: object) -> str:
    if (
        type(value) is not str
        or value != value.strip()
        or not 1 <= len(value) <= 512
        or unicodedata.normalize("NFC", value) != value
        or _has_prohibited_text_character(value)
    ):
        raise TwoPassSearchRejected("current_question_invalid")
    return value


@dataclass(frozen=True, slots=True)
class SearchReasoningInput:
    turn_id: UUID
    session_id: UUID
    locale: Literal["en", "hi", "hinglish"]
    current_question: str
    excerpts: tuple[NormalizedSearchExcerpt, ...]

    def __post_init__(self) -> None:
        if type(self.turn_id) is not UUID or type(self.session_id) is not UUID:
            raise TypeError("turn_id and session_id must be exact UUIDs")
        if type(self.locale) is not str or self.locale not in _LIMITATION_BY_LOCALE:
            raise ValueError("locale invalid")
        _require_current_question(self.current_question)
        if (
            type(self.excerpts) is not tuple
            or not 1 <= len(self.excerpts) <= _MAX_EXCERPTS
            or any(type(excerpt) is not NormalizedSearchExcerpt for excerpt in self.excerpts)
        ):
            raise TypeError("excerpts must be an exact bounded tuple")
        citation_ids = tuple(excerpt.citation_id for excerpt in self.excerpts)
        if len(citation_ids) != len(set(citation_ids)):
            raise ValueError("duplicate citation excerpt")
        if (
            sum(len(excerpt.normalized_text.encode("utf-8")) for excerpt in self.excerpts)
            > _MAX_TOTAL_EXCERPT_BYTES
        ):
            raise ValueError("normalized excerpt total too large")


@dataclass(frozen=True, slots=True)
class TwoPassSearchOutcome:
    answer: SearchAnswer
    decision_code: SearchDecisionCode
    accepted_source_count: int
    first_pass_response_commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.answer) is not SearchAnswer:
            raise TypeError("exact SearchAnswer required")
        if type(self.decision_code) is not str or self.decision_code not in {
            "answered_with_citations",
            "no_accepted_public_sources",
        }:
            raise ValueError("search decision code invalid")
        if (
            type(self.accepted_source_count) is not int
            or not 0 <= self.accepted_source_count <= _MAX_EXCERPTS
        ):
            raise ValueError("accepted source count invalid")
        if type(self.first_pass_response_commitment) is not Commitment:
            raise TypeError("exact first-pass response commitment required")


class TwoPassSearchOrchestrator:
    def __init__(
        self,
        *,
        search: SearchPort,
        source_gate: SourceGate,
        normalizer: SourceNormalizer,
        citations: CitationRegistry,
        reasoner: SearchReasonerPort,
        receipts: SearchReceiptWriterPort,
    ) -> None:
        if not callable(getattr(search, "search", None)):
            raise TypeError("search port required")
        if type(source_gate) is not SourceGate:
            raise TypeError("exact source gate required")
        if type(normalizer) is not SourceNormalizer:
            raise TypeError("exact source normalizer required")
        if type(citations) is not CitationRegistry:
            raise TypeError("exact citation registry required")
        if not callable(getattr(reasoner, "answer", None)):
            raise TypeError("search reasoner required")
        if not callable(getattr(receipts, "record", None)):
            raise TypeError("search receipt writer required")
        self._search = search
        self._source_gate = source_gate
        self._normalizer = normalizer
        self._citations = citations
        self._reasoner = reasoner
        self._receipts = receipts

    async def run(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        session_id: UUID,
    ) -> TwoPassSearchOutcome:
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        if type(session_id) is not UUID:
            raise TypeError("session_id must be an exact UUID")
        _require_route_binding(request, route, session_id)
        if session_id != self._citations.session_id:
            raise TwoPassSearchRejected("citation_session_mismatch")
        current_question = _require_current_question(request.query_fragment)
        self._citations.begin_turn(turn_id=request.turn_id)

        try:
            return await self._run_started_turn(
                request=request,
                route=route,
                session_id=session_id,
                current_question=current_question,
            )
        except BaseException:
            self._citations.dismiss(turn_id=request.turn_id)
            raise

    async def _run_started_turn(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        session_id: UUID,
        current_question: str,
    ) -> TwoPassSearchOutcome:
        first_pass = await self._search.search(request)
        if type(first_pass) is not SearchFirstPassResult:
            raise TwoPassSearchRejected("first_pass_result_invalid")
        if first_pass.turn_id != request.turn_id:
            raise TwoPassSearchRejected("first_pass_turn_mismatch")
        if first_pass.route_authorization_id != request.route_authorization_id:
            raise TwoPassSearchRejected("first_pass_route_mismatch")
        if len(first_pass.sources) > request.result_cap:
            raise TwoPassSearchRejected("first_pass_source_cap_exceeded")

        accepted: list[ValidatedSearchSource] = []
        for candidate in first_pass.sources:
            try:
                source = await self._source_gate.validate(candidate)
                self._normalizer.normalize(source)
            except (SourceRejected, NormalizationRejected):
                continue
            accepted.append(source)

        if not accepted:
            return await self._limitation_outcome(
                request=request,
                route=route,
                first_pass_response_commitment=first_pass.response_commitment,
            )

        materials = self._normalizer.normalize_many(tuple(accepted))
        excerpts = self._citations.issue(turn_id=request.turn_id, sources=materials)
        answer = await self._reasoner.answer(
            SearchReasoningInput(
                turn_id=request.turn_id,
                session_id=session_id,
                locale=request.locale,
                current_question=current_question,
                excerpts=excerpts,
            )
        )
        if type(answer) is not SearchAnswer:
            raise TwoPassSearchRejected("second_pass_result_invalid")
        if (
            type(answer.answer_text) is not str
            or answer.answer_text != answer.answer_text.strip()
            or not answer.answer_text
            or unicodedata.normalize("NFC", answer.answer_text) != answer.answer_text
            or _has_prohibited_text_character(answer.answer_text)
        ):
            raise TwoPassSearchRejected("answer_text_invalid")
        try:
            if not answer.citation_ids:
                raise CitationRejected("citation_required")
            self._citations.validate(
                turn_id=request.turn_id,
                session_id=session_id,
                citation_ids=answer.citation_ids,
            )
        except CitationRejected:
            self._citations.dismiss(turn_id=request.turn_id)
            return await self._limitation_outcome(
                request=request,
                route=route,
                first_pass_response_commitment=first_pass.response_commitment,
            )
        receipt_draft = SearchReceiptDraft(
            route=route,
            excerpts=excerpts,
            answer=answer,
            decision_code="answered_with_citations",
            first_pass_response_commitment=first_pass.response_commitment,
        )
        self._citations.minimize_after_presentation(turn_id=request.turn_id)
        await self._receipts.record(receipt_draft)

        return TwoPassSearchOutcome(
            answer=answer,
            decision_code="answered_with_citations",
            accepted_source_count=len(materials),
            first_pass_response_commitment=first_pass.response_commitment,
        )

    async def _limitation_outcome(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        first_pass_response_commitment: Commitment,
    ) -> TwoPassSearchOutcome:
        answer = SearchAnswer(
            schema_version="1.0",
            answer_text=_LIMITATION_BY_LOCALE[request.locale],
            citation_ids=(),
        )
        decision_code: SearchDecisionCode = "no_accepted_public_sources"
        await self._receipts.record(
            SearchReceiptDraft(
                route=route,
                excerpts=(),
                answer=answer,
                decision_code=decision_code,
                first_pass_response_commitment=first_pass_response_commitment,
            )
        )
        return TwoPassSearchOutcome(
            answer=answer,
            decision_code=decision_code,
            accepted_source_count=0,
            first_pass_response_commitment=first_pass_response_commitment,
        )


def _require_route_binding(
    request: SanitizedSearchRequest,
    route: SearchRouteAuthorization,
    session_id: UUID,
) -> None:
    claim = request.route_consumption
    if (
        type(route) is not SearchRouteAuthorization
        or request.mode != "controlled"
        or route.experimental_parent_capability_id is not None
        or route.pass_number != 1
        or route.pass_cap != 1
        or route.route_authorization_id != request.route_authorization_id
        or route.request_id != claim.request_id
        or route.attempt_id != claim.attempt_id
        or route.budget_reservation_id != claim.budget_reservation_id
        or route.session_id != session_id
        or route.turn_id != request.turn_id
        or route.pass_number != request.pass_number
        or route.experimental_parent_capability_id != request.experimental_parent_capability_id
        or route.source_cap < request.result_cap
        or route.expires_at != claim.expires_at
    ):
        raise TwoPassSearchRejected("search_route_binding_mismatch")


__all__ = (
    "SearchPort",
    "SearchReasonerPort",
    "SearchReceiptWriterPort",
    "SearchReasoningInput",
    "TwoPassSearchOrchestrator",
    "TwoPassSearchOutcome",
    "TwoPassSearchRejected",
)
