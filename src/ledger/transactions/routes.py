from collections.abc import Generator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ledger.accounts.models import Account
from ledger.categories.models import Category
from ledger.config import settings
from ledger.db import Database
from ledger.transactions.models import RevisionAction, Transaction, TransactionRevision
from ledger.transactions.schemas import (
    Transaction as TransactionSchema,
)
from ledger.transactions.schemas import (
    TransactionCreate,
    TransactionUpdate,
    TransactionVoid,
)
from ledger.transactions.schemas import TransactionRevision as TransactionRevisionSchema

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
    currency_codes = {currency.code for currency in account.currencies}
    if transaction.currency not in currency_codes:
        raise HTTPException(status_code=422, detail="Currency not in account")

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
def transaction_get_all(
    session: SessionDep, account_id: UUID | None = None, category_id: UUID | None = None
):
    query = session.query(Transaction)
    if account_id is not None:
        query = query.filter(Transaction.account_id == account_id)
    if category_id is not None:
        query = query.filter(Transaction.category_id == category_id)
    return query.all()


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

    saved = TransactionSchema.model_validate(row)
    current = saved.model_dump(exclude={"id", "recorded_at", "voided"})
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

    merged = current.copy()
    merged.update(changes)

    try:
        updated = TransactionCreate.model_validate(merged)
        account = (
            session.query(Account).filter(Account.id == updated.account_id).first()
        )
        if account is None:
            raise HTTPException(status_code=422, detail="Account not found")
        currency_code = {currency.code for currency in account.currencies}
        if updated.currency not in currency_code:
            raise HTTPException(status_code=422, detail="Currency not in account")
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    before = saved.model_dump(mode="json", exclude={"id", "recorded_at", "voided"})
    after = updated.model_dump(mode="json", exclude={"id", "recorded_at", "voided"})

    diff = {
        key: {"old": before[key], "new": after[key]}
        for key in merged
        if before[key] != after[key]
    }

    if diff:
        session.add(
            TransactionRevision(
                transaction_id=row.id,
                recorded_at=datetime.now(UTC),
                action=RevisionAction.edit,
                changes=diff,
            )
        )

    for key in diff:
        setattr(row, key, getattr(updated, key))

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


@router.post("/{id}/void", response_model=bool, status_code=200)
def transaction_void(id: UUID, session: SessionDep, void: TransactionVoid) -> bool:
    row = session.query(Transaction).filter(Transaction.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if row.voided:
        raise HTTPException(status_code=422, detail="Transaction already voided")
    row.voided = True
    session.add(
        TransactionRevision(
            transaction_id=id,
            recorded_at=datetime.now(UTC),
            action=RevisionAction.void,
            reason_summary=void.reason_summary,
            reason_note=void.reason_note,
            changes={"voided": {"old": False, "new": True}},
        )
    )
    session.add(row)
    session.flush()
    return True


@router.get(
    "/{id}/revisions", response_model=list[TransactionRevisionSchema], status_code=200
)
def transaction_get_revisions(
    id: UUID, session: SessionDep
) -> list[TransactionRevision]:
    row = session.query(Transaction).filter(Transaction.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return (
        session.query(TransactionRevision)
        .filter(TransactionRevision.transaction_id == id)
        .order_by(TransactionRevision.recorded_at)
        .all()
    )
