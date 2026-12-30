from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer

ValidationStatusLiteral = Literal["accepted", "rejected"]
ExtractionStatusLiteral = Literal["extracted", "partial", "no_text", "failed"]


class SrsValidationMetrics(BaseModel):
    """Transparent metrics explaining the SRS content validation decision (FR-04)."""

    word_count: int
    segment_count: int
    requirement_candidate_count: int
    explicit_id_count: int
    srs_keyword_hits: int
    empty_pages: list[int] = Field(default_factory=list)
    failed_pages: list[int] = Field(default_factory=list)


class DocumentResponse(BaseModel):
    """Public metadata returned for an uploaded SRS document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    file_type: str
    file_size: int
    upload_date: datetime
    validation_status: str
    extraction_status: str
    status_message: str | None = None
    page_count: int | None = None
    requirement_count: int = 0
    requirements_extracted_at: datetime | None = None

    @field_serializer("upload_date", "requirements_extracted_at")
    def serialize_utc_datetime(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()


class DocumentTextResponse(BaseModel):
    """Readable extracted text returned for a validated document (FR-08)."""

    id: int
    original_filename: str
    file_type: str
    validation_status: str
    extraction_status: str
    status_message: str | None = None
    page_count: int | None = None
    extracted_text: str


class DocumentUploadResponse(BaseModel):
    message: str
    document: DocumentResponse
    validation_metrics: SrsValidationMetrics


class DocumentDeleteResponse(BaseModel):
    message: str
    id: int
    file_removed: bool


class DashboardStatsResponse(BaseModel):
    total_documents: int
    total_requirements: int
    max_file_size_mb: int
    counts_by_type: dict[str, int] = Field(default_factory=dict)
    counts_by_extraction_status: dict[str, int] = Field(default_factory=dict)
    recent_documents: list[DocumentResponse]
