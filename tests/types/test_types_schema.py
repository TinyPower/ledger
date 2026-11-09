import pytest
from pydantic import ValidationError

from ledger.types.schemas import TypeCreate, TypeUpdate


class TestTypeCreate:
    @staticmethod
    @pytest.mark.parametrize("name", ["", "      "])
    def test_type_name_empty_string(name):
        with pytest.raises(ValidationError):
            TypeCreate(
                name=name,
                description=None,
                direction="income",
            )

    @staticmethod
    def test_type_name_strip():
        data = TypeCreate(
            name="   Living Expenses   ",
            description=None,
            direction="income",
        )
        assert data.name == "Living Expenses"


class TestTypeUpdate:
    @staticmethod
    @pytest.mark.parametrize("name", ["", "      "])
    def test_type_name_empty_string(name):
        with pytest.raises(ValidationError):
            TypeUpdate(
                name=name,
                description=None,
                direction="income",
            )

    @staticmethod
    def test_type_name_strip():
        data = TypeUpdate(
            name="   Living Expenses   ",
            description=None,
            direction="income",
        )
        assert data.name == "Living Expenses"

    @staticmethod
    def test_type_name_none_update():
        data = TypeUpdate(
            name=None,
            description=None,
            direction="income",
        )
        assert data.name is None
