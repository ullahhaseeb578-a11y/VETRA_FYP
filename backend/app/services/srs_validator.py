"""Documented SRS content validation criteria for VETRA (FR-04, FR-05, Table 3.15).

Determines whether extracted readable text actually contains identifiable software
requirements — distinguishing non-SRS rejection from file-format or integrity errors.
No mandatory IEEE heading set is enforced (consistent with Report Table 3.34).
"""

import re
from dataclasses import dataclass

from app.services.extraction_service import ExtractionResult
from app.services.requirement_extractor import identify_requirements

WORD_RE = re.compile(r"[A-Za-z0-9]+")

SRS_KEYWORDS = (
    "software requirements specification",
    "functional requirements",
    "non-functional requirements",
    "system requirements",
    "user requirements",
    "business rules",
    "use case",
    "acceptance criteria",
    "precondition",
    "postcondition",
    "user story",
    "requirement",
    "stakeholder",
)

MIN_WORD_COUNT = 8


@dataclass(frozen=True)
class SrsValidationResult:
    """Outcome and auditable metrics of SRS content validation."""

    is_valid: bool
    reason: str
    word_count: int
    segment_count: int
    requirement_candidate_count: int
    explicit_id_count: int
    srs_keyword_hits: int
    empty_pages: list[int]
    failed_pages: list[int]


def validate_srs_content(extraction: ExtractionResult) -> SrsValidationResult:
    """Assess whether readable extracted document content qualifies as an SRS.

    Acceptance criteria:
    1. Readable text contains at least MIN_WORD_COUNT words.
    2. At least one identifiable software requirement statement is found
       (explicit ID like FR-001/REQ-010/NFR-01 or normative statement containing
       shall/must/should/will/required to/needs to/is expected to/cannot/may not).
    """
    words = WORD_RE.findall(extraction.full_text)
    word_count = len(words)
    lowered = extraction.full_text.lower()
    keyword_hits = sum(1 for kw in SRS_KEYWORDS if kw in lowered)

    candidates = identify_requirements(extraction.segments)
    candidate_count = len(candidates)
    explicit_id_count = sum(1 for c in candidates if c.source_id is not None)

    if word_count < MIN_WORD_COUNT:
        return SrsValidationResult(
            is_valid=False,
            reason=(
                "The document does not contain enough readable text to be validated as an SRS "
                f"(found {word_count} word(s); minimum required is {MIN_WORD_COUNT})."
            ),
            word_count=word_count,
            segment_count=len(extraction.segments),
            requirement_candidate_count=candidate_count,
            explicit_id_count=explicit_id_count,
            srs_keyword_hits=keyword_hits,
            empty_pages=list(extraction.empty_pages),
            failed_pages=list(extraction.failed_pages),
        )

    if candidate_count == 0:
        return SrsValidationResult(
            is_valid=False,
            reason=(
                "Document rejected as non-SRS: readable text was extracted, but no identifiable "
                "software requirements were found (expected explicit IDs such as FR-001/REQ-010 "
                "or normative statements using shall, must, should, will, or required to)."
            ),
            word_count=word_count,
            segment_count=len(extraction.segments),
            requirement_candidate_count=0,
            explicit_id_count=0,
            srs_keyword_hits=keyword_hits,
            empty_pages=list(extraction.empty_pages),
            failed_pages=list(extraction.failed_pages),
        )

    if extraction.extraction_status == "partial":
        reason = (
            f"Accepted as SRS with incomplete extraction warning ({candidate_count} requirement "
            f"statement(s) detected). {extraction.message or ''}"
        ).strip()
    else:
        reason = (
            f"Accepted as SRS: detected {candidate_count} identifiable requirement statement(s)"
            + (f" ({explicit_id_count} with explicit source IDs)." if explicit_id_count else ".")
        )

    return SrsValidationResult(
        is_valid=True,
        reason=reason,
        word_count=word_count,
        segment_count=len(extraction.segments),
        requirement_candidate_count=candidate_count,
        explicit_id_count=explicit_id_count,
        srs_keyword_hits=keyword_hits,
        empty_pages=list(extraction.empty_pages),
        failed_pages=list(extraction.failed_pages),
    )
