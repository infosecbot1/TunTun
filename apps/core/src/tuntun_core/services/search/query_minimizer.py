from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_CONTROL_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Zl", "Zp"})
_SECRET_PATTERNS = (
    re.compile(r"\b(?:sk|pk|rk|pat|ghp|gho|ghu|ghs|AIza)[A-Za-z0-9_\-]{8,}\b"),
    re.compile(r"\b(?:password|passphrase|secret|credential|token)\b", re.IGNORECASE),
)
_STABLE_IDENTIFIER_PATTERNS = (
    re.compile(r"\b[0-9]{4}-[0-9]{4}-[0-9]{4}\b"),
    re.compile(r"\b(?:subject|profile|household|child)-[A-Za-z0-9_\-]{2,}\b", re.IGNORECASE),
)
_CHILD_OR_BIOMETRIC_TERMS = re.compile(
    r"\b(?:child|kid|k2|n1|school|face|voice|biometric|template|aadhaar|ssn)\b",
    re.IGNORECASE,
)


class QueryMinimizationDenied(ValueError):
    pass


def _normalized(value: str) -> str:
    if type(value) is not str:
        raise QueryMinimizationDenied("query fragment must be text")
    return unicodedata.normalize("NFC", value).strip()


def _contains_control(value: str) -> bool:
    return any(unicodedata.category(character) in _CONTROL_CATEGORIES for character in value)


def _material_terms(values: Iterable[str]) -> tuple[str, ...]:
    terms = []
    for item in values:
        if type(item) is not str:
            raise QueryMinimizationDenied("private term must be text")
        normalized = _normalized(item)
        if len(normalized) >= 3:
            terms.append(normalized.casefold())
    return tuple(terms)


class QueryMinimizer:
    def __init__(self, *, allowed_household_terms: frozenset[str]) -> None:
        self._allowed_household_terms = frozenset(
            _normalized(term).casefold() for term in allowed_household_terms
        )

    def minimize(
        self,
        *,
        current_question: str,
        previous_turn_text: str,
        private_memory_fragments: tuple[str, ...],
        stable_identifiers: tuple[str, ...],
        secrets: tuple[str, ...],
    ) -> str:
        candidate = _normalized(current_question)
        if not candidate or len(candidate) > 512:
            raise QueryMinimizationDenied("query length invalid")
        if _contains_control(candidate):
            raise QueryMinimizationDenied("query contains control characters")
        casefolded = candidate.casefold()
        for pattern in (*_SECRET_PATTERNS, *_STABLE_IDENTIFIER_PATTERNS):
            if pattern.search(candidate):
                raise QueryMinimizationDenied("query contains private identifier")
        if _CHILD_OR_BIOMETRIC_TERMS.search(candidate):
            raise QueryMinimizationDenied("query contains child or biometric category")
        private_terms = _material_terms(private_memory_fragments + stable_identifiers + secrets)
        previous = _normalized(previous_turn_text).casefold()
        if previous and (previous in casefolded or casefolded in previous):
            raise QueryMinimizationDenied("query contains previous-turn text")
        for term in private_terms:
            if term in self._allowed_household_terms:
                continue
            if term in casefolded:
                raise QueryMinimizationDenied("query contains private fragment")
        return candidate
