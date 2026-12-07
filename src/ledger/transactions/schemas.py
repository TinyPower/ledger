from datetime import UTC, date, datetime, time
from typing import Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pydantic
from pydantic import BaseModel, ConfigDict


class TransactionCreate(BaseModel):
    account_id: UUID
    category_id: UUID
    occurred_date: date
    occurred_time: time | None = None
    occurred_timezone: str
    amount: int
    currency: str
    summary: str
    note: str | None = None

    @pydantic.model_validator(mode="after")
    def validate_currency_code(self) -> Self:
        assert len(self.currency) == 3 and self.currency.isalpha()
        self.currency = self.currency.upper()
        return self

    @pydantic.field_validator("occurred_timezone")
    @classmethod
    def validate_occurred_timezone(cls, value: str):
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError(f"Invalid timezone for occurred_timezone: {value}")
        return value

    @pydantic.model_validator(mode="after")
    def refuse_future_occurred(self) -> Self:
        zone = ZoneInfo(self.occurred_timezone)
        now = datetime.now(zone)
        if self.occurred_time is None:
            if self.occurred_date > now.date():
                raise ValueError("occurred_date cannot be in the future")
        else:
            occurred = datetime.combine(
                self.occurred_date, self.occurred_time, tzinfo=zone
            )
            if occurred > now:
                raise ValueError(
                    "occurred_date and occurred_time cannot be in the future"
                )
        return self


class Transaction(TransactionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recorded_at: datetime


class TransactionUpdate(BaseModel):
    account_id: UUID | None = None
    category_id: UUID | None = None
    occurred_date: date | None = None
    occurred_time: time | None = None
    occurred_timezone: str | None = None
    amount: int | None = None
    currency: str | None = None
    summary: str | None = None
    note: str | None = None

    @pydantic.model_validator(mode="after")
    def validate_currency_code(self) -> Self:
        if self.currency is not None:
            assert len(self.currency) == 3 and self.currency.isalpha()
            self.currency = self.currency.upper()
        return self

    @pydantic.field_validator("occurred_timezone")
    @classmethod
    def validate_occurred_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError(f"Invalid timezone for occurred_timezone: {value}")
        return value
