import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from uuid6 import uuid7

from ledger.db import Base


class AccountKind(enum.StrEnum):
    bank = "bank"
    cash = "cash"
    card = "card"
    brokerage = "brokerage"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str | None]
    kind: Mapped[AccountKind] = mapped_column(Enum(AccountKind, name="account_kind"))
    archived: Mapped[bool] = mapped_column(default=False)

    currencies: Mapped[list["AccountCurrency"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class AccountCurrency(Base):
    __tablename__ = "account_currencies"

    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    code: Mapped[str] = mapped_column(String(3), primary_key=True)

    account: Mapped["Account"] = relationship(back_populates="currencies")


class AccountRevision(Base):
    __tablename__ = "account_revisions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE")
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    changes: Mapped[dict] = mapped_column(JSONB, nullable=False)
