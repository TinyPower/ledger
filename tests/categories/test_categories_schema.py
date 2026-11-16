import pytest
from pydantic import ValidationError
from uuid6 import uuid7

from ledger.categories.schemas import CategoryCreate, CategoryUpdate


class TestCategoryCreate:
    @staticmethod
    @pytest.mark.parametrize("name", ["", "    "])
    def test_category_name_empty(name):
        with pytest.raises(ValidationError):
            CategoryCreate(
                name=name,
                description="Test Description",
                type_id=uuid7(),
                cashback_eligibility=False,
            )

    @staticmethod
    def test_category_name_strip():
        data = CategoryCreate(
            name="    Test Category    ",
            description="Test Description",
            type_id=uuid7(),
            cashback_eligibility=False,
        )
        assert data.name == "Test Category"

    @staticmethod
    def test_category_cashback_false():
        data = CategoryCreate(
            name="Test Category",
            description="Test Description",
            type_id=uuid7(),
        )
        assert data.cashback_eligibility == False


class TestCategoryUpdate:
    @staticmethod
    def test_category_update_name_strip():
        data = CategoryUpdate(
            name="    Test Category    ",
            description="Test Description",
            type_id=uuid7(),
            cashback_eligibility=False,
        )
        assert data.name == "Test Category"

    @staticmethod
    @pytest.mark.parametrize("name", ["", "    "])
    def test_category_name_empty(name):
        with pytest.raises(ValidationError):
            CategoryUpdate(
                name=name,
                description="Test Description",
                type_id=uuid7(),
                cashback_eligibility=False,
            )

    @staticmethod
    def test_category_name_non_update():
        data = CategoryUpdate(
            description="Test Description",
            type_id=uuid7(),
            cashback_eligibility=False,
        )
        assert data.name is None
