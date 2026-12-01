"""make employee phone number unique

Revision ID: 5818644b7eca
Revises: d0c4b12e7a91
Create Date: 2026-11-27 12:48:26.041523

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5818644b7eca'
down_revision: Union[str, Sequence[str], None] = 'd0c4b12e7a91'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Enforce unique phone numbers for employees."""
    op.create_index(
        "ix_employees_phone_number",
        "employees",
        ["phone_number"],
        unique=True,
    )


def downgrade() -> None:
    """Remove the unique phone-number index."""
    op.drop_index("ix_employees_phone_number", table_name="employees")
