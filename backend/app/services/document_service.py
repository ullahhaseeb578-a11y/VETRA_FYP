from pathlib import Path

from fastapi import UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_max_file_size_mb
from app.database.connection import handle_db_error
from app.errors import VetraAPIError
from app.models.document import EXTRACTION_STATUSES, SUPPORTED_FILE_TYPES, Document
from app.models.requirement import Requirement
from app.schemas.document import DocumentResponse, SrsValidationMetrics
from app.services.extraction_service import extract_document
from app.services.srs_validator import validate_srs_content
from app.utils.file_utils import resolve_safe_storage_path, stream_and_validate_upload


def to_document_response(document: Document, requirement_count: int = 0) -> DocumentResponse:
    return DocumentResponse(
        id=document.id,
        original_filename=document.original_filename,
        file_type=document.file_type,
        file_size=document.file_size,
        upload_date=document.upload_date,
        validation_status=document.validation_status,
        extraction_status=document.extraction_status,
        status_message=document.status_message,
        page_count=document.page_count,
        requirement_count=requirement_count,
        requirements_extracted_at=document.requirements_extracted_at,
    )


def _count_requirements_by_document(db: Session, document_ids: list[int]) -> dict[int, int]:
    if not document_ids:
        return {}
    rows = db.execute(
        select(Requirement.document_id, func.count(Requirement.id))
        .where(Requirement.document_id.in_(document_ids))
        .group_by(Requirement.document_id)
    ).all()
    return {int(doc_id): int(count) for doc_id, count in rows}


async def upload_document(
    db: Session,
    upload_file: UploadFile,
    upload_dir: Path,
) -> tuple[DocumentResponse, SrsValidationMetrics, str]:
    """Validate format/integrity, extract text, validate SRS content, and persist (FR-01 to FR-09)."""
    (
        original_filename,
        stored_filename,
        file_type,
        file_size,
        relative_path,
        target_path,
    ) = await stream_and_validate_upload(upload_file, upload_dir)

    try:
        extraction = extract_document(target_path, file_type)
        if extraction.extraction_status in {"no_text", "failed"}:
            target_path.unlink(missing_ok=True)
            raise VetraAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=extraction.message
                or "No readable text could be extracted from the uploaded document.",
                error_code="no_extractable_text"
                if extraction.extraction_status == "no_text"
                else "extraction_failed",
                stage="extraction",
            )

        validation = validate_srs_content(extraction)
        if not validation.is_valid:
            target_path.unlink(missing_ok=True)
            raise VetraAPIError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=validation.reason,
                error_code="non_srs_content",
                stage="srs_validation",
            )
    except VetraAPIError:
        target_path.unlink(missing_ok=True)
        raise

    document = Document(
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_type=file_type,
        file_size=file_size,
        file_path=relative_path,
        validation_status="accepted",
        extraction_status=extraction.extraction_status,
        status_message=validation.reason,
        page_count=extraction.page_count,
        extracted_text=extraction.full_text,
    )

    try:
        db.add(document)
        db.commit()
        db.refresh(document)
    except SQLAlchemyError as exc:
        db.rollback()
        target_path.unlink(missing_ok=True)
        raise handle_db_error(exc, "Failed to save document metadata to the database.") from exc

    metrics = SrsValidationMetrics(
        word_count=validation.word_count,
        segment_count=validation.segment_count,
        requirement_candidate_count=validation.requirement_candidate_count,
        explicit_id_count=validation.explicit_id_count,
        srs_keyword_hits=validation.srs_keyword_hits,
        empty_pages=validation.empty_pages,
        failed_pages=validation.failed_pages,
    )
    message = (
        "SRS document accepted with incomplete extraction warning. Review the extracted text."
        if extraction.extraction_status == "partial"
        else "SRS document validated and text extracted successfully."
    )
    return to_document_response(document, requirement_count=0), metrics, message


