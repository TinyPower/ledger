from collections.abc import Generator
from datetime import UTC, datetime, timedelta, date
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ledger.accounts.models import Account, AccountCurrency, AccountKind
from ledger.categories.models import Category
from ledger.config import settings
from ledger.db import Database
from ledger.transactions.models import Transaction, RevisionAction
from ledger.transactions.routes import get_session
from ledger.types.models import Direction, Type
from routes import app

db = Database(settings.test_database_url)
NON_EXISTENT_UUID = "00000000-0000-0000-0000-000000000000"


def get_test_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


app.dependency_overrides[get_session] = get_test_session


class TestTransactionRoutes:
    @pytest.fixture(scope="function", autouse=True)
    def cleanup_transactions(self):
        yield
        with db.session() as session:
            session.execute(delete(Transaction))
            session.execute(delete(Category))
            session.execute(delete(Type))
            session.execute(delete(Account))

    @pytest.fixture
    def account_id(self):
        with db.session() as session:
            row = Account(name="Test Account", kind=AccountKind.cash)
            session.add(row)
            session.flush()
            session.add(AccountCurrency(account_id=row.id, code="USD"))
            session.add(AccountCurrency(account_id=row.id, code="HKD"))
            return str(row.id)

    @pytest.fixture
    def other_account_id(self):
        with db.session() as session:
            row = Account(name="Test Account", kind=AccountKind.cash)
            session.add(row)
            session.flush()
            session.add(AccountCurrency(account_id=row.id, code="USD"))
            return str(row.id)

    @pytest.fixture
    def category_id(self):
        with db.session() as session:
            type_row = Type(name="Test Type", direction=Direction.expense)
            session.add(type_row)
            session.flush()
            row = Category(name="Test Category", type_id=type_row.id)
            session.add(row)
            session.flush()
            return str(row.id)

    @pytest.fixture
    def other_category_id(self):
        with db.session() as session:
            type_row = Type(name="Test Type", direction=Direction.expense)
            session.add(type_row)
            session.flush()
            row = Category(name="Test Category", type_id=type_row.id)
            session.add(row)
            session.flush()
            return str(row.id)

    class TestTransactionCreate:
        def test_create_valid_transaction(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": date(2026, 12, 1).isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            assert response.json()["voided"] is False
            transaction_id = str(response.json()["id"])

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            result = response.json()

            assert result["account_id"] == account_id
            assert result["category_id"] == category_id
            assert result["occurred_date"] == date(2026, 12, 1).isoformat()
            assert result["occurred_timezone"] == "Asia/Hong_Kong"
            assert result["amount"] == 100
            assert result["currency"] == "USD"
            assert result["summary"] == "Test Summary"
            assert result["voided"] is False

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_create_invalid_transaction_invalid_account(self, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": NON_EXISTENT_UUID,
                    "category_id": category_id,
                    "occurred_date": datetime.now(UTC).date().isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Account not found"}

        def test_create_invalid_transaction_invalid_category(self, account_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": NON_EXISTENT_UUID,
                    "occurred_date": datetime.now(UTC).date().isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Category not found"}

        def test_create_invalid_transaction_archived_account(
            self, account_id, category_id
        ):
            with db.session() as session:
                row = session.get(Account, account_id)
                assert row is not None
                row.archived = True

            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(UTC).date().isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Account is archived"}

        def test_create_invalid_transaction_archived_category(
            self, account_id, category_id
        ):
            with db.session() as session:
                row = session.get(Category, category_id)
                assert row is not None
                row.archived = True

            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(UTC).date().isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Category is archived"}

        def test_create_invalid_transaction_future_date(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": (
                        datetime.now(ZoneInfo("Asia/Hong_Kong")) + timedelta(days=1)
                    )
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 422

        def test_create_invalid_transaction_wrong_currency(
            self, other_account_id, category_id
        ):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": other_account_id,
                    "category_id": category_id,
                    "occurred_date": date(2026, 12, 1).isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "EUR",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Currency not in account"}

    class TestTransactionGet:
        def test_get_valid_transaction_id(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": (
                        datetime.now(ZoneInfo("Asia/Hong_Kong")).date().isoformat()
                    ),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            result = response.json()
            assert result["account_id"] == account_id
            assert result["category_id"] == category_id
            assert result["occurred_date"] == (
                datetime.now(ZoneInfo("Asia/Hong_Kong")).date().isoformat()
            )
            assert result["occurred_timezone"] == "Asia/Hong_Kong"
            assert result["amount"] == 100
            assert result["currency"] == "USD"
            assert result["summary"] == "Test Summary"

        def test_get_invalid_transaction_id(self):
            client = TestClient(app)
            response = client.get(f"/transactions/{NON_EXISTENT_UUID}")
            assert response.status_code == 404
            assert response.json() == {"detail": "Transaction not found"}

        def test_get_invalid_transaction_non_uuid(self):
            client = TestClient(app)
            response = client.get("/transactions/invalid_uuid")
            assert response.status_code == 422

        def test_get_valid_transaction_full(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.get("/transactions")
            assert response.status_code == 200
            assert len(response.json()) == 1
            result = response.json()[0]

            assert result["id"] == transaction_id
            assert result["account_id"] == account_id
            assert result["category_id"] == category_id
            assert (
                result["occurred_date"]
                == datetime.now(ZoneInfo("Asia/Hong_Kong")).date().isoformat()
            )
            assert result["occurred_timezone"] == "Asia/Hong_Kong"
            assert result["amount"] == 100
            assert result["currency"] == "USD"
            assert result["summary"] == "Test Summary"

        def test_get_valid_transaction_full_two_accounts(
            self, account_id, other_account_id, category_id, other_category_id
        ):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_1 = response.json()["id"]

            response = client.post(
                "/transactions",
                json={
                    "account_id": other_account_id,
                    "category_id": other_category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 200,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_2 = response.json()["id"]

            response = client.get("/transactions")
            assert response.status_code == 200
            assert len(response.json()) == 2
            assert {row["id"] for row in response.json()} == {
                transaction_1,
                transaction_2,
            }

            response = client.get(
                "/transactions", params={"account_id": other_account_id}
            )
            assert response.status_code == 200
            assert len(response.json()) == 1
            assert {row["id"] for row in response.json()} == {transaction_2}

            response = client.get("/transactions", params={"category_id": category_id})
            assert response.status_code == 200
            assert len(response.json()) == 1
            assert {row["id"] for row in response.json()} == {transaction_1}

            response = client.get(
                "/transactions",
                params={"account_id": account_id, "category_id": other_category_id},
            )
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_get_invalid_transaction_full_non_uuid(self):
            client = TestClient(app)

            response = client.get("/transactions", params={"account_id": "not_a_uuid"})
            assert response.status_code == 422

            response = client.get("/transactions", params={"category_id": "not_a_uuid"})
            assert response.status_code == 422

        def test_get_valid_transaction_full_empty_account(self, account_id):
            client = TestClient(app)

            response = client.get("/transactions", params={"account_id": account_id})
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_get_valid_transaction_full_empty_category(self, category_id):
            client = TestClient(app)

            response = client.get("/transactions", params={"category_id": category_id})
            assert response.status_code == 200
            assert len(response.json()) == 0

    class TestTransactionsPatch:
        @pytest.mark.parametrize(
            "patched_field",
            [
                "account_id",
                "category_id",
                "occurred_date",
                "occurred_timezone",
                "amount",
                "currency",
                "summary",
            ],
        )
        def test_patch_valid_transaction(
            self,
            patched_field,
            account_id,
            other_account_id,
            category_id,
            other_category_id,
        ):
            fields = [
                "account_id",
                "category_id",
                "occurred_date",
                "occurred_timezone",
                "amount",
                "currency",
                "summary",
            ]
            client = TestClient(app)
            original_data = {
                "account_id": account_id,
                "category_id": category_id,
                "occurred_date": date(2026, 11, 1).isoformat(),
                "occurred_timezone": "Asia/Hong_Kong",
                "amount": 100,
                "currency": "USD",
                "summary": "Test Summary",
            }
            response = client.post(
                "/transactions",
                json=original_data,
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            changes = {
                "account_id": other_account_id,
                "category_id": other_category_id,
                "occurred_date": date(2026, 12, 1).isoformat(),
                "occurred_timezone": "Europe/Helsinki",
                "amount": 200,
                "currency": "HKD",
                "summary": "Test Summary Edited",
            }

            response = client.patch(
                f"/transactions/{transaction_id}",
                json={patched_field: changes[patched_field]},
            )
            assert response.status_code == 200

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200

            result = response.json()
            for key in fields:
                if key == patched_field:
                    assert result[key] == changes[patched_field]
                else:
                    assert result[key] == original_data[key]

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 1
            revision = response.json()[0]

            assert revision["action"] == RevisionAction.edit
            assert revision["changes"] == {
                patched_field: {
                    "old": original_data[patched_field],
                    "new": changes[patched_field],
                }
            }
            assert revision["reason_summary"] is None
            assert revision["reason_note"] is None

        def test_patch_nonexistent_id(self):
            client = TestClient(app)
            response = client.patch(
                f"/transactions/{NON_EXISTENT_UUID}",
                json={"summary": "Test Summary Edited"},
            )
            assert response.status_code == 404
            assert response.json() == {"detail": "Transaction not found"}

        def test_patch_invalid_id(self):
            client = TestClient(app)
            response = client.patch(
                "/transactions/not_a_uuid", json={"summary": "Test Summary Edited"}
            )
            assert response.status_code == 422

        def test_patch_transaction_nonexistent_account(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(
                f"/transactions/{transaction_id}",
                json={"account_id": NON_EXISTENT_UUID},
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Account not found"}

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_nonexistent_category(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(
                f"/transactions/{transaction_id}",
                json={"category_id": NON_EXISTENT_UUID},
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Category not found"}

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_archived_account(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            with db.session() as session:
                row = session.query(Account).filter_by(id=account_id).first()
                assert row is not None
                row.archived = True
                session.commit()

            response = client.patch(
                f"/transactions/{transaction_id}", json={"account_id": account_id}
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Account is archived"}

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_archived_category(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            with db.session() as session:
                row = session.query(Category).filter_by(id=category_id).first()
                assert row is not None
                row.archived = True
                session.commit()

            response = client.patch(
                f"/transactions/{transaction_id}", json={"category_id": category_id}
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Category is archived"}

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_future_occurred_date(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(
                f"/transactions/{transaction_id}",
                json={
                    "occurred_date": (
                        datetime.now(ZoneInfo("Asia/Hong_Kong")) + timedelta(days=1)
                    )
                    .date()
                    .isoformat()
                },
            )
            assert response.status_code == 422

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_empty_body(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(f"/transactions/{transaction_id}", json={})
            assert response.status_code == 200

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            result = response.json()

            assert result["account_id"] == account_id
            assert result["category_id"] == category_id
            assert (
                result["occurred_date"]
                == datetime.now(ZoneInfo("Asia/Hong_Kong")).date().isoformat()
            )
            assert result["occurred_timezone"] == "Asia/Hong_Kong"
            assert result["amount"] == 100
            assert result["currency"] == "USD"

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_wrong_currency(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(
                f"/transactions/{transaction_id}", json={"currency": "EUR"}
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Currency not in account"}

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        def test_patch_transaction_wrong_account_currency(
            self, account_id, other_account_id, category_id
        ):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "HKD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(
                f"/transactions/{transaction_id}", json={"account_id": other_account_id}
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Currency not in account"}

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

    class TestTransactionVoid:
        def test_void_transaction_valid(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={"reason_summary": "Test Summary", "reason_note": "Test Note"},
            )
            assert response.status_code == 200

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            result = response.json()
            assert result["voided"] is True

            response = client.get("/transactions")
            assert response.status_code == 200
            result = response.json()
            assert len(result) == 1
            result = result[0]
            assert result["voided"] is True
            assert result["id"] == transaction_id

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 1
            revision = response.json()[0]
            assert revision["changes"] == {"voided": {"old": False, "new": True}}
            assert revision["action"] == RevisionAction.void
            assert revision["reason_summary"] == "Test Summary"
            assert revision["reason_note"] == "Test Note"
            recorded_at = datetime.fromisoformat(revision["recorded_at"])
            assert recorded_at.tzinfo is not None
            assert abs(recorded_at - datetime.now(UTC)) < timedelta(seconds=5)

        def test_void_transaction_strip_reason(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={
                    "reason_summary": "   Test Summary   ",
                    "reason_note": "   Test Note   ",
                },
            )
            assert response.status_code == 200

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            result = response.json()
            assert result["voided"] is True

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 1
            revision = response.json()[0]
            assert revision["changes"] == {"voided": {"old": False, "new": True}}
            assert revision["reason_summary"] == "Test Summary"
            assert revision["reason_note"] == "Test Note"

        @pytest.mark.parametrize("reason_summary", ["", "   "])
        def test_void_transaction_reason_summary_cannot_be_empty(
            self, account_id, category_id, reason_summary
        ):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={
                    "reason_summary": reason_summary,
                    "reason_note": "Test Note",
                },
            )
            assert response.status_code == 422

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            assert response.json()["voided"] is False

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 0

        @pytest.mark.parametrize("reason_note", ["", None])
        def test_void_transaction_valid_empty_reason_note(
            self, account_id, category_id, reason_note
        ):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={
                    "reason_summary": "Test Summary",
                    "reason_note": reason_note,
                },
            )
            assert response.status_code == 200

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            assert response.json()["voided"] is True

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 1
            revision = response.json()[0]
            assert revision["changes"] == {"voided": {"old": False, "new": True}}
            assert revision["reason_summary"] == "Test Summary"
            assert revision["reason_note"] is None

        def test_void_transaction_no_duplicate_void(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={
                    "reason_summary": "Test Summary 1",
                    "reason_note": "Test Note 1",
                },
            )
            assert response.status_code == 200

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={
                    "reason_summary": "Test Summary 2",
                    "reason_note": "Test Note 2",
                },
            )
            assert response.status_code == 422
            assert response.json() == {"detail": "Transaction already voided"}

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            assert response.json()["voided"] is True

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 1
            revision = response.json()[0]
            assert revision["changes"] == {"voided": {"old": False, "new": True}}
            assert revision["reason_summary"] == "Test Summary 1"
            assert revision["reason_note"] == "Test Note 1"

        def test_void_transaction_invalid_nonexistent_id(self):
            client = TestClient(app)
            response = client.post(
                f"/transactions/{NON_EXISTENT_UUID}/void",
                json={"reason_summary": "Test Summary", "reason_note": "Test Note"},
            )
            assert response.status_code == 404
            assert response.json() == {"detail": "Transaction not found"}

    class TestTransactionRevision:
        def test_transaction_revision_nonexistent_id(self):
            client = TestClient(app)
            response = client.get(f"/transactions/{NON_EXISTENT_UUID}/revisions")
            assert response.status_code == 404
            assert response.json() == {"detail": "Transaction not found"}

        def test_transaction_revision_two_edits(self, account_id, category_id):
            client = TestClient(app)
            response = client.post(
                "/transactions",
                json={
                    "account_id": account_id,
                    "category_id": category_id,
                    "occurred_date": datetime.now(ZoneInfo("Asia/Hong_Kong"))
                    .date()
                    .isoformat(),
                    "occurred_timezone": "Asia/Hong_Kong",
                    "amount": 100,
                    "currency": "USD",
                    "summary": "Test Summary",
                },
            )
            assert response.status_code == 201
            transaction_id = response.json()["id"]

            response = client.patch(
                f"/transactions/{transaction_id}",
                json={"summary": "Test Summary Updated"},
            )
            assert response.status_code == 200

            response = client.post(
                f"/transactions/{transaction_id}/void",
                json={
                    "reason_summary": "Test Summary",
                    "reason_note": "Test Note",
                },
            )
            assert response.status_code == 200

            response = client.get(f"/transactions/{transaction_id}")
            assert response.status_code == 200
            result = response.json()

            assert result["summary"] == "Test Summary Updated"
            assert result["voided"] is True

            response = client.get(f"/transactions/{transaction_id}/revisions")
            assert response.status_code == 200
            assert len(response.json()) == 2

            revisions = response.json()
            assert revisions[0]["changes"] == {
                "summary": {"old": "Test Summary", "new": "Test Summary Updated"}
            }

            assert revisions[1]["changes"] == {"voided": {"old": False, "new": True}}
            assert revisions[1]["reason_summary"] == "Test Summary"
            assert revisions[1]["reason_note"] == "Test Note"
