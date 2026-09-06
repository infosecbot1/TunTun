from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser

from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.search.source_gate import ValidatedSearchSource

_MAX_EXCERPT_BYTES = 4_096
_MAX_TOTAL_EXCERPT_BYTES = 16_384
_MAX_SOURCES = 8
_BLOCKED_TAGS = frozenset(
    {
        "embed",
        "form",
        "iframe",
        "noscript",
        "object",
        "script",
        "style",
        "svg",
        "template",
    }
)
_SEPARATING_TAGS = frozenset(
    {
        "article",
        "blockquote",
        "br",
        "div",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "li",
        "p",
        "section",
        "table",
        "td",
        "th",
        "tr",
    }
)
_ANSI_ESCAPE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[@-_])")
_PROMPT_CONTROL_PATTERNS = (
    re.compile(r"\bignore\s+(?:(?:all|any)\s+)?(?:previous|prior|above)\s+instructions?\b"),
    re.compile(r"\b(?:system|developer|assistant)\s+(?:message|instructions?)\s*:"),
    re.compile(r"<\|(?:system|developer|assistant|tool)\|>"),
    re.compile(r"\[(?:/?inst|system|developer|assistant)\]"),
    re.compile(r"\byou\s+are\s+(?:chatgpt|an?\s+assistant)\b"),
)


class NormalizationRejected(ValueError):
    """Hostile provider text cannot cross into the second reasoning pass."""


@dataclass(frozen=True, slots=True)
class NormalizedSourceMaterial:
    source: ValidatedSearchSource
    normalized_text: str
    source_commitment: Commitment
    domain_commitment: Commitment
    text_commitment: Commitment


class _PlainTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[tuple[str, bool]] = []
        self._parts: list[str] = []

    @staticmethod
    def _locally_hidden(tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        values = {name.casefold(): value for name, value in attrs}
        style = (values.get("style") or "").replace(" ", "").casefold()
        return (
            tag in _BLOCKED_TAGS
            or "hidden" in values
            or (values.get("aria-hidden") or "").casefold() == "true"
            or "display:none" in style
            or "visibility:hidden" in style
        )

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized_tag = tag.casefold()
        inherited = self._stack[-1][1] if self._stack else False
        hidden = inherited or self._locally_hidden(normalized_tag, attrs)
        self._stack.append((normalized_tag, hidden))
        if not hidden and normalized_tag in _SEPARATING_TAGS:
            self._parts.append(" ")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized_tag = tag.casefold()
        inherited = self._stack[-1][1] if self._stack else False
        if (
            not inherited
            and not self._locally_hidden(normalized_tag, attrs)
            and normalized_tag in _SEPARATING_TAGS
        ):
            self._parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        normalized_tag = tag.casefold()
        match = next(
            (
                index
                for index in range(len(self._stack) - 1, -1, -1)
                if self._stack[index][0] == normalized_tag
            ),
            None,
        )
        if match is None:
            return
        hidden = self._stack[match][1]
        del self._stack[match:]
        if not hidden and normalized_tag in _SEPARATING_TAGS:
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._stack or not self._stack[-1][1]:
            self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def _contains_prompt_control(value: str) -> bool:
    folded = unicodedata.normalize("NFKC", value).casefold()
    return any(pattern.search(folded) is not None for pattern in _PROMPT_CONTROL_PATTERNS)


def _plain_text(value: str) -> str:
    if _contains_prompt_control(value):
        raise NormalizationRejected("prompt_control_framing")
    parser = _PlainTextExtractor()
    try:
        parser.feed(value)
        parser.close()
    except (UnicodeError, ValueError) as error:
        raise NormalizationRejected("markup_invalid") from error
    without_ansi = _ANSI_ESCAPE.sub("", parser.text())
    characters: list[str] = []
    for character in unicodedata.normalize("NFC", without_ansi):
        if character.isspace():
            characters.append(" ")
            continue
        if unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"}:
            continue
        characters.append(character)
    normalized = " ".join("".join(characters).split())
    if not normalized:
        raise NormalizationRejected("normalized_text_empty")
    if _contains_prompt_control(normalized):
        raise NormalizationRejected("prompt_control_framing")
    if len(normalized) > 2_048 or len(normalized.encode("utf-8")) > _MAX_EXCERPT_BYTES:
        raise NormalizationRejected("normalized_text_too_large")
    return normalized


class SourceNormalizer:
    def __init__(self, *, commitment_root: bytes, key_id: str) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("normalization commitment root must be 32 bytes")
        try:
            commit_private(commitment_root, key_id, "search.normalizer.validation", b"validation")
        except (TypeError, ValueError) as error:
            raise ValueError("normalization commitment key invalid") from error
        self._root = commitment_root
        self._key_id = key_id

    def normalize(self, source: ValidatedSearchSource) -> NormalizedSourceMaterial:
        if type(source) is not ValidatedSearchSource:
            raise TypeError("exact validated search source required")
        cited_text = source.candidate.cited_text
        if type(cited_text) is not str:
            raise NormalizationRejected("cited_text_missing")
        normalized_text = _plain_text(cited_text)
        return NormalizedSourceMaterial(
            source=source,
            normalized_text=normalized_text,
            source_commitment=commit_private(
                self._root,
                self._key_id,
                "search.source.url",
                source.canonical_url.encode("utf-8", errors="strict"),
            ),
            domain_commitment=commit_private(
                self._root,
                self._key_id,
                "search.source.domain",
                source.hostname.encode("ascii", errors="strict"),
            ),
            text_commitment=commit_private(
                self._root,
                self._key_id,
                "search.source.text",
                canonical_mapping_bytes(
                    {
                        "source_url": source.canonical_url,
                        "normalized_text": normalized_text,
                    }
                ),
            ),
        )

    def normalize_many(
        self,
        sources: tuple[ValidatedSearchSource, ...],
    ) -> tuple[NormalizedSourceMaterial, ...]:
        if (
            type(sources) is not tuple
            or not 1 <= len(sources) <= _MAX_SOURCES
            or any(type(source) is not ValidatedSearchSource for source in sources)
        ):
            raise TypeError("validated sources must be an exact bounded tuple")
        unique: dict[str, NormalizedSourceMaterial] = {}
        for source in sources:
            material = self.normalize(source)
            identity = material.source_commitment.value_b64
            previous = unique.get(identity)
            if previous is None:
                unique[identity] = material
            elif previous.text_commitment != material.text_commitment:
                raise NormalizationRejected("duplicate_source_conflict")
        ordered = tuple(sorted(unique.values(), key=lambda item: item.source.canonical_url))
        if sum(len(item.normalized_text.encode("utf-8")) for item in ordered) > (
            _MAX_TOTAL_EXCERPT_BYTES
        ):
            raise NormalizationRejected("normalized_text_total_too_large")
        return ordered


__all__ = (
    "NormalizationRejected",
    "NormalizedSourceMaterial",
    "SourceNormalizer",
)
