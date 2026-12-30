from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.requirement import Requirement

SUPPORTED_FILE_TYPES = ("PDF", "DOCX")
VALIDATION_STATUSES = ("accepted", "rejected")
EXTRACTION_STATUSES = ("extracted", "partial", "no_text", "failed")


class Document(Base):
    """Stores metadata, validation/extraction status, and extracted text for an SRS document.

    Aligns with FYP Report Table 3.24 (Logical Database Entities: Document).
    """

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "file_type IN ('PDF', 'DOCX')",
            name="ck_document_file_type",
        ),
        CheckConstraint("file_size > 0", name="ck_document_file_size_positive"),
        CheckConstraint(
            "validation_status IN ('accepted', 'rejected')",
            name="ck_document_validation_status",
        ),
        CheckConstraint(
            "extraction_status IN ('extracted', 'partial', 'no_text', 'failed')",
            name="ck_document_extraction_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    upload_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    validation_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="accepted"
    )
    extraction_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="extracted"
    )
    status_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirements_extracted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    requirements: Mapped[list["Requirement"]] = relationship(
        "Requirement",
        back_populates="document",
        cascade="all, delete-orphan",
    )
