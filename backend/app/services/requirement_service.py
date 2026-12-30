import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.database.connection import handle_db_error
from app.errors import VetraAPIError
from app.models.requirement import Requirement
from app.schemas.requirement import ProcessDocumentResponse, RequirementResponse
from app.services.document_service import get_document_by_id
from app.services.extraction_service import extract_document
from app.services.requirement_extractor import identify_requirements
from app.utils.file_utils import resolve_safe_storage_path

INTERNAL_ID_RE = re.compile(r"^VETRA-(\d+)$")


def _to_response(req: Requirement, document_filename: str | None = None) -> RequirementResponse:
    filename = document_filename
    if filename is None and req.document is not None:
        filename = req.document.original_filename
    return RequirementResponse(
        id=req.id,
        internal_id=req.internal_id,
        source_id=req.source_id,
        document_id=req.document_id,
        document_filename=filename,
        title=req.title,
        source_text=req.source_text,
        source_location=req.source_location,
        created_at=req.created_at,
    )


def _next_internal_id_number(existing_internal_ids: set[str]) -> int:
    max_num = 0
    for code in existing_internal_ids:
        match = INTERNAL_ID_RE.match(code)
        if match:
            max_num = max(max_num, int(match.group(1)))
    return max_num + 1


def process_document_for_requirements(
    db: Session,
    document_id: int,
    upload_dir: Path,
) -> ProcessDocumentResponse:
    """Extract requirement statements from an accepted SRS document (FR-09 to FR-12)."""
    document = get_document_by_id(db, document_id)

    # FR-09: Prevent rejected or unreadable documents from entering requirement extraction.
    if document.validation_status != "accepted" or document.extraction_status not in {
        "extracted",
        "partial",
    }:
        raise VetraAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Rejected or unreadable documents cannot enter requirement extraction. "
                "Upload a valid SRS document with extractable text."
            ),
            error_code="document_not_eligible",
            stage="requirement_extraction",
        )

    try:
        file_path = resolve_safe_storage_path(upload_dir, document.stored_filename)
    except ValueError as exc:
        raise VetraAPIError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored file reference is invalid.",
            error_code="storage_error",
            stage="requirement_extraction",
        ) from exc

    extraction = extract_document(file_path, document.file_type)
    if extraction.extraction_status in {"no_text", "failed"}:
        document.extraction_status = extraction.extraction_status
        document.status_message = extraction.message
        try:
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            raise handle_db_error(exc, "Failed to update document extraction status.") from exc
        raise VetraAPIError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=extraction.message or "No readable text could be extracted from this document.",
            error_code="no_extractable_text"
            if extraction.extraction_status == "no_text"
            else "extraction_failed",
            stage="extraction",
        )

    candidates = identify_requirements(extraction.segments)

    try:
        existing_rows = list(
            db.scalars(select(Requirement).where(Requirement.document_id == document.id)).all()
        )
        existing_fingerprints = {row.fingerprint for row in existing_rows}
        existing_internal_ids = {row.internal_id.upper() for row in existing_rows}
        existing_source_ids = {
            row.source_id.upper() for row in existing_rows if row.source_id is not None
        }
        next_num = _next_internal_id_number(existing_internal_ids)

        inserted_count = 0
        skipped_duplicates = 0

        for candidate in candidates:
            if candidate.fingerprint in existing_fingerprints:
                skipped_duplicates += 1
                continue
            if candidate.source_id and candidate.source_id.upper() in existing_source_ids:
                skipped_duplicates += 1
                continue

            internal_id = f"VETRA-{next_num:03d}"
            next_num += 1

            req = Requirement(
                internal_id=internal_id,
                source_id=candidate.source_id.upper() if candidate.source_id else None,
                document_id=document.id,
                title=candidate.title,
                source_text=candidate.source_text,
                source_location=candidate.source_location,
                fingerprint=candidate.fingerprint,
            )
            db.add(req)
            existing_fingerprints.add(candidate.fingerprint)
            existing_internal_ids.add(internal_id)
            if candidate.source_id:
                existing_source_ids.add(candidate.source_id.upper())
            inserted_count += 1

        document.extraction_status = extraction.extraction_status
        document.extracted_text = extraction.full_text
        document.page_count = extraction.page_count
        document.requirements_extracted_at = datetime.now(timezone.utc)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise handle_db_error(exc, "Failed to save extracted requirements.") from exc

    all_doc_requirements = list_requirements(db, document_id=document.id)
    if inserted_count == 0 and skipped_duplicates == 0:
        return ProcessDocumentResponse(
            status="no_requirements",
            document_id=document.id,
            extracted_count=0,
            inserted_count=0,
            skipped_duplicates=0,
            message="Readable text was extracted, but no requirement statements matched the extraction criteria.",
            requirements=all_doc_requirements,
        )

    if inserted_count == 0:
        msg = f"No new requirements added ({skipped_duplicates} existing requirement(s) skipped)."
    elif skipped_duplicates > 0:
        msg = (
            f"Extracted {inserted_count} new requirement(s) and skipped "
            f"{skipped_duplicates} duplicate(s)."
        )
    else:
        msg = f"Extracted {inserted_count} requirement statement(s) from this document."

    if extraction.extraction_status == "partial":
        msg = f"{msg} Warning: document extraction was incomplete."

    return ProcessDocumentResponse(
        status="completed",
        document_id=document.id,
        extracted_count=len(candidates),
        inserted_count=inserted_count,
        skipped_duplicates=skipped_duplicates,
        message=msg,
        requirements=all_doc_requirements,
    )


def list_requirements(
    db: Session,
    document_id: int | None = None,
    search: str | None = None,
) -> list[RequirementResponse]:
    """List extracted requirements with optional document and text filters."""
    try:
        stmt = select(Requirement).options(joinedload(Requirement.document))
        if document_id is not None:
            stmt = stmt.where(Requirement.document_id == document_id)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(Requirement.internal_id).like(term),
                    func.lower(func.coalesce(Requirement.source_id, "")).like(term),
                    func.lower(Requirement.title).like(term),
                    func.lower(Requirement.source_text).like(term),
                    func.lower(Requirement.source_location).like(term),
                )
            )

        stmt = stmt.order_by(Requirement.document_id.desc(), Requirement.id.asc())
        rows = list(db.scalars(stmt).all())
        return [_to_response(row) for row in rows]
    except SQLAlchemyError as exc:
        raise handle_db_error(exc, "Failed to retrieve requirements from the database.") from exc


def get_requirement_by_id(db: Session, requirement_id: int) -> RequirementResponse:
    """Return a single extracted requirement with its source document filename."""
    try:
        stmt = (
            select(Requirement)
            .options(joinedload(Requirement.document))
            .where(Requirement.id == requirement_id)
        )
        req = db.scalar(stmt)
    except SQLAlchemyError as exc:
        raise handle_db_error(exc, "Failed to retrieve requirement details.") from exc

    if req is None:
        raise VetraAPIError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requirement not found.",
            error_code="not_found",
            stage="lookup",
        )
    return _to_response(req)
