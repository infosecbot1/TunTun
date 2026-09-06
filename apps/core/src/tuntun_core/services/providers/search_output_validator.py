from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, NoReturn
from uuid import UUID

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.ports import ClockPort
from tuntun_contracts.search import SearchFirstPassResult, SearchSourceCandidate
from tuntun_core.services.search.source_gate import (
    SourceRejected,
    canonicalize_source_reference,
)

_MAX_OUTPUT_ITEMS = 16
_MAX_CONTENT_ITEMS = 8
_MAX_ANNOTATIONS = 64
_MAX_OUTPUT_TEXT_BYTES = 32_000
_MAX_TITLE_BYTES = 1_024
_MAX_CITED_TEXT_BYTES = 8_192
_MAX_SOURCE_URL_CHARS = 2_048

_WEB_CALL_FIELDS = frozenset({"action", "id", "status", "type"})
_SEARCH_ACTION_FIELDS = frozenset({"queries", "query", "sources", "type"})
_SEARCH_SOURCE_FIELDS = frozenset({"type", "url"})
_MESSAGE_FIELDS = frozenset({"content", "id", "phase", "role", "status", "type"})
_OUTPUT_TEXT_FIELDS = frozenset({"annotations", "logprobs", "text", "type"})
_URL_CITATION_FIELDS = frozenset({"end_index", "start_index", "title", "type", "url"})
_REASONING_FIELDS = frozenset({"content", "encrypted_content", "id", "status", "summary", "type"})


class SearchOutputRejected(ValueError):
    """The provider response cannot enter the local citation pipeline."""


@dataclass(slots=True)
class _MappedSource:
    url: str
    title: str | None = None
    fragments: list[str] = field(default_factory=list)


def _reject(reason: str) -> NoReturn:
    raise SearchOutputRejected(reason)


def _identifier(value: object) -> str:
    if not isinstance(value, str) or type(value) is not str:
        _reject("provider_response_identifier_invalid")
    if value != unicodedata.normalize("NFC", value):
        _reject("provider_response_identifier_invalid")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError:
        _reject("provider_response_identifier_invalid")
    if not 1 <= len(encoded) <= 256 or any(
        unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for character in value
    ):
        _reject("provider_response_identifier_invalid")
    return value


def _require_registered_fields(
    value: dict[object, object],
    allowed: frozenset[str],
) -> None:
    if any(type(key) is not str or key not in allowed for key in value):
        _reject("provider_field_unregistered")


def _canonical_url(value: object, *, reason: str) -> str:
    if not isinstance(value, str) or type(value) is not str:
        _reject(reason)
    if len(value) > _MAX_SOURCE_URL_CHARS:
        _reject(reason)
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError:
        _reject(reason)
    if len(encoded) > _MAX_CITED_TEXT_BYTES:
        _reject(reason)
    try:
        return canonicalize_source_reference(value)
    except SourceRejected:
        _reject(reason)


def _bounded_optional_title(value: object) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or type(value) is not str or len(value) > 256:
        _reject("citation_title_invalid")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError:
        _reject("citation_title_invalid")
    if len(encoded) > _MAX_TITLE_BYTES:
        _reject("citation_title_invalid")
    return value


