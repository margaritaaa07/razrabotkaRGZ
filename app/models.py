import uuid
from datetime import datetime
from sqlalchemy import (
    String, Numeric, Boolean, DateTime, Text, ForeignKey,
    CheckConstraint, Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ReturnRequest(Base):
    __tablename__ = "return_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('created', 'on_review', 'needs_revision', 'approved', "
            "'warehouse_done', 'accounting_done', 'completed', 'rejected', 'expired', 'cancelled')",
            name="ck_return_requests_status",
        ),
        Index("ix_return_requests_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        default=datetime.utcnow, onupdate=datetime.utcnow,
    )

    # Поля предметной области
    order_number: Mapped[str] = mapped_column(String(64), nullable=False)
    return_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    documents_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Флаги параллельных ветвей
    warehouse_received: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    accounting_refunded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    history = relationship(
        "ReturnRequestHistory", back_populates="request", cascade="all, delete-orphan"
    )


class ReturnRequestHistory(Base):
    __tablename__ = "return_request_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("return_requests.id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    request = relationship("ReturnRequest", back_populates="history")