def list_documents(
    db: Session,
    search: str | None = None,
    file_type: str | None = None,
    extraction_status: str | None = None,
) -> list[DocumentResponse]:
    """Return uploaded documents ordered newest first with optional filters."""
    try:
        stmt = select(Document)
        if file_type:
            stmt = stmt.where(Document.file_type == file_type.upper())
        if extraction_status:
            stmt = stmt.where(Document.extraction_status == extraction_status.lower())
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(Document.original_filename).like(term),
                    func.lower(Document.file_type).like(term),
                )
            )
        stmt = stmt.order_by(Document.upload_date.desc(), Document.id.desc())
        documents = list(db.scalars(stmt).all())
        counts = _count_requirements_by_document(db, [doc.id for doc in documents])
        return [to_document_response(doc, counts.get(doc.id, 0)) for doc in documents]
    except SQLAlchemyError as exc:
        raise handle_db_error(exc, "Failed to retrieve documents from the database.") from exc


def get_document_by_id(db: Session, document_id: int) -> Document:
    """Return a single document ORM record by ID or raise 404 if not found."""
    try:
        document = db.get(Document, document_id)
    except SQLAlchemyError as exc:
        raise handle_db_error(exc, "Failed to retrieve document metadata from the database.") from exc

    if document is None:
        raise VetraAPIError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
            error_code="not_found",
            stage="lookup",
        )
    return document


def get_document_response_by_id(db: Session, document_id: int) -> DocumentResponse:
    document = get_document_by_id(db, document_id)
    try:
        req_count = (
            db.scalar(
                select(func.count(Requirement.id)).where(Requirement.document_id == document.id)
            )
            or 0
        )
    except SQLAlchemyError as exc:
        raise handle_db_error(exc, "Failed to retrieve document metadata from the database.") from exc
    return to_document_response(document, requirement_count=int(req_count))


def delete_document(db: Session, document_id: int, upload_dir: Path) -> tuple[int, bool]:
    """Delete a document record, its cascaded requirements, and its physical file safely."""
    document = get_document_by_id(db, document_id)

    try:
        target_path = resolve_safe_storage_path(upload_dir, document.stored_filename)
    except ValueError as exc:
        raise VetraAPIError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored file reference is invalid.",
            error_code="storage_error",
            stage="delete",
        ) from exc

    try:
        db.delete(document)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise handle_db_error(exc, "Failed to delete document record from the database.") from exc

    file_removed = False
    try:
        if target_path.exists():
            target_path.unlink()
            file_removed = True
    except OSError:
        file_removed = False

    return document_id, file_removed


def get_dashboard_stats(
    db: Session,
    recent_limit: int = 5,
) -> tuple[int, int, int, dict[str, int], dict[str, int], list[DocumentResponse]]:
    """Return document totals, requirement totals, per-type/status counts, and recent uploads."""
    try:
        total_count = int(db.scalar(select(func.count(Document.id))) or 0)
        total_requirements = int(db.scalar(select(func.count(Requirement.id))) or 0)

        type_rows = db.execute(
            select(Document.file_type, func.count(Document.id)).group_by(Document.file_type)
        ).all()
        counts_by_type = {file_type: 0 for file_type in SUPPORTED_FILE_TYPES}
        for file_type, count in type_rows:
            counts_by_type[str(file_type)] = int(count)

        status_rows = db.execute(
            select(Document.extraction_status, func.count(Document.id)).group_by(
                Document.extraction_status
            )
        ).all()
        counts_by_extraction_status = {st: 0 for st in EXTRACTION_STATUSES}
        for st, count in status_rows:
            counts_by_extraction_status[str(st)] = int(count)

        recent_stmt = (
            select(Document)
            .order_by(Document.upload_date.desc(), Document.id.desc())
            .limit(recent_limit)
        )
        recent_documents = list(db.scalars(recent_stmt).all())
        req_counts = _count_requirements_by_document(db, [doc.id for doc in recent_documents])
        recent_responses = [
            to_document_response(doc, req_counts.get(doc.id, 0)) for doc in recent_documents
        ]
        return (
            total_count,
            total_requirements,
            get_max_file_size_mb(),
            counts_by_type,
            counts_by_extraction_status,
            recent_responses,
        )
    except SQLAlchemyError as exc:
        raise handle_db_error(exc, "Failed to retrieve dashboard statistics.") from exc
