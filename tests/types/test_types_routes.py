from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ledger.config import settings
from ledger.db import Database
from ledger.types.models import Type
from ledger.types.routes import get_session
from routes import app

db = Database(settings.test_database_url)
NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"


def get_test_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


app.dependency_overrides[get_session] = get_test_session


class TestTypesRoutes:
    @pytest.fixture(scope="function", autouse=True)
    def cleanup_types(self):
        yield
        with db.session() as session:
            session.execute(delete(Type))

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
