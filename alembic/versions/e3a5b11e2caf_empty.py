"""empty

Revision ID: e3a5b11e2caf
Revises: 
Create Date: 2026-10-03 20:33:26.822901

"""
from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = 'e3a5b11e2caf'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
