import enum
import uuid
from datetime import date, datetime, time

from sqlalchemy import DateTime, Enum, ForeignKey, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ledger.db import Base


class RevisionAction(enum.StrEnum):
    edit = "edit"
    void = "void"


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid7, nullable=False
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("accounts.id"), nullable=False
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id"), nullable=False
    )
    occurred_date: Mapped[date] = mapped_column(nullable=False)
    occurred_time: Mapped[time | None]
    occurred_timezone: Mapped[str] = mapped_column(nullable=False)
    amount: Mapped[int] = mapped_column(nullable=False)
    currency: Mapped[str] = mapped_column(nullable=False)
    summary: Mapped[str] = mapped_column(nullable=False)
    note: Mapped[str | None]
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    voided: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )


class TransactionRevision(Base):
    __tablename__ = "transaction_revisions"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid7, nullable=False
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    changes: Mapped[dict] = mapped_column(JSONB, nullable=False)
    action: Mapped[RevisionAction] = mapped_column(
        Enum(RevisionAction, name="revision_action"), nullable=False
    )
    reason_summary: Mapped[str | None]
    reason_note: Mapped[str | None]
