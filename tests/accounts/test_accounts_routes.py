from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ledger.accounts.models import Account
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
