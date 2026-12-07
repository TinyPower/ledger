from contextlib import nullcontext
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError
from uuid6 import uuid7

from ledger.transactions.schemas import (
    TransactionCreate,
    TransactionUpdate,
    Transaction,
)


class TestTransactionCreate:
    @staticmethod
    @pytest.mark.parametrize("currency_code", ["USD", "usd"])
    def test_transaction_valid_currency_code(currency_code):
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        data = TransactionCreate(
            account_id=uuid7(),
            category_id=uuid7(),
            occurred_date=now.date(),
            occurred_time=now.time(),
            occurred_timezone="Asia/Hong_Kong",
            amount=100,
            currency=currency_code,
            summary="Test Transaction",
            note=None,
        )
        assert data.currency == "USD"

    @staticmethod
    @pytest.mark.parametrize("currency_code", ["US", "us", "US1", "us1", "123"])
    def test_transaction_invalid_currency_code(currency_code):
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        with pytest.raises(ValidationError):
            TransactionCreate(
                account_id=uuid7(),
                category_id=uuid7(),
                occurred_date=now.date(),
                occurred_time=now.time(),
                occurred_timezone="Asia/Hong_Kong",
                amount=100,
                currency=currency_code,
                summary="Test Transaction",
                note=None,
            )

    @staticmethod
    def test_transaction_omitted_occurred_time():
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        data = TransactionCreate(
            account_id=uuid7(),
            category_id=uuid7(),
            occurred_date=now.date(),
            # occurred_time=None,
            occurred_timezone="Asia/Hong_Kong",
            amount=100,
            currency="USD",
            summary="Test Transaction",
            note=None,
        )
        assert data.occurred_time is None

    @staticmethod
    @pytest.mark.parametrize(
        "date_offset, expectation",
        [(-1, nullcontext()), (0, nullcontext()), (1, pytest.raises(ValidationError))],
    )
    def test_transaction_date_offset_validation(date_offset, expectation):
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        today = now.date()
        with expectation:
            TransactionCreate(
                account_id=uuid7(),
                category_id=uuid7(),
                occurred_date=today + timedelta(days=date_offset),
                occurred_timezone="Asia/Hong_Kong",
                amount=100,
                currency="USD",
                summary="Test Transaction",
                note=None,
            )

    @staticmethod
    @pytest.mark.parametrize(
        "hour_offset, expectation",
        [(-1, nullcontext()), (0, nullcontext()), (1, pytest.raises(ValidationError))],
    )
    def test_transaction_hour_offset_validation(hour_offset, expectation):
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        moment = now + timedelta(hours=hour_offset)
        with expectation:
            TransactionCreate(
                account_id=uuid7(),
                category_id=uuid7(),
                occurred_date=moment.date(),
                occurred_timezone="Asia/Hong_Kong",
                occurred_time=moment.time(),
                amount=100,
                currency="USD",
                summary="Test Transaction",
                note=None,
            )

    @staticmethod
    @pytest.mark.parametrize(
        "timezone, expectation",
        [
            ("Asia/Hong_Kong", nullcontext()),
            ("+08:00", pytest.raises(ValidationError)),
            ("Not/A_Zone", pytest.raises(ValidationError)),
        ],
    )
    def test_transaction_valid_timezone(timezone, expectation):
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        with expectation:
            data = TransactionCreate(
                account_id=uuid7(),
                category_id=uuid7(),
                occurred_date=now.date(),
                occurred_timezone=timezone,
                occurred_time=now.time(),
                amount=100,
                currency="USD",
                summary="Test Transaction",
                note=None,
            )
            if timezone == "Asia/Hong_Kong":
                assert data.occurred_timezone == "Asia/Hong_Kong"
                assert isinstance(data.occurred_timezone, str)

    @staticmethod
    def test_transaction_occurred_time_none():
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        data = TransactionCreate(
            account_id=uuid7(),
            category_id=uuid7(),
            occurred_date=now.date(),
            occurred_timezone="Asia/Hong_Kong",
            occurred_time=None,
            amount=100,
            currency="USD",
            summary="Test Transaction",
            note=None,
        )
        assert data.occurred_time is None


class TestTransactionUpdate:
    @staticmethod
    def test_transaction_omit_date_fields():
        data = TransactionUpdate(
            account_id=uuid7(),
            category_id=uuid7(),
            amount=100,
            currency="USD",
            summary="Test Transaction",
            note="Test Transaction Note",
        )
        assert data.occurred_date is None
        assert data.occurred_time is None
        assert data.occurred_timezone is None

    @staticmethod
    @pytest.mark.parametrize("currency", ["usd", "USD"])
    def test_transaction_valid_currency_code(currency):
        data = TransactionUpdate(currency=currency)
        assert data.currency == "USD"

    @staticmethod
    @pytest.mark.parametrize("currency", ["US", "us", "US1", "123"])
    def test_transaction_invalid_currency_code(currency):
        with pytest.raises(ValidationError):
            TransactionUpdate(currency=currency)

    @staticmethod
    def test_transaction_valid_timezone_none():
        data = TransactionUpdate(occurred_timezone=None)
        assert data.occurred_timezone is None

    @staticmethod
    def test_transaction_invalid_timezone():
        with pytest.raises(ValidationError):
            TransactionUpdate(occurred_timezone="+08:00")

    @staticmethod
    def test_transaction_valid_timezone():
        data = TransactionUpdate(occurred_timezone="Asia/Hong_Kong")
        assert data.occurred_timezone == "Asia/Hong_Kong"
        assert isinstance(data.occurred_timezone, str)

    @staticmethod
    def test_transaction_future_time():
        zone = ZoneInfo("Asia/Hong_Kong")
        now = datetime.now(zone)
        future = now + timedelta(days=1)
        data = TransactionUpdate(occurred_date=future.date())
        assert data.occurred_date == future.date()

    @staticmethod
    def test_transaction_omit_currency():
        data = TransactionUpdate(occurred_timezone="Asia/Hong_Kong")
        assert data.currency is None
