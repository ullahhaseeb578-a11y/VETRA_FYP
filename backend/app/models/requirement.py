from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.document import Document


class Requirement(Base):
    """Stores a requirement statement extracted from a validated SRS document (FR-10 to FR-12).

    Later-iteration fields (NLP attribute extraction, ML scenario category,
    verification flags, and human QA review status) are intentionally excluded
    from FYP-I (Iterations 1-2).
    """

    __tablename__ = "requirements"
    __table_args__ = (
        UniqueConstraint("document_id", "internal_id", name="uq_requirement_document_internal_id"),
        UniqueConstraint("document_id", "fingerprint", name="uq_requirement_document_fingerprint"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    internal_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source_id: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    document_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_location: Mapped[str] = mapped_column(String(120), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    document: Mapped["Document"] = relationship("Document", back_populates="requirements")
