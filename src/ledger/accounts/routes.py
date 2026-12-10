from collections.abc import Generator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import case, func
from sqlalchemy.orm import Session, selectinload

from ledger.accounts.models import (
    Account,
    AccountCurrency,
    AccountKind,
    AccountRevision,
)
from ledger.accounts.schemas import Account as AccountSchema
from ledger.accounts.schemas import AccountCreate, AccountUpdate
from ledger.accounts.schemas import AccountRevision as AccountRevisionSchema
from ledger.categories.models import Category
from ledger.config import settings
from ledger.db import Database
from ledger.transactions.models import Transaction
from ledger.types.models import Direction, Type

router = APIRouter(prefix="/accounts")
db = Database(settings.database_url)


def get_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("", response_model=AccountSchema, status_code=201)
def account_create(account: AccountCreate, session: SessionDep):
    row = Account(
        name=account.name,
        description=account.description,
        kind=AccountKind(account.kind),
        currencies=[AccountCurrency(code=code) for code in account.currencies],
    )
    session.add(row)
    session.flush()
    return row


@router.get("", response_model=list[AccountSchema], status_code=200)
def account_get_all(session: SessionDep):
    return session.query(Account).options(selectinload(Account.currencies)).all()


@router.get("/{id}", response_model=AccountSchema, status_code=200)
def account_get(id: UUID, session: SessionDep):
    row = (
        session.query(Account)
        .options(selectinload(Account.currencies))
        .filter(Account.id == id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return row


@router.post("/{id}/archive", response_model=bool, status_code=200)
def account_archive(id: UUID, session: SessionDep):
    row = session.query(Account).filter(Account.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")
    if not row.archived:
        session.add(
            AccountRevision(
                account_id=row.id,
                recorded_at=datetime.now(UTC),
                changes={"archived": {"old": False, "new": True}},
            )
        )
    row.archived = True
    session.add(row)
    session.flush()
    return True


@router.patch("/{id}", response_model=AccountSchema, status_code=200)
def account_edit(id: UUID, account: AccountUpdate, session: SessionDep):
    row = (
        session.query(Account)
        .options(selectinload(Account.currencies))
        .filter(Account.id == id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")
    changes = account.model_dump(exclude_unset=True)
    current = {
        "name": row.name,
        "description": row.description,
        "kind": row.kind,
        "currencies": {currency.code for currency in row.currencies},
    }

    if "currencies" in changes:
        removed_currencies = {currency.code for currency in row.currencies} - set(
            changes["currencies"]
        )
        balances = account_get_balance(row.id, session)
        for code in removed_currencies:
            if balances.get(code, 0) != 0:
                raise HTTPException(
                    status_code=422,
                    detail="Cannot remove currency with non-zero balance",
                )

    merged = current.copy()
    merged.update(changes)
    try:
        AccountCreate.model_validate(merged)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    diff = {}
    for key, value in changes.items():
        old = current[key]
        new = set(value) if key == "currencies" else value
        if old == new:
            continue
        if key == "currencies":
            diff[key] = {
                "old": sorted(old) if old is not None else [],
                "new": sorted(new),
            }
            value = [AccountCurrency(code=code) for code in value]
        elif key == "kind":
            diff[key] = {"old": old, "new": value}
            value = AccountKind(value)
        else:
            diff[key] = {"old": old, "new": value}
        setattr(row, key, value)
    if diff:
        session.add(
            AccountRevision(
                account_id=row.id, recorded_at=datetime.now(UTC), changes=diff
            )
        )
    session.add(row)
    session.flush()
    return row


@router.get(
    "/{id}/revisions", response_model=list[AccountRevisionSchema], status_code=200
)
def account_get_revisions(id: UUID, session: SessionDep) -> list[AccountRevision]:
    row = (
        session.query(Account)
        .options(selectinload(Account.currencies))
        .filter(Account.id == id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")

    return (
        session.query(AccountRevision)
        .filter(AccountRevision.account_id == id)
        .order_by(AccountRevision.recorded_at)
        .all()
    )


@router.get("/{id}/balance", response_model=dict[str, int], status_code=200)
def account_get_balance(id: UUID, session: SessionDep) -> dict[str, int]:
    row = session.query(Account).filter(Account.id == id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")
    signed_amount = case(
        (Type.direction == Direction.income, Transaction.amount),
        else_=-Transaction.amount,
    )
    rows = (
        session.query(Transaction.currency, func.sum(signed_amount))
        .select_from(Transaction)
        .join(Category, Category.id == Transaction.category_id)
        .join(Type, Type.id == Category.type_id)
        .filter(
            Transaction.account_id == id,
            Transaction.voided.is_(False),
        )
        .group_by(Transaction.currency)
        .all()
    )
    return {currency: amount for currency, amount in rows}
