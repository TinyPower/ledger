from collections.abc import Generator
from datetime import datetime, UTC, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ledger.config import settings
from ledger.db import Database
from ledger.types.models import Type, TypeRevision
from ledger.types.routes import get_session
from ledger.types.schemas import TypeRevision as TypeRevisionSchema
from routes import app

db = Database(settings.test_database_url)
NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"


def get_test_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


def revisions_for(category_id: str):
    client = TestClient(app)
    response = client.get(f"/types/{category_id}/revisions")
    assert response.status_code == 200
    return [
        {
            "changes": row["changes"],
            "recorded_at": datetime.fromisoformat(row["recorded_at"]),
        }
        for row in response.json()
    ]


app.dependency_overrides[get_session] = get_test_session


class TestTypesRoutes:
    @pytest.fixture(scope="function", autouse=True)
    def cleanup_types(self):
        yield
        with db.session() as session:
            session.execute(delete(Type))
            session.execute(delete(TypeRevision))

    @staticmethod
    @pytest.mark.parametrize("direction", ["income", "expense"])
    def test_create_valid_type(direction):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": direction,
            },
        )
        assert response.status_code == 201
        result = response.json()
        assert result["name"] == "Test Types"
        assert result["description"] == "Test Description"
        assert result["direction"] == direction

        response = client.get(f"/types/{result['id']}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Types"
        assert result["description"] == "Test Description"
        assert result["direction"] == direction

    @staticmethod
    @pytest.mark.parametrize("name", ["", "   "])
    def test_create_invalid_name(name):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": name,
                "description": "Test Description",
                "direction": "income",
            },
        )
        assert response.status_code == 422

        response = client.get("/types")
        assert response.status_code == 200
        assert response.json() == []

    @staticmethod
    def test_get_invalid_id():
        client = TestClient(app)
        response = client.get(f"/types/{NON_EXISTENT_ID}")
        assert response.status_code == 404
        assert response.json() == {"detail": "Type not found"}

    @staticmethod
    def test_archive_invalid_id():
        client = TestClient(app)
        response = client.post(f"/types/{NON_EXISTENT_ID}/archive")
        assert response.status_code == 404
        assert response.json() == {"detail": "Type not found"}

    @staticmethod
    @pytest.mark.parametrize("direction", ["income", "expense"])
    def test_query(direction):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": direction,
            },
        )
        assert response.status_code == 201
        type_id = response.json()["id"]

        response = client.get("/types")
        assert response.status_code == 200
        assert type_id in [types["id"] for types in response.json()]

    @staticmethod
    @pytest.mark.parametrize("direction", ["income", "expense"])
    def test_patch_valid(direction):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": direction,
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.patch(
            f"/types/{types_id}", json={"name": "Updated Test Types"}
        )
        assert response.status_code == 200

        response = client.get(f"/types/{types_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Updated Test Types"
        assert result["description"] == "Test Description"
        assert result["direction"] == direction

        revision = revisions_for(types_id)
        assert len(revision) == 1
        revision = revision[0]
        changes = revision["changes"]
        recorded_at = revision["recorded_at"]
        assert changes == {"name": {"old": "Test Types", "new": "Updated Test Types"}}
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    def test_patch_invalid_id():
        client = TestClient(app)
        response = client.patch(
            f"/types/{NON_EXISTENT_ID}", json={"name": "Updated Test Types"}
        )
        assert response.status_code == 404
        assert response.json() == {"detail": "Type not found"}

    @staticmethod
    @pytest.mark.parametrize("name", ["", "   "])
    def test_patch_invalid_name(name):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": "income",
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.patch(f"/types/{types_id}", json={"name": name})
        assert response.status_code == 422

        response = client.get(f"/types/{types_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Types"
        assert result["description"] == "Test Description"
        assert result["direction"] == "income"

        revision = revisions_for(types_id)
        assert len(revision) == 0

    @staticmethod
    def test_patch_valid_no_changes():
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": "income",
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.patch(f"/types/{types_id}", json={})
        assert response.status_code == 200

        revision = revisions_for(types_id)
        assert len(revision) == 0

    @staticmethod
    def test_patch_strip_spaces():
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": "income",
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.patch(
            f"/types/{types_id}",
            json={
                "name": " Test Types Updated ",
            },
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Test Types Updated"
        assert response.json()["direction"] == "income"

        revision = revisions_for(types_id)
        assert len(revision) == 1
        changes = revision[0]["changes"]
        recorded_at = revision[0]["recorded_at"]

        assert changes == {
            "name": {"old": "Test Types", "new": "Test Types Updated"},
        }
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    @pytest.mark.parametrize("direction", ["income", "expense"])
    def test_archive(direction):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": direction,
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.post(f"/types/{types_id}/archive")
        assert response.status_code == 200
        assert response.json() is True

        response = client.get(f"/types/{types_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["archived"] == True

        revision = revisions_for(types_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"archived": {"old": False, "new": True}}
        recorded_at = revision["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    @pytest.mark.parametrize("direction", ["income", "expense"])
    def test_archive_repeated(direction):
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": direction,
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.post(f"/types/{types_id}/archive")
        assert response.status_code == 200
        assert response.json() is True

        response = client.post(f"/types/{types_id}/archive")
        assert response.status_code == 200
        assert response.json() is True

        response = client.get(f"/types/{types_id}")
        assert response.status_code == 200
        assert response.json()["archived"] is True

        revision = revisions_for(types_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"archived": {"old": False, "new": True}}
        assert revision["recorded_at"].tzinfo is not None

    ### Revisions
    @staticmethod
    def test_types_revision_two_edits():
        client = TestClient(app)
        response = client.post(
            "/types",
            json={
                "name": "Test Types",
                "description": "Test Description",
                "direction": "income",
            },
        )
        assert response.status_code == 201
        types_id = response.json()["id"]

        response = client.patch(
            f"/types/{types_id}",
            json={
                "name": "Updated Test Types",
                "description": "Updated Test Description",
            },
        )
        assert response.status_code == 200

        response = client.patch(f"/types/{types_id}", json={"direction": "expense"})
        assert response.status_code == 200

        revision = revisions_for(types_id)
        assert len(revision) == 2

        assert revision[0]["changes"] == {
            "name": {"old": "Test Types", "new": "Updated Test Types"},
            "description": {
                "old": "Test Description",
                "new": "Updated Test Description",
            },
        }
        assert revision[1]["changes"] == {
            "direction": {"old": "income", "new": "expense"}
        }

    @staticmethod
    def test_types_revision_nonexistent_category():
        client = TestClient(app)
        response = client.get(f"/types/{NON_EXISTENT_ID}/revisions")
        assert response.status_code == 404
        assert response.json() == {"detail": "Type not found"}
