from pathlib import Path

from fastapi import APIRouter, Depends, File, Path as ApiPath, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.document import (
    DashboardStatsResponse,
    DocumentDeleteResponse,
    DocumentResponse,
    DocumentTextResponse,
    DocumentUploadResponse,
)
from app.services import document_service
from app.utils.file_utils import get_upload_dir

router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_srs_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    upload_dir: Path = Depends(get_upload_dir),
) -> DocumentUploadResponse:
    """Upload, validate (format, integrity & SRS content), and extract text from a PDF or DOCX."""
    doc_response, metrics, message = await document_service.upload_document(db, file, upload_dir)
    return DocumentUploadResponse(
        message=message,
        document=doc_response,
        validation_metrics=metrics,
    )


@router.get("/stats", response_model=DashboardStatsResponse)
def read_dashboard_stats(
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Return document totals, requirement totals, per-type/status counts, and recent uploads."""
    (
        total_documents,
        total_requirements,
        max_file_size_mb,
        counts_by_type,
        counts_by_extraction_status,
        recent_documents,
    ) = document_service.get_dashboard_stats(db, limit)
    return DashboardStatsResponse(
        total_documents=total_documents,
        total_requirements=total_requirements,
        max_file_size_mb=max_file_size_mb,
        counts_by_type=counts_by_type,
        counts_by_extraction_status=counts_by_extraction_status,
        recent_documents=recent_documents,
    )


@router.get("", response_model=list[DocumentResponse])
def read_documents(
    q: str | None = Query(default=None),
    file_type: str | None = Query(default=None),
    extraction_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    """List uploaded SRS documents ordered newest first."""
    return document_service.list_documents(
        db,
        search=q,
        file_type=file_type,
        extraction_status=extraction_status,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def read_document_details(
    document_id: int = ApiPath(..., ge=1),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    """Return metadata and extraction status for a single SRS document."""
    return document_service.get_document_response_by_id(db, document_id)


@router.get("/{document_id}/text", response_model=DocumentTextResponse)
def read_document_extracted_text(
    document_id: int = ApiPath(..., ge=1),
    db: Session = Depends(get_db),
) -> DocumentTextResponse:
    """Return the readable extracted text for a validated SRS document (FR-08)."""
    doc = document_service.get_document_by_id(db, document_id)
    return DocumentTextResponse(
        id=doc.id,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        validation_status=doc.validation_status,
        extraction_status=doc.extraction_status,
        status_message=doc.status_message,
        page_count=doc.page_count,
        extracted_text=doc.extracted_text or "",
    )


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
def remove_document(
    document_id: int = ApiPath(..., ge=1),
    db: Session = Depends(get_db),
    upload_dir: Path = Depends(get_upload_dir),
) -> DocumentDeleteResponse:
    """Delete an uploaded SRS document, its linked requirements, and its local file."""
    deleted_id, file_removed = document_service.delete_document(db, document_id, upload_dir)
    message = (
        "Document deleted successfully."
        if file_removed
        else "Document record deleted; physical file was already missing."
    )
    return DocumentDeleteResponse(
        message=message,
        id=deleted_id,
        file_removed=file_removed,
    )
