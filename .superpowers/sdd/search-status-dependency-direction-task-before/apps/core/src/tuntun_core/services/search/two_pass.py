from __future__ import annotations

import unicodedata
from collections.abc import Awaitable
from contextlib import suppress
from dataclasses import dataclass, replace
from types import TracebackType
from typing import TYPE_CHECKING, Literal, Protocol, Self
from uuid import UUID, uuid5

from tuntun_contracts.base import Commitment
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SanitizedSearchRequest,
    SearchAnswer,
    SearchFirstPassResult,
    SearchReceipt,
    SearchRouteAuthorization,
)
from tuntun_core.services.search.citation_registry import CitationRegistry, CitationRejected
from tuntun_core.services.search.normalizer import NormalizationRejected, SourceNormalizer
from tuntun_core.services.search.receipts import (
    SearchReceiptDraft,
    _BudgetEvidence,
    _Clock,
    _same_contract,
    _trusted_now,
    verify_persisted_search_receipt_in_uow,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.route_authorization import _require_issued_route_source_in_uow
from tuntun_core.services.search.source_gate import (
    SourceGate,
    SourceRejected,
    ValidatedSearchSource,
)
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    _AsyncOutcomeUoW,
    _SourceIds,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

SearchDecisionCode = Literal["answered_with_citations", "no_accepted_public_sources"]

if TYPE_CHECKING:
    from tuntun_core.adapters.sqlcipher.search_status_repository import SearchStatusTransitionEvent
    from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record


class _StatusOriginalUoW(_AsyncOutcomeUoW, Protocol):
    async def __aenter__(self) -> Self: ...
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None: ...
    async def aclose(self) -> None: ...


class _StatusUoWFactory(Protocol):
    def __call__(self) -> _StatusOriginalUoW: ...


class _ValidationStatusWriter(Protocol):
    def transition_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        phase: SearchOperationPhase,
        validation_entered: bool,
        event: SearchStatusTransitionEvent,
        ownership: SearchStatusMutationPermit,
    ) -> int: ...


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
    async def _prepare_input(
        self, draft: SearchReceiptDraft, *, validation_sources: _SourceIds
    ) -> bytes: ...

    async def record(
        self,
        draft: SearchReceiptDraft,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
    ) -> SearchReceipt: ...

    async def _resume_receipt(
        self, *, handoff: _OperationHandoff, record: _Record
    ) -> SearchReceipt: ...

    async def _read_committed_receipt(
        self, *, handoff: _OperationHandoff, record: _Record, ownership: SearchStatusMutationPermit
    ) -> SearchReceipt: ...


