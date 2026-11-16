import uuid

from sqlalchemy import ForeignKey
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
