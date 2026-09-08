from __future__ import annotations

import pytest
from tuntun_core.services.providers.output_pipeline import BoundedSentenceSegmenter


def test_sentence_segmenter_preserves_bilingual_sentence_boundaries() -> None:
    segmenter = BoundedSentenceSegmenter()

    assert segmenter.sentences(
        "Hello family. नमस्ते परिवार। How are you?",
        max_chars=20,
        max_segments=8,
    ) == (
        "Hello family.",
        "नमस्ते परिवार।",
        "How are you?",
    )


def test_sentence_segmenter_hard_splits_one_unbroken_bounded_token_without_loss() -> None:
    segmenter = BoundedSentenceSegmenter()

    assert segmenter.sentences(
        "abcdefghij",
        max_chars=4,
        max_segments=3,
    ) == ("abcd", "efgh", "ij")


def test_sentence_segmenter_splits_after_complete_devanagari_graphemes() -> None:
    segmenter = BoundedSentenceSegmenter()

    assert segmenter.sentences(
        "किखि",
        max_chars=2,
        max_segments=2,
    ) == ("कि", "खि")


def test_sentence_segmenter_does_not_split_a_devanagari_conjunct() -> None:
    segmenter = BoundedSentenceSegmenter()

    with pytest.raises(ValueError, match="^assistant output segment boundary$"):
        segmenter.sentences("क्षत्र", max_chars=2, max_segments=4)


def test_sentence_segmenter_rejects_instead_of_truncating_past_segment_cap() -> None:
    segmenter = BoundedSentenceSegmenter()

    with pytest.raises(ValueError, match="^assistant output segment limit$"):
        segmenter.sentences("abcdefghij", max_chars=3, max_segments=3)


@pytest.mark.parametrize("text", ["", "   ", "e\u0301"])
def test_sentence_segmenter_rejects_empty_or_non_nfc_text(text: str) -> None:
    with pytest.raises(ValueError, match="^assistant output text invalid$"):
        BoundedSentenceSegmenter().sentences(text, max_chars=16, max_segments=4)
