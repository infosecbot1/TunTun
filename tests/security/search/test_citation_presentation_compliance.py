from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from tuntun_core.services.search.citation_compliance import (
    CitationPresentationComplianceRequired,
    CitationPresentationComplianceStore,
    CitationPresentationReviewRecord,
)

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


def record(**overrides) -> CitationPresentationReviewRecord:
    values = {
        "provider": "openai",
        "purpose": "web_search",
        "documentation_sha256": "d" * 64,
        "terms_sha256": "e" * 64,
        "behavior": "visible_local_inspection_copy_only",
        "decision": "accepted_copy_only_compliant",
        "accepted_at": NOW - timedelta(hours=1),
        "expires_at": NOW + timedelta(hours=1),
        "review_version": "citation-review-v1",
    }
    values.update(overrides)
    return CitationPresentationReviewRecord(**values)


def test_current_accepted_copy_only_review_is_returned() -> None:
    store = CitationPresentationComplianceStore()
    current = record()
    store.replace(current)
    assert store.require_current("openai", "web_search", NOW) == current


@pytest.mark.parametrize(
    "decision",
    ("unclear", "expired", "changed", "direct_navigation_required"),
)
def test_non_accepted_copy_only_review_disables_search(decision: str) -> None:
    store = CitationPresentationComplianceStore()
    store.replace(record(decision=decision))
    with pytest.raises(CitationPresentationComplianceRequired, match=decision):
        store.require_current("openai", "web_search", NOW)


def test_expired_review_disables_search_even_when_decision_was_accepted() -> None:
    store = CitationPresentationComplianceStore()
    store.replace(record(expires_at=NOW - timedelta(seconds=1)))
    with pytest.raises(CitationPresentationComplianceRequired, match="expired"):
        store.require_current("openai", "web_search", NOW)


def test_review_record_binds_exact_copy_only_behavior() -> None:
    with pytest.raises(ValidationError):
        record(behavior="direct_navigation")
