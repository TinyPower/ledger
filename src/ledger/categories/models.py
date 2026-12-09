import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ledger.db import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str | None]
    cashback_eligibility: Mapped[bool] = mapped_column(default=False)
    type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("types.id"), nullable=False)
    archived: Mapped[bool] = mapped_column(default=False)


class CategoryRevision(Base):
    __tablename__ = "category_revisions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    changes: Mapped[dict] = mapped_column(JSONB, nullable=False)
