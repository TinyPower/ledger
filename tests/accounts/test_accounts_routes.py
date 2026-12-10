from typing import Literal

from ledger.transactions.models import Transaction, TransactionRevision
from ledger.categories.models import Category, CategoryRevision
from ledger.types.models import Direction, Type, TypeRevision
from collections.abc import Generator
from datetime import UTC, datetime, timedelta, date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ledger.accounts.models import (
    Account,
    AccountCurrency,
    AccountKind,
    AccountRevision,
)
from ledger.accounts.routes import get_session
from ledger.config import settings
from ledger.db import Database
from routes import app

db = Database(settings.test_database_url)
NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"


def get_test_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


def revisions_for(account_id: str):
    client = TestClient(app)
    response = client.get(f"/accounts/{account_id}/revisions")
    assert response.status_code == 200
    return [
        {
            "changes": row["changes"],
            "recorded_at": datetime.fromisoformat(row["recorded_at"]),
        }
        for row in response.json()
    ]


app.dependency_overrides[get_session] = get_test_session


class TestAccountRoutes:
    @pytest.fixture(scope="function", autouse=True)
    def cleanup_accounts(self):
        yield
        with db.session() as session:
            session.execute(delete(Account))

    @staticmethod
    @pytest.mark.parametrize("account_kind", ["cash", "card", "bank", "brokerage"])
    def test_create_valid_account(account_kind):
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "name": "Test Account",
                "description": "This is a test account",
                "kind": account_kind,
                "currencies": ["USD"],
            },
        )

        assert response.status_code == 201

        result = response.json()
        assert result["name"] == "Test Account"
        assert result["description"] == "This is a test account"
        assert result["kind"] == account_kind
        assert result["currencies"] == ["USD"]
        assert "id" in result

        result_id = result["id"]
        response = client.get(f"/accounts/{result_id}")

        assert response.status_code == 200

        result = response.json()
        assert result["name"] == "Test Account"
        assert result["id"] == result_id
        assert result["kind"] == account_kind
        assert result["description"] == "This is a test account"
        assert result["currencies"] == ["USD"]

    @staticmethod
    @pytest.mark.parametrize("account_kind", ["cash", "card", "bank", "brokerage"])
    def test_create_rejected(account_kind):
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "description": "This is a test account",
                "kind": account_kind,
                "currencies": ["USD"],
            },
        )

        assert response.status_code == 422

        response = client.get("/accounts")
        assert response.status_code == 200
        assert response.json() == []

    @staticmethod
    def test_get_nonexistent_id():
        NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"

        client = TestClient(app)
        response = client.get(f"/accounts/{NON_EXISTENT_ID}")

        assert response.status_code == 404
        assert response.json() == {"detail": "Account not found"}

    @staticmethod
    def test_patch_nonexistent_id():
        NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"

        client = TestClient(app)
        response = client.patch(
            f"/accounts/{NON_EXISTENT_ID}", json={"name": "Updated Test Account"}
        )

        assert response.status_code == 404
        assert response.json() == {"detail": "Account not found"}

    @staticmethod
    def test_archive_nonexistent_id():
        NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"

        client = TestClient(app)
        response = client.post(f"/accounts/{NON_EXISTENT_ID}/archive")

        assert response.status_code == 404
        assert response.json() == {"detail": "Account not found"}

    @staticmethod
    @pytest.mark.parametrize("account_kind", ["cash", "card", "bank", "brokerage"])
    def test_query(account_kind):
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "name": "Test Account",
                "description": "This is a test account",
                "kind": account_kind,
                "currencies": ["USD"],
            },
        )
        assert response.status_code == 201
        account_id = response.json()["id"]

        response = client.get("/accounts")
        assert response.status_code == 200
        assert account_id in [account["id"] for account in response.json()]

    @staticmethod
    @pytest.mark.parametrize("account_kind", ["cash", "card", "bank", "brokerage"])
    def test_patch(account_kind):
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "name": "Test Account",
                "description": "This is a test account",
                "kind": account_kind,
                "currencies": ["USD"],
            },
        )
        assert response.status_code == 201
        account_id = response.json()["id"]

        response = client.patch(f"/accounts/{account_id}", json={"name": "Rent"})
        assert response.status_code == 200

        response = client.get(f"/accounts/{account_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Rent"
        assert result["currencies"] == ["USD"]
        assert result["kind"] == account_kind

        revision = revisions_for(account_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"name": {"old": "Test Account", "new": "Rent"}}
        recorded_at = revision["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    @pytest.mark.parametrize("account_kind", ["cash", "bank"])
    def test_patch_conflict(account_kind):
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "name": "Test Account",
                "description": "This is a test account",
                "kind": account_kind,
                "currencies": ["USD"],
            },
        )
        assert response.status_code == 201
        account_id = response.json()["id"]

        response = client.patch(
            f"/accounts/{account_id}", json={"currencies": ["USD", "EUR"]}
        )
        assert response.status_code == 422

        response = client.get(f"/accounts/{account_id}")
        assert response.status_code == 200
        assert response.json()["currencies"] == ["USD"]

        revision = revisions_for(account_id)
        assert len(revision) == 0

    @staticmethod
    @pytest.mark.parametrize("account_kind", ["cash", "card", "bank", "brokerage"])
    def test_archive(account_kind):
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "name": "Test Account",
                "description": "This is a test account",
                "kind": account_kind,
                "currencies": ["USD"],
            },
        )
        assert response.status_code == 201
        account_id = response.json()["id"]

        response = client.post(f"/accounts/{account_id}/archive")
        assert response.status_code == 200
        assert response.json() is True

        response = client.get(f"/accounts/{account_id}")
        result = response.json()
        assert result["archived"] is True

        revision = revisions_for(account_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"archived": {"old": False, "new": True}}
        recorded_at = revision["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    def test_revisions_two_edits():
        client = TestClient(app)
        response = client.post(
            "/accounts",
            json={
                "name": "Test Account",
                "description": "Test Account Description",
                "kind": "cash",
                "currencies": ["USD"],
            },
        )
        assert response.status_code == 201
        account_id = response.json()["id"]

        response = client.patch(
            f"/accounts/{account_id}",
            json={
                "name": "Test Account Updated",
            },
        )
        assert response.status_code == 200

        response = client.patch(
            f"/accounts/{account_id}",
            json={
                "description": "Test Account Description Updated",
            },
        )
        assert response.status_code == 200

        revision = revisions_for(account_id)
        assert len(revision) == 2
        assert revision[0]["changes"] == {
            "name": {"old": "Test Account", "new": "Test Account Updated"}
        }
        assert revision[1]["changes"] == {
            "description": {
                "old": "Test Account Description",
                "new": "Test Account Description Updated",
            }
        }

    @staticmethod
    def test_revisions_non_existant_id():
        client = TestClient(app)

        response = client.get(f"/accounts/{NON_EXISTENT_ID}/revisions")
        assert response.status_code == 404
        assert response.json() == {"detail": "Account not found"}


class TestBalanceRoutes:
    @pytest.fixture(scope="function", autouse=True)
    def cleanup(self):
        yield
        with db.session() as session:
            session.execute(delete(TransactionRevision))
            session.execute(delete(Transaction))
            session.execute(delete(CategoryRevision))
            session.execute(delete(Category))
            session.execute(delete(TypeRevision))
            session.execute(delete(Type))
            session.execute(delete(AccountRevision))
            session.execute(delete(Account))

    @pytest.fixture
    def account_id(self):
        def make_account(
            currencies: list[str] | None = None,
            kind: Literal["bank", "cash", "card", "brokerage"] | None = None,
        ) -> str:
            codes = currencies if currencies is not None else ["USD"]
            if kind is None:
                kind = "cash" if len(codes) == 1 else "card"
            with db.session() as session:
                row = Account(
                    name="Test Account",
                    description="Test Account Description",
                    kind=AccountKind(kind),
                )
                session.add(row)
                session.flush()
                session.add_all(
                    AccountCurrency(account_id=row.id, code=code) for code in codes
                )
                return str(row.id)

        return make_account

    @pytest.fixture
    def type_id(self):
        def make_type(direction: Literal["income", "expense"] = "income") -> str:
            with db.session() as session:
                row = Type(
                    name="Test Types",
                    description="Test Description",
                    direction=Direction(direction),
                )
                session.add(row)
                session.flush()
                return str(row.id)

        return make_type

    @pytest.fixture
    def category_id(self):
        def make_category(
            direction: Literal["income", "expense"] = "expense",
        ) -> str:
            with db.session() as session:
                type_row = Type(
                    name="Test Types",
                    description="Test Description",
                    direction=Direction(direction),
                )
                session.add(type_row)
                session.flush()
                row = Category(name="Test Category", type_id=type_row.id)
                session.add(row)
                session.flush()
                return str(row.id)

        return make_category

    def test_account_balance_no_transactions(self, account_id):
        client = TestClient(app)
        created_id = account_id()
        response = client.get(f"/accounts/{created_id}/balance")
        assert response.status_code == 200
        assert response.json() == {}

    def test_account_balance_valid_transactions_single_currency(
        self, account_id, category_id
    ):
        client = TestClient(app)
        account = account_id()
        category_income = category_id("income")
        category_expense = category_id("expense")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category_income,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 1000,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201
        transaction_income = response.json()["id"]

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category_expense,
                "occurred_date": date(2026, 12, 2).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 200,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201
        transaction_expense = response.json()["id"]

        response = client.get(f"/transactions?account_id={account}")
        assert response.status_code == 200
        assert len(response.json()) == 2
        assert [row["id"] for row in response.json()] == [
            transaction_income,
            transaction_expense,
        ]

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 800}

    def test_account_balance_valid_transactions_one_voided(
        self, account_id, category_id
    ):
        client = TestClient(app)
        account = account_id()
        category_income = category_id("income")
        category_expense = category_id("expense")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category_income,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 1000,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201
        transaction_income = response.json()["id"]

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category_expense,
                "occurred_date": date(2026, 12, 2).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 200,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201
        transaction_expense = response.json()["id"]
        response = client.post(
            f"/transactions/{transaction_expense}/void",
            json={
                "reason_summary": "Test Void Reason",
                "reason_note": "Test Void Note",
            },
        )
        assert response.status_code == 200

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 1000}

    def test_account_balance_valid_transactions_multiple_currencies(
        self, account_id, category_id
    ):
        client = TestClient(app)
        account = account_id(["USD", "HKD"])
        category_income = category_id("income")
        category_expense = category_id("expense")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category_income,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 1000,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category_expense,
                "occurred_date": date(2026, 12, 2).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 200,
                "currency": "HKD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 1000, "HKD": -200}

    def test_account_balance_valid_transaction_multiple_accounts(
        self, account_id, category_id
    ):
        client = TestClient(app)

        account = account_id(["USD", "HKD"])
        account_other = account_id()

        category = category_id("income")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 1000,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.post(
            "/transactions",
            json={
                "account_id": account_other,
                "category_id": category,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 200,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 1000}

        response = client.get(f"/accounts/{account_other}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 200}

    def test_account_balance_invalid_account(self):
        client = TestClient(app)
        response = client.get(f"/accounts/{NON_EXISTENT_ID}/balance")
        assert response.status_code == 404
        assert response.json() == {"detail": "Account not found"}

    def test_account_patch_remove_nonzero_balance_currency(
        self, account_id, category_id
    ):
        client = TestClient(app)

        account = account_id(["USD", "HKD"])
        category = category_id("income")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 100,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 100}

        response = client.patch(f"/accounts/{account}", json={"currencies": ["HKD"]})
        assert response.status_code == 422
        assert response.json() == {
            "detail": "Cannot remove currency with non-zero balance"
        }

    def test_account_patch_remove_zero_balance_currency(self, account_id, category_id):
        client = TestClient(app)

        account = account_id(["USD", "HKD"])
        category = category_id("income")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 100,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 100}

        response = client.patch(f"/accounts/{account}", json={"currencies": ["USD"]})
        assert response.status_code == 200

        response = client.get(f"/accounts/{account}")
        assert response.status_code == 200
        assert response.json()["currencies"] == ["USD"]

        response = client.get(f"/accounts/{account}/revisions")
        assert response.status_code == 200
        assert len(response.json()) == 1
        revision = response.json()[0]
        assert revision["changes"] == {
            "currencies": {"old": ["HKD", "USD"], "new": ["USD"]}
        }

    def test_account_patch_add_currency(self, account_id, category_id):
        client = TestClient(app)

        account = account_id(["USD"], kind="card")
        category = category_id("income")

        response = client.post(
            "/transactions",
            json={
                "account_id": account,
                "category_id": category,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 100,
                "currency": "USD",
                "summary": "Test Summary",
            },
        )
        assert response.status_code == 201

        response = client.get(f"/accounts/{account}/balance")
        assert response.status_code == 200
        assert response.json() == {"USD": 100}

        response = client.patch(
            f"/accounts/{account}", json={"currencies": ["USD", "HKD"]}
        )
        assert response.status_code == 200

        response = client.get(f"/accounts/{account}")
        assert response.status_code == 200
        assert set(response.json()["currencies"]) == {"HKD", "USD"}

        response = client.get(f"/accounts/{account}/revisions")
        assert response.status_code == 200
        assert len(response.json()) == 1
        revision = response.json()[0]
        assert revision["changes"] == {
            "currencies": {"old": ["USD"], "new": ["HKD", "USD"]}
        }
