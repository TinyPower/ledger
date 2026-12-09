from collections.abc import Generator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ledger.categories.models import Category, CategoryRevision
from ledger.categories.schemas import Category as CategorySchema
from ledger.categories.schemas import CategoryCreate, CategoryUpdate
from ledger.categories.schemas import CategoryRevision as CategoryRevisionSchema
from ledger.config import settings
from ledger.db import Database
from ledger.types.models import Type

router = APIRouter(prefix="/categories")
db = Database(settings.database_url)


def get_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("", response_model=CategorySchema, status_code=201)
def category_create(category: CategoryCreate, session: SessionDep):
    type_row = session.query(Type).filter(Type.id == category.type_id).first()
    if type_row is None:
        raise HTTPException(status_code=422, detail="Type not found")
    if type_row.archived:
        raise HTTPException(status_code=422, detail="Type is archived")
    data = Category(**category.model_dump())
    session.add(data)
    session.flush()
    return data


@router.get("", response_model=list[CategorySchema], status_code=200)
def category_get_all(session: SessionDep):
    return session.query(Category).all()


@router.get("/{id}", response_model=CategorySchema, status_code=200)
def category_get(id: UUID, session: SessionDep):
    data = session.query(Category).filter(Category.id == id).first()
    if data is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return data


@router.post("/{id}/archive", response_model=bool, status_code=200)
def category_archive(id: UUID, session: SessionDep):
    data = session.query(Category).filter(Category.id == id).first()
    if data is None:
        raise HTTPException(status_code=404, detail="Category not found")
    if not data.archived:
        session.add(
            CategoryRevision(
                category_id=id,
                recorded_at=datetime.now(UTC),
                changes={"archived": {"old": False, "new": True}},
            )
        )
    data.archived = True
    session.flush()
    return True


@router.patch("/{id}", response_model=CategorySchema, status_code=200)
def category_edit(id: UUID, category: CategoryUpdate, session: SessionDep):
    row = session.query(Category).filter(Category.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Category not found")
    changes = category.model_dump(exclude_unset=True)
    type_id = changes.get("type_id")
    if type_id is not None:
        type_row = session.query(Type).filter(Type.id == type_id).first()
        if type_row is None:
            raise HTTPException(status_code=422, detail="Type not found")
        if type_row.archived:
            raise HTTPException(status_code=422, detail="Type is archived")

    current = {
        "name": row.name,
        "description": row.description,
        "type_id": row.type_id,
        "cashback_eligibility": row.cashback_eligibility,
    }
    merged = current.copy()
    merged.update(changes)

    try:
        CategoryCreate.model_validate(merged)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    diff = {}
    for key, value in changes.items():
        old = current[key]
        if old == value:
            continue
        if key == "type_id":
            diff[key] = {"old": str(old), "new": str(value)}
        else:
            diff[key] = {"old": old, "new": value}
        setattr(row, key, value)
    if diff:
        session.add(
            CategoryRevision(
                category_id=id,
                recorded_at=datetime.now(UTC),
                changes=diff,
            )
        )
    session.add(row)
    session.flush()
    return row


@router.get(
    "/{id}/revisions", response_model=list[CategoryRevisionSchema], status_code=200
)
def category_get_revisions(id: UUID, session: SessionDep) -> list[CategoryRevision]:
    row = session.query(Category).filter(Category.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return (
        session.query(CategoryRevision)
        .filter(CategoryRevision.category_id == id)
        .order_by(CategoryRevision.recorded_at)
        .all()
    )
