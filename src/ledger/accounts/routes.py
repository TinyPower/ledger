from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session, selectinload

from ledger.accounts.models import Account, AccountCurrency, AccountKind
from ledger.accounts.schemas import Account as AccountSchema
from ledger.accounts.schemas import AccountCreate, AccountUpdate
from ledger.config import settings
from ledger.db import Database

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
    merged = {
        "name": row.name,
        "description": row.description,
        "kind": row.kind,
        "currencies": {currency.code for currency in row.currencies},
    }
    merged.update(changes)
    try:
        AccountCreate.model_validate(merged)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    for key, value in changes.items():
        if key == "kind" and value is not None:
            value = AccountKind(value)
        if key == "currencies" and value is not None:
            value = [AccountCurrency(code=code) for code in value]
        setattr(row, key, value)
    session.add(row)
    session.flush()
    return row
