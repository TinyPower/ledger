import datetime
from typing import Self
from uuid import UUID

import pydantic
from pydantic import BaseModel, ConfigDict


class CategoryCreate(BaseModel):
    name: str
    description: str | None = None
    type_id: UUID
    cashback_eligibility: bool = False

    @pydantic.model_validator(mode="after")
    def remove_whitespace_in_name(self) -> Self:
        self.name = self.name.strip()
        if self.name == "":
            raise ValueError("Name cannot be empty")
        return self


class Category(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    archived: bool = False


class CategoryUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    type_id: UUID | None = None
    cashback_eligibility: bool | None = None

    @pydantic.model_validator(mode="after")
    def remove_whitespace_in_name(self) -> Self:
        if self.name is not None:
            self.name = self.name.strip()
            if self.name == "":
                raise ValueError("Name cannot be empty")
        return self


class CategoryRevision(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category_id: UUID
    recorded_at: datetime.datetime
    changes: dict
