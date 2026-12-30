"""Read-only text extraction for PDF (PyMuPDF) and DOCX (python-docx) documents.

Preserves reading order, source locations, and detects empty/image-only ('no_text'),
partial extraction ('partial'), and failed extraction ('failed') outcomes per
FYP Report FR-06, FR-07, and Table 3.15.
"""

from dataclasses import dataclass, field
from pathlib import Path

import docx
import fitz  # PyMuPDF
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from fastapi import status

from app.errors import VetraAPIError


@dataclass(frozen=True)
class ExtractedSegment:
    """A single readable text block extracted from a PDF or DOCX document."""

    text: str
    source_location: str
    page_number: int | None = None
    block_type: str = "paragraph"


@dataclass(frozen=True)
class ExtractionResult:
    """Complete extraction outcome including status flags and readable full text."""

    extraction_status: str  # 'extracted' | 'partial' | 'no_text' | 'failed'
    segments: list[ExtractedSegment]
    full_text: str
    page_count: int | None = None
    empty_pages: list[int] = field(default_factory=list)
    failed_pages: list[int] = field(default_factory=list)
    message: str | None = None


def _format_page_list(pages: list[int]) -> str:
    if len(pages) <= 8:
        return ", ".join(str(p) for p in pages)
    return f"{', '.join(str(p) for p in pages[:8])}, and {len(pages) - 8} more"


def _build_full_text(segments: list[ExtractedSegment], file_type: str) -> str:
    """Render extracted segments into clean readable text with location markers (FR-08)."""
    if not segments:
        return ""

    if file_type.upper() == "PDF":
        parts: list[str] = []
        current_page: int | None = None
        for seg in segments:
            if seg.page_number is not None and seg.page_number != current_page:
                current_page = seg.page_number
                if parts:
                    parts.append("")
                parts.append(f"--- Page {current_page} ---")
            parts.append(seg.text)
        return "\n\n".join(p for p in parts if p is not None).strip()

    return "\n\n".join(seg.text for seg in segments).strip()


def extract_pdf(file_path: Path) -> ExtractionResult:
    """Extract readable text blocks from a PDF in reading order using PyMuPDF."""
    segments: list[ExtractedSegment] = []
    empty_pages: list[int] = []
    failed_pages: list[int] = []
    page_count = 0

    try:
        with fitz.open(str(file_path), filetype="pdf") as pdf_doc:
            if pdf_doc.needs_pass or pdf_doc.is_encrypted:
                raise VetraAPIError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password-protected or encrypted PDF documents cannot be opened.",
                    error_code="password_protected",
                    stage="extraction",
                )

            page_count = pdf_doc.page_count
            if page_count == 0:
                return ExtractionResult(
                    extraction_status="no_text",
                    segments=[],
                    full_text="",
                    page_count=0,
                    message="The PDF document contains no pages.",
                )

            for page_index in range(page_count):
                page_number = page_index + 1
                try:
                    page = pdf_doc.load_page(page_index)
                    blocks = page.get_text("blocks", sort=True) or []
                    page_has_text = False
                    block_num = 0

                    for block in blocks:
                        # (x0, y0, x1, y1, text, block_no, block_type)
                        if len(block) < 7 or block[6] != 0:
                            continue
                        raw_text = (block[4] or "").strip()
                        if not raw_text:
                            continue
                        page_has_text = True
                        block_num += 1
                        segments.append(
                            ExtractedSegment(
                                text=raw_text,
                                source_location=f"Page {page_number}, Paragraph {block_num}",
                                page_number=page_number,
                                block_type="paragraph",
                            )
                        )

                    if not page_has_text:
                        empty_pages.append(page_number)
                except Exception:
                    failed_pages.append(page_number)
    except VetraAPIError:
        raise
    except Exception as exc:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to extract text from the PDF document. The file may be corrupted.",
            error_code="extraction_failed",
            stage="extraction",
        ) from exc

    if not segments:
        if failed_pages:
            return ExtractionResult(
                extraction_status="failed",
                segments=[],
                full_text="",
                page_count=page_count,
                empty_pages=empty_pages,
                failed_pages=failed_pages,
                message=(
                    f"Text extraction failed for all {len(failed_pages)} page(s) in the PDF."
                ),
            )
        return ExtractionResult(
            extraction_status="no_text",
            segments=[],
            full_text="",
            page_count=page_count,
            empty_pages=empty_pages,
            message=(
                "No extractable text was found in this PDF (it may be scanned or image-only). "
                "OCR is not supported in this version."
            ),
        )

    full_text = _build_full_text(segments, "PDF")
    if failed_pages or empty_pages:
        notes: list[str] = []
        if failed_pages:
            notes.append(f"failed on page(s) {_format_page_list(failed_pages)}")
        if empty_pages:
            notes.append(
                f"no extractable text on page(s) {_format_page_list(empty_pages)}"
            )
        return ExtractionResult(
            extraction_status="partial",
            segments=segments,
            full_text=full_text,
            page_count=page_count,
            empty_pages=empty_pages,
            failed_pages=failed_pages,
            message=(
                f"Incomplete extraction: extracted {len(segments)} text block(s) across "
                f"{page_count - len(empty_pages) - len(failed_pages)}/{page_count} page(s); "
                f"{'; '.join(notes)}."
            ),
        )

    return ExtractionResult(
        extraction_status="extracted",
        segments=segments,
        full_text=full_text,
        page_count=page_count,
        message=f"Successfully extracted {len(segments)} text block(s) from {page_count} page(s).",
    )


