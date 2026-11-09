from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ledger.config import settings
from ledger.db import Database
from ledger.types.models import Type
from ledger.types.schemas import Type as TypeSchema
from ledger.types.schemas import TypeCreate, TypeUpdate

router = APIRouter(prefix="/types")
db = Database(settings.database_url)


def get_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("", response_model=list[TypeSchema], status_code=200)
def types_get_all(session: SessionDep):
    return session.query(Type).all()


@router.get("/{id}", response_model=TypeSchema, status_code=200)
def types_get(id: UUID, session: SessionDep):
    row = session.query(Type).filter(Type.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Type not found")
    return row


@router.post("", response_model=TypeSchema, status_code=201)
def types_create(types: TypeCreate, session: SessionDep):
    row = Type(**types.model_dump())
    session.add(row)
    session.flush()
    return row


@router.post("/{id}/archive", response_model=bool, status_code=200)
def types_archive(id: UUID, session: SessionDep):
    row = session.query(Type).filter(Type.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Type not found")
    row.archived = True
    session.add(row)
    session.flush()
    return True


@router.patch("/{id}", response_model=TypeSchema, status_code=200)
def types_edit(id: UUID, types: TypeUpdate, session: SessionDep):
    row = session.query(Type).filter(Type.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Type not found")
    changes = types.model_dump(exclude_unset=True)
    merged = {
        "name": row.name,
        "description": row.description,
        "direction": row.direction,
    }
    merged.update(changes)
    try:
        TypeCreate.model_validate(merged)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    for key, value in merged.items():
        setattr(row, key, value)
    session.add(row)
    session.flush()
    return row