def _status_note(primary: BaseException, note: str) -> None:
    with suppress(BaseException):
        BaseException.add_note(primary, note)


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
        uow_factory: _StatusUoWFactory,
        budget_evidence: _BudgetEvidence,
        clock: _Clock,
        status_repository: _ValidationStatusWriter,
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
        self._uow_factory = uow_factory
        self._budget_evidence = budget_evidence
        self._clock = clock
        self._status_repository = status_repository

    async def run(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        session_id: UUID,
        handoff: _OperationHandoff,
        record: _Record,
        first_pass_key: SearchOperationKey,
        first_pass_revision: int,
    ) -> TwoPassSearchOutcome:
        handoff.check(record)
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
                handoff=handoff,
                record=record,
                first_pass_key=first_pass_key,
                first_pass_revision=first_pass_revision,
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
        handoff: _OperationHandoff,
        record: _Record,
        first_pass_key: SearchOperationKey,
        first_pass_revision: int,
    ) -> TwoPassSearchOutcome:
        handoff.check(record)
        first_pass = await self._search.search(request)
        handoff.check(record)
        if type(first_pass) is not SearchFirstPassResult:
            raise TwoPassSearchRejected("first_pass_result_invalid")
        if first_pass.turn_id != request.turn_id:
            raise TwoPassSearchRejected("first_pass_turn_mismatch")
        if first_pass.route_authorization_id != request.route_authorization_id:
            raise TwoPassSearchRejected("first_pass_route_mismatch")
        if len(first_pass.sources) > request.result_cap:
            raise TwoPassSearchRejected("first_pass_source_cap_exceeded")

        validation_sources = await self._validation_sources(route)
        handoff.check(record)
        validation_key, validation_revision = await self._enter_validation(
            handoff=handoff,
            record=record,
            route=route,
            first_pass_key=first_pass_key,
            first_pass_revision=first_pass_revision,
            validation_sources=validation_sources,
        )
        handoff.check(record)

        accepted: list[ValidatedSearchSource] = []
        for candidate in first_pass.sources:
            try:
                source = await self._source_gate.validate(candidate)
                handoff.check(record)
                self._normalizer.normalize(source)
            except (SourceRejected, NormalizationRejected):
                handoff.check(record)
                continue
            accepted.append(source)

        if not accepted:
            return await self._limitation_outcome(
                request=request,
                route=route,
                first_pass_response_commitment=first_pass.response_commitment,
                handoff=handoff,
                record=record,
                validation_key=validation_key,
                validation_revision=validation_revision,
                validation_sources=validation_sources,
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
        handoff.check(record)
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
                handoff=handoff,
                record=record,
                validation_key=validation_key,
                validation_revision=validation_revision,
                validation_sources=validation_sources,
            )
        receipt_draft = SearchReceiptDraft(
            route=route,
            excerpts=excerpts,
            answer=answer,
            decision_code="answered_with_citations",
            first_pass_response_commitment=first_pass.response_commitment,
        )
        self._citations.minimize_after_presentation(turn_id=request.turn_id)
        await self._record_receipt(
            receipt_draft,
            handoff=handoff,
            record=record,
            validation_key=validation_key,
            validation_revision=validation_revision,
            validation_sources=validation_sources,
        )

        return TwoPassSearchOutcome(
            answer=answer,
            decision_code="answered_with_citations",
            accepted_source_count=len(materials),
            first_pass_response_commitment=first_pass.response_commitment,
        )

    async def _record_receipt(
        self,
        draft: SearchReceiptDraft,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        validation_key: SearchOperationKey,
        validation_revision: int,
        validation_sources: _SourceIds,
    ) -> SearchReceipt:
        handoff.check(record)
        receipt_input = await self._receipts._prepare_input(
            draft, validation_sources=validation_sources
        )
        handoff.check(record)
        receipt_id = uuid5(draft.route.route_authorization_id, "tuntun.search-receipt.v1")
        ownership = handoff.status_receipt(
            record,
            sources=replace(validation_sources, receipt_id=receipt_id),
            receipt_input=receipt_input,
        )
        if (
            ownership._key != validation_key
            or ownership._expected_revision != validation_revision
            or type(validation_revision) is not int
        ):
            raise PermissionError("search_receipt_validation_fence_mismatch")
        receipt = await self._receipts.record(
            draft, handoff=handoff, record=record, ownership=ownership
        )
        handoff.check(record)
        return receipt

    async def _validation_sources(self, route: SearchRouteAuthorization) -> _SourceIds:
        now = _trusted_now(self._clock)

        def read(db: UnitOfWorkProtocol) -> tuple[UUID, UUID]:
            persisted = _require_issued_route_source_in_uow(db, route.route_authorization_id)
            if not _same_contract(persisted, route):
                raise PermissionError("search_validation_route_mismatch")
            proof = verify_search_accounting_in_uow(
                db,
                reservation_id=route.budget_reservation_id,
                household_id=route.household_id,
                turn_id=route.turn_id,
                route=route,
                budget_evidence=self._budget_evidence,
                now=now,
            )
            if (
                proof.reservation_state != "settled"
                or proof.transport_phase != "finished"
                or proof.provider_call_outcome != "succeeded"
                or proof.provider_call_id is None
                or proof.cost_ledger_id is None
                or proof.settled_at is None
                or verify_persisted_search_receipt_in_uow(
                    db, route=route, budget_evidence=self._budget_evidence, now=now
                )
                is not None
            ):
                raise PermissionError("search_validation_sources_unavailable")
            return proof.provider_call_id, proof.cost_ledger_id

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = False
        identifiers: tuple[UUID, UUID] | None = None
        try:
            await original.__aenter__()
            entered = True
            identifiers = await original.run_sync(read)
            await original.rollback()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search validation read exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search validation read close also failed")
        if primary is not None:
            raise primary
        outcome = original.transaction_outcome
        if outcome is None or not outcome.exit_complete or outcome.state != "rolled_back":
            raise PermissionError("search_validation_read_pending")
        assert identifiers is not None
        return _SourceIds(
            reservation_id=route.budget_reservation_id,
            route_authorization_id=route.route_authorization_id,
            provider_call_id=identifiers[0],
            cost_ledger_id=identifiers[1],
        )

    async def _enter_validation(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        route: SearchRouteAuthorization,
        first_pass_key: SearchOperationKey,
        first_pass_revision: int,
        validation_sources: _SourceIds,
    ) -> tuple[SearchOperationKey, int]:
        handoff.check(record)
        ownership = handoff.status_mutation(
            record, event="validation_entered", sources=validation_sources
        )
        key, revision = ownership._key, ownership._expected_revision
        if (
            key != first_pass_key
            or revision != first_pass_revision
            or type(first_pass_revision) is not int
            or validation_sources.reservation_id != route.budget_reservation_id
            or validation_sources.route_authorization_id != route.route_authorization_id
        ):
            raise PermissionError("search_validation_fence_mismatch")
        assert key is not None

        def write(db: UnitOfWorkProtocol) -> None:
            self._status_repository.transition_in_uow(
                db,
                key=key,
                expected_revision=revision,
                phase="validating",
                validation_entered=True,
                event="validation_entered",
                ownership=ownership,
            )

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment = "unclaimed"
        try:
            await original.__aenter__()
            entered = True
            handoff.status_bind_transaction(record, ownership, original)
            bound = True
            await original.run_sync(write)
            await original.commit()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search validation original exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search validation original close also failed")
            if bound:
                try:
                    acknowledgment = handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        _status_note(primary, "search validation acknowledgment also failed")
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_validation_pending_recovery")
        return key, revision + 1

    async def _limitation_outcome(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        first_pass_response_commitment: Commitment,
        handoff: _OperationHandoff,
        record: _Record,
        validation_key: SearchOperationKey,
        validation_revision: int,
        validation_sources: _SourceIds,
    ) -> TwoPassSearchOutcome:
        answer = SearchAnswer(
            schema_version="1.0",
            answer_text=_LIMITATION_BY_LOCALE[request.locale],
            citation_ids=(),
        )
        decision_code: SearchDecisionCode = "no_accepted_public_sources"
        await self._record_receipt(
            SearchReceiptDraft(
                route=route,
                excerpts=(),
                answer=answer,
                decision_code=decision_code,
                first_pass_response_commitment=first_pass_response_commitment,
            ),
            handoff=handoff,
            record=record,
            validation_key=validation_key,
            validation_revision=validation_revision,
            validation_sources=validation_sources,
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
