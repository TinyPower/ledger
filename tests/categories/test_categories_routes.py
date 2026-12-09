from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from ledger.categories.models import Category, CategoryRevision
from ledger.categories.routes import get_session
from ledger.config import settings
from ledger.db import Database
from ledger.types.models import Direction, Type
from ledger.types.routes import get_session as get_types_session
from routes import app

db = Database(settings.test_database_url)
NON_EXISTENT_ID = "00000000-0000-0000-0000-000000000000"


def get_test_session() -> Generator[Session, None, None]:
    with db.session() as session:
        yield session


app.dependency_overrides[get_session] = get_test_session
app.dependency_overrides[get_types_session] = get_test_session


def revisions_for(category_id: str):
    client = TestClient(app)
    response = client.get(f"/categories/{category_id}/revisions")
    assert response.status_code == 200
    return [
        {
            "changes": row["changes"],
            "recorded_at": datetime.fromisoformat(row["recorded_at"]),
        }
        for row in response.json()
    ]


class TestCategoryRoutes:
    @pytest.fixture(scope="function", autouse=True)
    def cleanup_categories(self):
        yield
        with db.session() as session:
            session.execute(delete(Category))
            session.execute(delete(Type))
            session.execute(delete(CategoryRevision))

    @pytest.fixture
    def category_type(self) -> str:
        with db.session() as session:
            row = Type(
                name="Test Types",
                description="Test Types Description",
                direction=Direction.income,
            )
            session.add(row)
            session.flush()
            return str(row.id)

    @pytest.fixture
    def other_category_type(self) -> str:
        with db.session() as session:
            row = Type(
                name="Other Type",
                description="Other Type Description",
                direction=Direction.expense,
            )
            session.add(row)
            session.flush()
            return str(row.id)

    ## Create
    @staticmethod
    def test_create_valid_category(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        result = response.json()
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["cashback_eligibility"] == False
        assert result["type_id"] == category_type
        assert result["archived"] is False

        response = client.get(f"/categories/{result['id']}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["cashback_eligibility"] == False
        assert result["type_id"] == category_type
        assert result["archived"] is False

    @staticmethod
    @pytest.mark.parametrize("name", ["", "    "])
    def test_create_invalid_category_name(name, category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": name,
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 422

        response = client.get("/categories")
        assert response.status_code == 200
        assert response.json() == []

    @staticmethod
    def test_create_invalid_category_type_id():
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": NON_EXISTENT_ID,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 422
        assert response.json() == {"detail": "Type not found"}

    @staticmethod
    def test_create_invalid_category_type_archived(category_type):
        client = TestClient(app)
        response = client.post(
            f"/types/{category_type}/archive",
        )
        assert response.status_code == 200
        assert response.json() is True

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 422
        assert response.json() == {"detail": "Type is archived"}

    @staticmethod
    def test_create_valid_category_name_strip(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "    Test Category    ",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is False

    @staticmethod
    def test_create_valid_category_cashback_default_false(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is False

    @staticmethod
    def test_create_valid_category_cashback_true(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": True,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is True
        assert result["archived"] is False

    @staticmethod
    def test_create_valid_category_omit_description(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Test Category"
        assert result["description"] is None
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is False

    @staticmethod
    def test_create_invalid_category_non_uuid_type_id():
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": "not_a_uuid",
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 422

        response = client.get("/categories")
        assert response.status_code == 200
        assert len(response.json()) == 0

    @staticmethod
    @pytest.mark.parametrize("missing_field", ["name", "type_id"])
    def test_create_invalid_category_missing_field(category_type, missing_field):
        client = TestClient(app)
        body = {
            "name": "Test Category",
            "description": "Test Category Description",
            "type_id": category_type,
            "cashback_eligibility": False,
        }
        body.pop(missing_field)
        response = client.post("/categories", json=body)
        assert response.status_code == 422

        response = client.get("/categories")
        assert response.status_code == 200
        assert len(response.json()) == 0

    ## Get
    @staticmethod
    def test_get_invalid_category_invalid_id():
        client = TestClient(app)
        response = client.get(f"/categories/{NON_EXISTENT_ID}")
        assert response.status_code == 404
        assert response.json() == {"detail": "Category not found"}

    @staticmethod
    def test_get_invalid_category_non_uuid_id():
        client = TestClient(app)
        response = client.get("/categories/non_uuid_id")
        assert response.status_code == 422

    @staticmethod
    def test_get_valid_category_all(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.get("/categories")
        assert response.status_code == 200
        assert len(response.json()) == 1
        result = response.json()[0]
        assert result["id"] == category_id
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is False

    @staticmethod
    def test_get_valid_category_archived(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.post(f"/categories/{category_id}/archive")
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["id"] == category_id
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is True

    ## Archive
    @staticmethod
    def test_archive_valid_category(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201

        category_id = response.json()["id"]
        response = client.post(f"/categories/{category_id}/archive")
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["id"] == category_id
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is True

        response = client.get("/categories")
        assert response.status_code == 200
        result = response.json()
        assert len(result) == 1
        assert result[0]["id"] == category_id
        assert result[0]["name"] == "Test Category"
        assert result[0]["description"] == "Test Category Description"
        assert result[0]["type_id"] == category_type
        assert result[0]["cashback_eligibility"] is False
        assert result[0]["archived"] is True

        revision = revisions_for(category_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"archived": {"old": False, "new": True}}
        recorded_at = revision["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    def test_archive_invalid_category():
        client = TestClient(app)
        response = client.post(f"/categories/{NON_EXISTENT_ID}/archive")
        assert response.status_code == 404
        assert response.json() == {"detail": "Category not found"}

    @staticmethod
    def test_archive_non_uuid_category():
        client = TestClient(app)
        response = client.post("/categories/not-a-uuid/archive")
        assert response.status_code == 422

    @staticmethod
    def test_archive_valid_category_repeated(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.post(f"/categories/{category_id}/archive")
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["id"] == category_id
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is True

        revision = revisions_for(category_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"archived": {"old": False, "new": True}}
        recorded_at = revision["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

        response = client.post(f"/categories/{category_id}/archive")
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["id"] == category_id
        assert result["name"] == "Test Category"
        assert result["description"] == "Test Category Description"
        assert result["type_id"] == category_type
        assert result["cashback_eligibility"] is False
        assert result["archived"] is True

        revision = revisions_for(category_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {"archived": {"old": False, "new": True}}

    ## Patch
    @staticmethod
    @pytest.mark.parametrize(
        "changed_field",
        ["description", "type_id", "cashback_eligibility"],
    )
    def test_patch_valid_category_part_only(
        category_type, other_category_type, changed_field
    ):
        client = TestClient(app)

        response = client.post(
            "/categories",
            json=(
                original := {
                    "name": "Test Category",
                    "description": "Test Category Description",
                    "type_id": category_type,
                    "cashback_eligibility": False,
                }
            ),
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        full_body = {
            "name": "Other Test Category",
            "description": "Other Test Category Description",
            "type_id": other_category_type,
            "cashback_eligibility": True,
        }

        response = client.patch(
            f"/categories/{category_id}",
            json={changed_field: full_body[changed_field]},
        )
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()

        assert result[changed_field] == full_body[changed_field]

        revisions = revisions_for(category_id)
        assert len(revisions) == 1
        revisions = revisions[0]
        assert revisions["changes"] == {
            changed_field: {
                "old": original[changed_field],
                "new": full_body[changed_field],
            }
        }
        recorded_at = revisions["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(datetime.now(UTC) - recorded_at) < timedelta(seconds=5)

    @staticmethod
    def test_patch_valid_category_name_strip(category_type):
        client = TestClient(app)

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(
            f"/categories/{category_id}",
            json={"name": "      Other Test Category      "},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Other Test Category"

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Other Test Category"

        revision = revisions_for(category_id)
        assert len(revision) == 1
        revision = revision[0]
        assert revision["changes"] == {
            "name": {
                "old": "Test Category",
                "new": "Other Test Category",
            }
        }
        recorded_at = revision["recorded_at"]
        assert recorded_at.tzinfo is not None
        assert abs(recorded_at - datetime.now(UTC)) < timedelta(seconds=5)

    @staticmethod
    @pytest.mark.parametrize("name", ["", "    "])
    def test_patch_invalid_category_name_empty(category_type, name):
        client = TestClient(app)

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(f"/categories/{category_id}", json={"name": name})
        assert response.status_code == 422

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        assert response.json()["name"] == "Test Category"

        revision = revisions_for(category_id)
        assert len(revision) == 0

    @staticmethod
    def test_patch_invalid_category_id():
        client = TestClient(app)

        response = client.patch(
            f"/categories/{NON_EXISTENT_ID}", json={"name": "Other Test Category"}
        )
        assert response.status_code == 404
        assert response.json() == {"detail": "Category not found"}

    @staticmethod
    def test_patch_invalid_category_type_id(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(
            f"/categories/{category_id}", json={"type_id": NON_EXISTENT_ID}
        )
        assert response.status_code == 422

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        assert response.json()["type_id"] == category_type

        revision = revisions_for(category_id)
        assert len(revision) == 0

    @staticmethod
    def test_patch_invalid_category_type_archived(category_type, other_category_type):
        client = TestClient(app)
        response = client.post(f"/types/{other_category_type}/archive")
        assert response.status_code == 200

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(
            f"/categories/{category_id}", json={"type_id": other_category_type}
        )
        assert response.status_code == 422
        assert response.json() == {"detail": "Type is archived"}

        revision = revisions_for(category_id)
        assert len(revision) == 0

    @staticmethod
    def test_patch_valid_category_no_change(category_type):
        client = TestClient(app)
        body = {
            "name": "Test Category",
            "description": "Test Description",
            "type_id": category_type,
            "cashback_eligibility": False,
        }

        response = client.post("/categories", json=body)
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(f"/categories/{category_id}", json={})
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        assert all(response.json()[key] == body[key] for key in body)

        revision = revisions_for(category_id)
        assert len(revision) == 0

    @staticmethod
    def test_patch_valid_category_archived(category_type):
        client = TestClient(app)
        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.post(f"/categories/{category_id}/archive")
        assert response.status_code == 200

        response = client.patch(
            f"/categories/{category_id}", json={"name": "Other Test Category"}
        )
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        assert response.json()["name"] == "Other Test Category"
        assert response.json()["archived"] is True

    @staticmethod
    def test_patch_invalid_category_id_non_uuid():
        client = TestClient(app)
        response = client.patch(
            "/categories/invalid_id", json={"name": "Other Test Category"}
        )
        assert response.status_code == 422

        response = client.get("/categories")
        assert response.status_code == 200
        assert len(response.json()) == 0

    @staticmethod
    def test_patch_invalid_category_type_id_non_uuid(category_type):
        client = TestClient(app)

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(
            f"/categories/{category_id}", json={"type_id": "not_a_uuid"}
        )
        assert response.status_code == 422

    @staticmethod
    def test_patch_valid_category_type_archived_omit_type_id(category_type):
        client = TestClient(app)

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.post(f"/types/{category_type}/archive")
        assert response.status_code == 200

        response = client.patch(
            f"/categories/{category_id}", json={"name": "Other Test Category"}
        )
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}")
        assert response.status_code == 200
        result = response.json()
        assert result["name"] == "Other Test Category"
        assert result["type_id"] == category_type
        assert result["archived"] is False

    ### Revisions
    @staticmethod
    def test_category_revision_two_edits(category_type):
        client = TestClient(app)

        response = client.post(
            "/categories",
            json={
                "name": "Test Category",
                "description": "Test Category Description",
                "type_id": category_type,
                "cashback_eligibility": False,
            },
        )
        assert response.status_code == 201
        category_id = response.json()["id"]

        response = client.patch(
            f"/categories/{category_id}", json={"name": "Other Test Category"}
        )
        assert response.status_code == 200

        response = client.patch(
            f"/categories/{category_id}", json={"name": "Test Category Edited"}
        )
        assert response.status_code == 200

        response = client.get(f"/categories/{category_id}/revisions")
        assert response.status_code == 200
        assert len(response.json()) == 2
        revisions = response.json()
        assert revisions[0]["changes"] == {
            "name": {"old": "Test Category", "new": "Other Test Category"}
        }
        assert revisions[1]["changes"] == {
            "name": {"old": "Other Test Category", "new": "Test Category Edited"}
        }

    @staticmethod
    def test_category_revision_nonexistent_category():
        client = TestClient(app)
        response = client.get(f"/categories/{NON_EXISTENT_ID}/revisions")
        assert response.status_code == 404
        assert response.json()["detail"] == "Category not found"