def _iter_docx_body_items(document: docx.document.Document):
    """Yield Paragraph and Table objects in true document body order."""
    body = document.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, document)
        elif child.tag == qn("w:tbl"):
            yield Table(child, document)


def _paragraph_has_image(paragraph: Paragraph) -> bool:
    xml = paragraph._p.xml
    return "<w:drawing" in xml or "<w:pict" in xml or "<v:imagedata" in xml


def extract_docx(file_path: Path) -> ExtractionResult:
    """Extract paragraphs and tables from a DOCX in true reading order (read-only)."""
    segments: list[ExtractedSegment] = []
    skipped_image_blocks = 0
    paragraph_index = 0
    table_index = 0

    try:
        document = docx.Document(str(file_path))

        for item in _iter_docx_body_items(document):
            if isinstance(item, Paragraph):
                text = (item.text or "").strip()
                if not text:
                    if _paragraph_has_image(item):
                        skipped_image_blocks += 1
                    continue
                paragraph_index += 1
                segments.append(
                    ExtractedSegment(
                        text=text,
                        source_location=f"Paragraph {paragraph_index}",
                        page_number=None,
                        block_type="paragraph",
                    )
                )
            elif isinstance(item, Table):
                table_index += 1
                for row_index, row in enumerate(item.rows, start=1):
                    cells = [
                        " ".join(cell.text.strip().split())
                        for cell in row.cells
                    ]
                    unique_cells: list[str] = []
                    for cell_text in cells:
                        if not cell_text:
                            continue
                        if not unique_cells or unique_cells[-1] != cell_text:
                            unique_cells.append(cell_text)

                    row_text = " | ".join(unique_cells).strip()
                    if not row_text:
                        continue
                    segments.append(
                        ExtractedSegment(
                            text=row_text,
                            source_location=f"Table {table_index}, Row {row_index}",
                            page_number=None,
                            block_type="table_row",
                        )
                    )
    except VetraAPIError:
        raise
    except Exception as exc:
        raise VetraAPIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to extract text from the DOCX document. The file may be corrupted.",
            error_code="extraction_failed",
            stage="extraction",
        ) from exc

    if not segments:
        return ExtractionResult(
            extraction_status="no_text",
            segments=[],
            full_text="",
            page_count=None,
            message=(
                "No extractable text was found in this DOCX document."
                + (
                    f" ({skipped_image_blocks} embedded image block(s) cannot be read without OCR.)"
                    if skipped_image_blocks
                    else ""
                )
            ),
        )

    full_text = _build_full_text(segments, "DOCX")
    if skipped_image_blocks > 0:
        return ExtractionResult(
            extraction_status="partial",
            segments=segments,
            full_text=full_text,
            page_count=None,
            message=(
                f"Incomplete extraction: extracted {len(segments)} text block(s), but "
                f"{skipped_image_blocks} embedded image block(s) were skipped (OCR is not supported)."
            ),
        )

    return ExtractionResult(
        extraction_status="extracted",
        segments=segments,
        full_text=full_text,
        page_count=None,
        message=f"Successfully extracted {len(segments)} text block(s) from the DOCX document.",
    )


def extract_document(file_path: Path, file_type: str) -> ExtractionResult:
    """Dispatch text extraction based on stored document type (PDF or DOCX only)."""
    if not file_path.exists():
        raise VetraAPIError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored document file is missing from local storage.",
            error_code="file_missing",
            stage="extraction",
        )

    normalized_type = (file_type or "").upper()
    if normalized_type == "PDF":
        return extract_pdf(file_path)
    if normalized_type == "DOCX":
        return extract_docx(file_path)

    raise VetraAPIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Only PDF and DOCX documents can be processed.",
        error_code="unsupported_format",
        stage="extraction",
    )
