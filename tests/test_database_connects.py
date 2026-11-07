from sqlalchemy import create_engine, text

from ledger.config import settings


def test_database_connects() -> None:
    engine = create_engine(settings.test_database_url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1