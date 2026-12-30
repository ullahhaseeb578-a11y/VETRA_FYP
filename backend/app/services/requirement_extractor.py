"""Local rule-based requirement identification for VETRA Iteration 2 (FR-10 to FR-12).

Identifies requirement statements, preserves exact source text and any explicit source ID,
and computes a normalized SHA-256 fingerprint for deduplication within a document.

Later-iteration responsibilities (NLP attribute extraction, ML scenario classification,
and QA review status) are intentionally excluded from FYP-I.
"""

import hashlib
import re
from dataclasses import dataclass

from app.services.extraction_service import ExtractedSegment

# Match explicit requirement identifiers such as FR-001, NFR-02, REQ_003, BR-10, UC-4, SR-01, UR-02
EXPLICIT_ID_RE = re.compile(
    r"^(?:\[\s*)?(?P<id>(?:NFR|FR|REQ|BR|UC|SR|UR|SYS|FUNC)[-_]?\d{1,5})(?:\s*\])?\s*[:\-–—.|]?\s*",
    re.IGNORECASE,
)

BULLET_PREFIX_RE = re.compile(r"^\s*(?:[•●▪◦\-*]|\d+(?:\.\d+)*[.)])\s+")
WHITESPACE_RE = re.compile(r"\s+")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TOKEN_RE = re.compile(r"[a-z0-9]+")
TOC_LINE_RE = re.compile(r"\.{3,}\s*\d+\s*$")

# Protect common abbreviations before splitting sentences.
ABBREVIATIONS = (
    "e.g.",
    "i.e.",
    "etc.",
    "vs.",
    "fig.",
    "sec.",
    "no.",
    "mr.",
    "mrs.",
    "dr.",
    "ref.",
    "vol.",
    "ch.",
)
_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[(])")

# Normative requirement obligation patterns.
OBLIGATION_PATTERNS = re.compile(
    r"\b(?:shall(?:\s+not)?|must(?:\s+not)?|should(?:\s+not)?|will(?:\s+not)?|"
    r"required\s+to|needs?\s+to|is\s+expected\s+to|cannot|may\s+not)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RequirementCandidate:
    """A candidate requirement statement identified from extracted document text."""

    source_id: str | None
    title: str
    source_text: str
    source_location: str
    fingerprint: str


def clean_text(raw: str) -> str:
    """Normalize whitespace, smart quotes, dashes, and strip control characters."""
    text = CONTROL_RE.sub("", raw or "")
    text = (
        text.replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    return WHITESPACE_RE.sub(" ", text).strip()


def compute_fingerprint(text: str) -> str:
    """Compute a normalized SHA-256 fingerprint for deduplication within a document."""
    normalized = " ".join(TOKEN_RE.findall(text.lower()))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _split_sentences(chunk: str) -> list[str]:
    """Split text into sentences while preserving common abbreviations."""
    protected = chunk
    placeholders: dict[str, str] = {}
    for index, abbr in enumerate(ABBREVIATIONS):
        token = f"__ABBR_{index}__"
        pattern = re.compile(re.escape(abbr), re.IGNORECASE)
        if pattern.search(protected):
            protected = pattern.sub(token, protected)
            placeholders[token] = abbr

    parts = _SENTENCE_BOUNDARY_RE.split(protected)
    restored: list[str] = []
    for part in parts:
        text = part
        for token, abbr in placeholders.items():
            text = text.replace(token, abbr)
        cleaned = clean_text(text)
        if cleaned:
            restored.append(cleaned)
    return restored


def split_into_candidates(segment: ExtractedSegment) -> list[str]:
    """Split a text block into sentence/line candidates while keeping table rows intact."""
    if segment.block_type == "table_row":
        cleaned = clean_text(segment.text)
        return [cleaned] if cleaned else []

    raw_lines = segment.text.splitlines()
    merged_chunks: list[str] = []
    for line in raw_lines:
        cleaned_line = clean_text(line)
        if not cleaned_line:
            continue
        if TOC_LINE_RE.search(cleaned_line):
            continue
        if EXPLICIT_ID_RE.match(cleaned_line) or BULLET_PREFIX_RE.match(line):
            merged_chunks.append(cleaned_line)
        elif merged_chunks and not merged_chunks[-1].endswith((".", "!", "?", ":")):
            merged_chunks[-1] = f"{merged_chunks[-1]} {cleaned_line}"
        else:
            merged_chunks.append(cleaned_line)

    sentences: list[str] = []
    for chunk in merged_chunks:
        sentences.extend(_split_sentences(chunk))
    return sentences


def extract_explicit_id(text: str) -> tuple[str | None, str]:
    """Extract a leading requirement ID (e.g., FR-001) and return (source_id, body)."""
    match = EXPLICIT_ID_RE.match(text)
    if not match:
        return None, text
    code = match.group("id").upper()
    remainder = text[match.end() :].strip()
    if remainder.startswith("|"):
        remainder = remainder.lstrip("|").strip()
    return code, remainder


def derive_title(body_text: str) -> str:
    """Build a concise human-readable title without mutating source_text."""
    cleaned = BULLET_PREFIX_RE.sub("", body_text).strip()
    if cleaned.endswith("."):
        cleaned = cleaned[:-1].strip()
    if not cleaned:
        return "Extracted Requirement"
    if len(cleaned) <= 80:
        return cleaned
    cut = cleaned[:77].rsplit(" ", 1)[0].strip()
    return f"{cut}..." if cut else f"{cleaned[:77]}..."


def is_requirement_candidate(raw_text: str, body_text: str, source_id: str | None) -> bool:
    """Decide whether a sentence or table row is an identifiable software requirement."""
    if TOC_LINE_RE.search(raw_text):
        return False

    cleaned_body = BULLET_PREFIX_RE.sub("", body_text).strip()
    if not cleaned_body:
        return False

    # Skip pure headings like "ID | Requirement Description" or "Functional Requirements:"
    if cleaned_body.endswith(":"):
        return False

    if source_id:
        # Require at least a short meaningful description after the explicit ID.
        return len(cleaned_body) >= 12

    if len(cleaned_body) < 20:
        return False

    # Avoid table headers without obligations
    lowered = cleaned_body.lower()
    if lowered in {"id | requirement description", "id | description", "id | requirement"}:
        return False

    return bool(OBLIGATION_PATTERNS.search(cleaned_body))


def identify_requirements(segments: list[ExtractedSegment]) -> list[RequirementCandidate]:
    """Identify requirement candidates across extracted document segments (FR-10 to FR-12)."""
    results: list[RequirementCandidate] = []
    seen_fingerprints: set[str] = set()
    seen_source_ids: set[str] = set()

    for segment in segments:
        for raw_candidate in split_into_candidates(segment):
            source_text = clean_text(raw_candidate)
            no_bullet = BULLET_PREFIX_RE.sub("", source_text).strip()
            source_id, body = extract_explicit_id(no_bullet)
            effective_body = body if (source_id and body) else no_bullet

            if not is_requirement_candidate(source_text, effective_body, source_id):
                continue

            fingerprint = compute_fingerprint(effective_body)
            if not fingerprint or fingerprint in seen_fingerprints:
                continue
            if source_id and source_id in seen_source_ids:
                continue

            seen_fingerprints.add(fingerprint)
            if source_id:
                seen_source_ids.add(source_id)

            results.append(
                RequirementCandidate(
                    source_id=source_id,
                    title=derive_title(effective_body),
                    source_text=source_text,
                    source_location=segment.source_location,
                    fingerprint=fingerprint,
                )
            )

    return results
