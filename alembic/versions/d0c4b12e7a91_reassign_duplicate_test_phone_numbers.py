"""assign distinct test numbers before enforcing uniqueness

Revision ID: d0c4b12e7a91
Revises: a5089dab16d6
Create Date: 2026-12-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers, used by Alembic.
revision: str = "d0c4b12e7a91"
down_revision: Union[str, Sequence[str], None] = "a5089dab16d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Give the three sample employee rows distinct test phone numbers."""
    op.get_bind().execute(
        sa.text(
            "UPDATE employees "
            "SET phone_number = CASE employee_id "
            "WHEN 1001 THEN :phone_1001 "
            "WHEN 1002 THEN :phone_1002 "
            "WHEN 1003 THEN :phone_1003 "
            "END "
            "WHERE employee_id IN (1001, 1002, 1003) "
            "AND phone_number = :old_phone"
        ),
        {
            "phone_1001": "+919346728150",
            "phone_1002": "+918675392146",
            "phone_1003": "+917582946310",
            "old_phone": "+919134567890",
        },
    )


def downgrade() -> None:
    """Restore the shared test number if these rows still have our values."""
    op.get_bind().execute(
        sa.text(
            "UPDATE employees "
            "SET phone_number = :old_phone "
            "WHERE (employee_id = 1001 AND phone_number = :phone_1001) "
            "OR (employee_id = 1002 AND phone_number = :phone_1002) "
            "OR (employee_id = 1003 AND phone_number = :phone_1003)"
        ),
        {
            "phone_1001": "+919346728150",
            "phone_1002": "+918675392146",
            "phone_1003": "+917582946310",
            "old_phone": "+919134567890",
        },
    )
