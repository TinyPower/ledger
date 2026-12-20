from collections.abc import Generator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ledger.config import settings
from ledger.db import Database
from ledger.types.models import Type, TypeRevision
from ledger.types.schemas import Type as TypeSchema
from ledger.types.schemas import TypeCreate, TypeUpdate
from ledger.types.schemas import TypeRevision as TypeRevisionSchema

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
    if not row.archived:
        session.add(
            TypeRevision(
                type_id=row.id,
                recorded_at=datetime.now(UTC),
                changes={"archived": {"old": False, "new": True}},
            )
        )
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
    current = {
        "name": row.name,
        "description": row.description,
        "direction": row.direction,
    }
    merged = current.copy()
    merged.update(changes)
    try:
        TypeCreate.model_validate(merged)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    changes_dict = {}
    for key, value in merged.items():
        old = current[key]
        new = value
        if old == new:
            continue
        changes_dict[key] = {"old": old, "new": new}
        setattr(row, key, value)
    if changes_dict:
        session.add(
            TypeRevision(
                type_id=row.id,
                recorded_at=datetime.now(UTC),
                changes=changes_dict,
            )
        )
    session.add(row)
    session.flush()
    return row


@router.get("/{id}/revisions", response_model=list[TypeRevisionSchema], status_code=200)
def types_get_revisions(id: UUID, session: SessionDep):
    row = session.query(Type).filter(Type.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Type not found")
    return (
        session.query(TypeRevision)
        .filter(TypeRevision.type_id == row.id)
        .order_by(TypeRevision.recorded_at)
        .all()
    )
