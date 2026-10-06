import os
from pathlib import Path

from sqlalchemy import create_engine, text


def test_database_connects() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())

    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1