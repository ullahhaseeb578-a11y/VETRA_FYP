from app.services.extraction_service import ExtractedSegment
from app.services.requirement_extractor import (
    identify_requirements,
    split_into_candidates,
)


def test_identifies_sentences_starting_with_lowercase():
    segment = ExtractedSegment(
        text=(
            "The system shall save the student record. "
            "the system must validate the student record."
        ),
        source_location="Page 1, Paragraph 1",
    )

    candidates = identify_requirements([segment])

    assert len(candidates) == 2
    assert candidates[0].source_text == (
        "The system shall save the student record."
    )
    assert candidates[1].source_text == (
        "the system must validate the student record."
    )


def test_sentence_splitting_preserves_common_abbreviations():
    segment = ExtractedSegment(
        text=(
            "The system shall support formats such as e.g. PDF files. "
            "the system must validate uploaded files."
        ),
        source_location="Page 1, Paragraph 1",
    )

    sentences = split_into_candidates(segment)

    assert len(sentences) == 2
    assert "e.g." in sentences[0]
    assert "the system must validate uploaded files." == sentences[1]
