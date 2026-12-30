from pathlib import Path

from fastapi import APIRouter, Depends, Path as ApiPath, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.requirement import ProcessDocumentResponse, RequirementResponse
from app.services import document_service, requirement_service
from app.utils.file_utils import get_upload_dir

router = APIRouter(tags=["Requirements"])


@router.post(
    "/api/documents/{document_id}/process",
    response_model=ProcessDocumentResponse,
)
def process_document(
    document_id: int = ApiPath(..., ge=1),
    db: Session = Depends(get_db),
    upload_dir: Path = Depends(get_upload_dir),
) -> ProcessDocumentResponse:
    """Extract requirement statements from a validated SRS document (FR-09 to FR-12)."""
    return requirement_service.process_document_for_requirements(db, document_id, upload_dir)


@router.get(
    "/api/documents/{document_id}/requirements",
    response_model=list[RequirementResponse],
)
def read_document_requirements(
    document_id: int = ApiPath(..., ge=1),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[RequirementResponse]:
    """List extracted requirements belonging to a specific document."""
    document_service.get_document_by_id(db, document_id)
    return requirement_service.list_requirements(db, document_id=document_id, search=q)


@router.get(
    "/api/requirements",
    response_model=list[RequirementResponse],
)
def read_all_requirements(
    document_id: int | None = Query(default=None, ge=1),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[RequirementResponse]:
    """List extracted requirements across all uploaded documents."""
    return requirement_service.list_requirements(db, document_id=document_id, search=q)


@router.get(
    "/api/requirements/{requirement_id}",
    response_model=RequirementResponse,
)
def read_requirement_details(
    requirement_id: int = ApiPath(..., ge=1),
    db: Session = Depends(get_db),
) -> RequirementResponse:
    """Return read-only details for a single extracted requirement."""
    return requirement_service.get_requirement_by_id(db, requirement_id)
