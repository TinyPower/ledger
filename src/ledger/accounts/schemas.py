from typing import Literal, Self
from uuid import UUID

import pydantic
from pydantic import BaseModel


class AccountCreate(BaseModel):
    name: str
    description: str | None = None
    kind: Literal["bank", "cash", "card", "brokerage"]
    currencies: set[str]

    @pydantic.model_validator(mode="after")
    def validate_currencies_count(self) -> Self:
        currencies_count = len(self.currencies)
        if self.kind in ("bank", "cash") and currencies_count != 1:
            raise ValueError("Bank and cash accounts can only have one currency.")
        elif self.kind in ("card", "brokerage") and currencies_count < 1:
            raise ValueError(
                "Card and brokerage accounts must have at least one currency."
            )
        return self

    @pydantic.model_validator(mode="after")
    def validate_currency_codes(self) -> Self:
        assert all(len(code) == 3 and code.isalpha() for code in self.currencies), (
            "Currencies must be 3-letter codes."
        )
        self.currencies = {code.upper() for code in self.currencies}
        return self

    @pydantic.model_validator(mode="after")
    def remove_whitespace_in_name(self) -> Self:
        self.name = self.name.strip()
        if self.name == "":
            raise ValueError("Account name cannot be empty.")
        return self


class Account(AccountCreate):
    id: UUID
    archived: bool = False
