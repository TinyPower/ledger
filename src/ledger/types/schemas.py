from datetime import datetime
from typing import Literal, Self
from uuid import UUID

import pydantic
from pydantic import BaseModel, ConfigDict


class TypeCreate(BaseModel):
    name: str
    description: str | None = None
    direction: Literal["income", "expense"]

    @pydantic.model_validator(mode="after")
    def remove_whitespace_in_name(self) -> Self:
        self.name = self.name.strip()
        if self.name == "":
            raise ValueError("Type name cannot be empty.")
        return self


class Type(TypeCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    archived: bool = False


class TypeUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    direction: Literal["income", "expense"] | None = None

    @pydantic.model_validator(mode="after")
    def remove_whitespace_in_name(self) -> Self:
        if self.name is None:
            return self
        self.name = self.name.strip()
        if self.name == "":
            raise ValueError("Type name cannot be empty.")
        return self


class TypeRevision(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    type_id: UUID
    recorded_at: datetime
    changes: dict
