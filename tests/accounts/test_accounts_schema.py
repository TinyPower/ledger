from contextlib import nullcontext as do_not_raise
from typing import Literal, cast

import pytest
from pydantic import ValidationError

from ledger.accounts.schemas import AccountCreate


class TestCurrencyCount:
    @pytest.mark.parametrize("account_type", ["bank", "cash"])
    @pytest.mark.parametrize(
        ("currency_count", "expectation"),
        [
            (0, pytest.raises(ValidationError)),
            (1, do_not_raise()),
            (2, pytest.raises(ValidationError)),
        ],
    )
    def test_bank_and_cash_account_currencies(
        self, account_type, currency_count, expectation
    ):
        currencies = set(("USD", "EUR", "GBP")[:currency_count])
        with expectation:
            AccountCreate(
                name="Test Account",
                description="Test Account Description",
                kind=cast(Literal["bank", "cash"], account_type),
                currencies=currencies,
            )

    @pytest.mark.parametrize("account_type", ["card", "brokerage"])
    @pytest.mark.parametrize(
        ("currency_count", "expectation"),
        [
            (0, pytest.raises(ValidationError)),
            (1, do_not_raise()),
            (2, do_not_raise()),
        ],
    )
    def test_card_and_brokerage_account_currencies(
        self, account_type, currency_count, expectation
    ):
        currencies = set(("USD", "EUR", "GBP")[:currency_count])
        with expectation:
            AccountCreate(
                name="Test Account",
                description="Test Account Description",
                kind=cast(Literal["card", "brokerage"], account_type),
                currencies=currencies,
            )


class TestName:
    @staticmethod
    @pytest.mark.parametrize("account_name", ["", "      "])
    def test_account_reject_empty_name(account_name):
        with pytest.raises(ValidationError):
            AccountCreate(
                name=account_name,
                description="Test Account Description",
                kind="card",
                currencies={"USD"},
            )

    @staticmethod
    def test_account_strip_name_whitespaces():
        test_data = AccountCreate(
            name="   Test Account   ",
            description="Test Account",
            kind="card",
            currencies={"USD"},
        )
        assert test_data.name == "Test Account", (
            f"Expected name to be stripped, got {test_data.name}"
        )

    @staticmethod
    def test_account_accept_valid_name():
        test_data = AccountCreate(
            name="Test Account",
            description="Test Account Description",
            kind="card",
            currencies={"USD"},
        )
        assert test_data.name == "Test Account", (
            f"Expected name is 'Test Account', got {test_data.name}"
        )


class TestCurrencyRules:
    @staticmethod
    @pytest.mark.parametrize("currency_code", ["", "a", "ad", "asdf"])
    def test_account_reject_currency_code_incorrect_length(currency_code):
        with pytest.raises(ValidationError):
            AccountCreate(
                name="Test Account",
                description="Test Account Description",
                kind="card",
                currencies={currency_code},
            )

    @staticmethod
    def test_account_capitalise_currency_code():
        test_data = AccountCreate(
            name="Test Account",
            description="Test Account Description",
            kind="card",
            currencies={"usd"},
        )
        assert test_data.currencies == {"USD"}, (
            f"Expected currencies to be capitalised, got {test_data.currencies}"
        )

    @staticmethod
    @pytest.mark.parametrize("currency_code", ["US1", "123"])
    def test_account_reject_currency_code_non_letters(currency_code):
        with pytest.raises(ValidationError):
            AccountCreate(
                name="Test Account",
                description="Test Account Description",
                kind="card",
                currencies={currency_code},
            )

    @staticmethod
    def test_account_accept_valid_currency_code():
        AccountCreate(
            name="Test Account",
            description="Test Account Description",
            kind="card",
            currencies={"USD"},
        )