class SearchOutputValidator:
    def __init__(
        self,
        *,
        clock: Any,
        commitment_root: bytes,
        commitment_key_id: str,
    ) -> None:
        if not isinstance(clock, ClockPort):
            raise TypeError("clock port required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("search response commitment root must be 32 bytes")
        if type(commitment_key_id) is not str:
            raise TypeError("search response commitment key id must be a string")
        self._clock = clock
        self._root = commitment_root
        self._key_id = commitment_key_id

    def validate(
        self,
        response: dict[str, Any],
        *,
        turn_id: UUID,
        route_authorization_id: UUID,
        result_cap: int,
    ) -> SearchFirstPassResult:
        if type(response) is not dict:
            raise TypeError("exact provider response mapping required")
        if type(turn_id) is not UUID or type(route_authorization_id) is not UUID:
            raise TypeError("exact search correlation identifiers required")
        if type(result_cap) is not int or not 1 <= result_cap <= 8:
            raise ValueError("result cap must be between one and eight")

        response_id = _identifier(response.get("id"))
        if response.get("status") != "completed":
            _reject("provider_response_status_invalid")
        output = response.get("output")
        if not isinstance(output, list) or type(output) is not list:
            _reject("provider_output_invalid")
        if not 1 <= len(output) <= _MAX_OUTPUT_ITEMS:
            _reject("provider_output_invalid")

        search_calls: list[dict[str, object]] = []
        messages: list[dict[str, object]] = []
        for item in output:
            if not isinstance(item, dict) or type(item) is not dict:
                _reject("unknown_output")
            item_type = item.get("type")
            if item_type == "web_search_call":
                _require_registered_fields(item, _WEB_CALL_FIELDS)
                search_calls.append(item)
            elif item_type == "message":
                _require_registered_fields(item, _MESSAGE_FIELDS)
                messages.append(item)
            elif item_type == "reasoning":
                _require_registered_fields(item, _REASONING_FIELDS)
            else:
                _reject("unknown_output")
        if len(search_calls) != 1:
            _reject("search_call_count_invalid")
        if len(messages) != 1:
            _reject("message_count_invalid")

        mapped = self._consulted_sources(search_calls[0], result_cap=result_cap)
        self._map_citations(messages[0], mapped)
        observed_at = self._clock.now()
        candidates = self._candidates(mapped, observed_at=observed_at)
        projection = {
            "provider_response_id": response_id,
            "route_authorization_id": route_authorization_id,
            "schema_version": "1.0",
            "sources": [item.model_dump(mode="python") for item in candidates],
            "turn_id": turn_id,
            "observed_at": observed_at,
        }
        commitment = commit_private(
            self._root,
            self._key_id,
            "provider.response.web_search",
            canonical_mapping_bytes(projection),
        )
        return SearchFirstPassResult(
            schema_version="1.0",
            turn_id=turn_id,
            route_authorization_id=route_authorization_id,
            sources=candidates,
            response_commitment=commitment,
            observed_at=observed_at,
        )

    @staticmethod
    def _consulted_sources(
        search_call: dict[str, object],
        *,
        result_cap: int,
    ) -> dict[str, _MappedSource]:
        _identifier(search_call.get("id"))
        action = search_call.get("action")
        if (
            search_call.get("status") != "completed"
            or not isinstance(action, dict)
            or type(action) is not dict
        ):
            _reject("search_action_invalid")
        _require_registered_fields(action, _SEARCH_ACTION_FIELDS)
        if action.get("type") != "search":
            _reject("search_action_invalid")
        sources = action.get("sources")
        if not isinstance(sources, list) or type(sources) is not list:
            _reject("source_count_invalid")
        if not 1 <= len(sources) <= result_cap:
            _reject("source_count_invalid")
        result: dict[str, _MappedSource] = {}
        for source in sources:
            if (
                not isinstance(source, dict)
                or type(source) is not dict
                or source.get("type") != "url"
            ):
                _reject("source_type_invalid")
            _require_registered_fields(source, _SEARCH_SOURCE_FIELDS)
            canonical = _canonical_url(source.get("url"), reason="source_url_invalid")
            result.setdefault(canonical, _MappedSource(canonical))
        return result

    @staticmethod
    def _map_citations(
        message: dict[str, object],
        sources: dict[str, _MappedSource],
    ) -> None:
        if message.get("role") != "assistant" or message.get("status") != "completed":
            _reject("message_invalid")
        content = message.get("content")
        if not isinstance(content, list) or type(content) is not list:
            _reject("message_content_invalid")
        if not 1 <= len(content) <= _MAX_CONTENT_ITEMS:
            _reject("message_content_invalid")
        total_text_bytes = 0
        total_annotations = 0
        for part in content:
            if (
                not isinstance(part, dict)
                or type(part) is not dict
                or part.get("type") != "output_text"
            ):
                _reject("message_content_type_invalid")
            _require_registered_fields(part, _OUTPUT_TEXT_FIELDS)
            text = part.get("text")
            annotations = part.get("annotations")
            if (
                not isinstance(text, str)
                or type(text) is not str
                or not isinstance(annotations, list)
                or type(annotations) is not list
            ):
                _reject("message_content_invalid")
            try:
                text_bytes = text.encode("utf-8", errors="strict")
            except UnicodeError:
                _reject("message_content_invalid")
            total_text_bytes += len(text_bytes)
            if total_text_bytes > _MAX_OUTPUT_TEXT_BYTES:
                _reject("message_content_invalid")
            if len(annotations) > _MAX_ANNOTATIONS:
                _reject("citation_count_invalid")
            total_annotations += len(annotations)
            if total_annotations > _MAX_ANNOTATIONS:
                _reject("citation_count_invalid")

            locations: list[tuple[int, int]] = []
            for annotation in annotations:
                if (
                    not isinstance(annotation, dict)
                    or type(annotation) is not dict
                    or annotation.get("type") != "url_citation"
                ):
                    _reject("citation_type_invalid")
                _require_registered_fields(annotation, _URL_CITATION_FIELDS)
                canonical = _canonical_url(
                    annotation.get("url"),
                    reason="citation_source_mismatch",
                )
                mapped = sources.get(canonical)
                if mapped is None:
                    _reject("citation_source_mismatch")
                start = annotation.get("start_index")
                end = annotation.get("end_index")
                if (
                    type(start) is not int
                    or type(end) is not int
                    or not 0 <= start < end <= len(text)
                ):
                    _reject("citation_location_invalid")
                title = _bounded_optional_title(annotation.get("title"))
                if mapped.title is not None and title is not None and mapped.title != title:
                    _reject("citation_title_conflict")
                if mapped.title is None and title is not None:
                    mapped.title = title
                fragment = text[start:end]
                try:
                    fragment_bytes = fragment.encode("utf-8", errors="strict")
                except UnicodeError:
                    _reject("citation_text_invalid")
                if len(fragment) > 2_048 or len(fragment_bytes) > _MAX_CITED_TEXT_BYTES:
                    _reject("citation_text_invalid")
                mapped.fragments.append(fragment)
                locations.append((start, end))

            locations.sort()
            if any(
                current[0] < previous[1]
                for previous, current in zip(locations, locations[1:], strict=False)
            ):
                _reject("citation_location_overlap")

    @staticmethod
    def _candidates(
        sources: dict[str, _MappedSource],
        *,
        observed_at: datetime,
    ) -> tuple[SearchSourceCandidate, ...]:
        result: list[SearchSourceCandidate] = []
        for mapped in sources.values():
            cited_text = "\n".join(mapped.fragments) if mapped.fragments else None
            if cited_text is not None:
                try:
                    cited_bytes = cited_text.encode("utf-8", errors="strict")
                except UnicodeError:
                    _reject("citation_text_invalid")
                if len(cited_text) > 2_048 or len(cited_bytes) > _MAX_CITED_TEXT_BYTES:
                    _reject("citation_text_invalid")
            result.append(
                SearchSourceCandidate(
                    schema_version="1.0",
                    source_url=mapped.url,
                    observed_at=observed_at,
                    title=mapped.title,
                    cited_text=cited_text,
                )
            )
        return tuple(result)


__all__ = ("SearchOutputRejected", "SearchOutputValidator")
