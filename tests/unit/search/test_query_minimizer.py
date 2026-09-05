from __future__ import annotations

import pytest
from tuntun_core.services.search.query_minimizer import QueryMinimizationDenied, QueryMinimizer


def test_query_minimizer_returns_only_current_minimal_fragment() -> None:
    minimizer = QueryMinimizer(allowed_household_terms=frozenset({"Tuntun"}))
    assert (
        minimizer.minimize(
            current_question="What changed in Tuntun pricing today?",
            previous_turn_text="Last time we discussed a private trip to Mumbai.",
            private_memory_fragments=("private trip to Mumbai",),
            stable_identifiers=("subject-123",),
            secrets=("sk-live-redacted",),
        )
        == "What changed in Tuntun pricing today?"
    )


@pytest.mark.parametrize(
    "candidate",
    (
        "What did my child say about school today?",
        "Search for Aadhaar 1234-5678-9012",
        "Find face template details",
        "Use the previous turn: private trip to Mumbai",
        "token sk-live-redacted status",
    ),
)
def test_query_minimizer_rejects_private_stable_child_or_previous_turn_terms(
    candidate: str,
) -> None:
    minimizer = QueryMinimizer(allowed_household_terms=frozenset())
    with pytest.raises(QueryMinimizationDenied):
        minimizer.minimize(
            current_question=candidate,
            previous_turn_text="private trip to Mumbai",
            private_memory_fragments=("private trip to Mumbai",),
            stable_identifiers=("1234-5678-9012",),
            secrets=("sk-live-redacted",),
        )


def test_query_minimizer_rejects_control_characters_and_overlong_output() -> None:
    minimizer = QueryMinimizer(allowed_household_terms=frozenset())
    with pytest.raises(QueryMinimizationDenied, match="control"):
        minimizer.minimize(
            current_question="news\u202e hidden",
            previous_turn_text="",
            private_memory_fragments=(),
            stable_identifiers=(),
            secrets=(),
        )
    with pytest.raises(QueryMinimizationDenied, match="length"):
        minimizer.minimize(
            current_question="x" * 513,
            previous_turn_text="",
            private_memory_fragments=(),
            stable_identifiers=(),
            secrets=(),
        )
