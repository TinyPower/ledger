from collections.abc import Generator
from datetime import datetime, UTC
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ledger.transactions.models import Transaction
from ledger.transactions.schemas import Transaction as TransactionSchema
from ledger.transactions.schemas import TransactionCreate, TransactionUpdate
from ledger.config import settings
from ledger.db import Database

from ledger.accounts.models import Account
from ledger.categories.models import Category
from ledger.transactions.models import Transaction

router = APIRouter(prefix="/transactions")
db = Database(settings.database_url)


def get_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("", response_model=TransactionSchema, status_code=201)
def transaction_create(transaction: TransactionCreate, session: SessionDep):
    account = (
        session.query(Account).filter(Account.id == transaction.account_id).first()
    )
    if account is None:
        raise HTTPException(status_code=422, detail="Account not found")
    if account.archived:
        raise HTTPException(status_code=422, detail="Account is archived")

    category = (
        session.query(Category).filter(Category.id == transaction.category_id).first()
    )
    if category is None:
        raise HTTPException(status_code=422, detail="Category not found")
    if category.archived:
        raise HTTPException(status_code=422, detail="Category is archived")

    row = Transaction(**transaction.model_dump(), recorded_at=datetime.now(UTC))
    session.add(row)
    session.flush()
    return row


@router.get("", response_model=list[TransactionSchema], status_code=200)
def transaction_get_al(session: SessionDep):
    return session.query(Transaction).all()


@router.get("/{id}", response_model=TransactionSchema, status_code=200)
def transaction_get_one(id: UUID, session: SessionDep):
    data = session.query(Transaction).filter(Transaction.id == id).first()
    if data is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return data


@router.patch("/{id}", response_model=TransactionSchema, status_code=200)
def transaction_edit(id: UUID, transaction: TransactionUpdate, session: SessionDep):
    row = session.query(Transaction).filter(Transaction.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found")

    changes = transaction.model_dump(exclude_unset=True)

    account_id = changes.get("account_id")
    if account_id is not None:
        account = session.query(Account).filter(Account.id == account_id).first()
        if account is None:
            raise HTTPException(status_code=422, detail="Account not found")
        if account.archived:
            raise HTTPException(status_code=422, detail="Account is archived")

    category_id = changes.get("category_id")
    if category_id is not None:
        category = session.query(Category).filter(Category.id == category_id).first()
        if category is None:
            raise HTTPException(status_code=422, detail="Category not found")
        if category.archived:
            raise HTTPException(status_code=422, detail="Category is archived")

    merged = {
        "account_id": row.account_id,
        "category_id": row.category_id,
        "occurred_date": row.occurred_date,
        "occurred_time": row.occurred_time,
        "occurred_timezone": row.occurred_timezone,
        "amount": row.amount,
        "currency": row.currency,
        "summary": row.summary,
        "note": row.note,
    }
    merged.update(changes)

    try:
        TransactionCreate.model_validate(merged)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    for key, value in merged.items():
        setattr(row, key, value)

    session.add(row)
    session.flush()
    return row


# @router.delete("/{id}", response_model=bool, status_code=200)
# def transaction_delete(id: UUID, session: SessionDep) -> bool:
#     row = session.query(Transaction).filter(Transaction.id == id).first()
#     if row is None:
#         return False
#
#     session.delete(row)
#     session.flush()
#     return True
