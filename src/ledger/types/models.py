import enum
import uuid

from sqlalchemy import Enum
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ledger.db import Base


class Direction(enum.StrEnum):
    income = "income"
    expense = "expense"


class Type(Base):
    __tablename__ = "types"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(nullable=False)
    direction: Mapped[Direction] = mapped_column(Enum(Direction), nullable=False)
    description: Mapped[str | None]
    archived: Mapped[bool] = mapped_column(default=False)
