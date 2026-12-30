from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_serializer


class RequirementResponse(BaseModel):
    """Public representation of an extracted requirement statement (FR-10 to FR-12)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    internal_id: str
    source_id: str | None = None
    document_id: int
    document_filename: str | None = None
    title: str
    source_text: str
    source_location: str
    created_at: datetime

    @field_serializer("created_at")
    def serialize_utc_datetime(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()


class ProcessDocumentResponse(BaseModel):
    """Outcome returned after running requirement extraction on a validated document."""

    status: Literal["completed", "no_requirements"]
    document_id: int
    extracted_count: int
    inserted_count: int
    skipped_duplicates: int
    message: str
    requirements: list[RequirementResponse]
