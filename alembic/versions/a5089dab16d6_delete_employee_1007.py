"""delete employee 1007

Revision ID: a5089dab16d6
Revises: 5818644b7eca
Create Date: 2026-11-27 12:55:18.693733

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'a5089dab16d6'
down_revision: Union[str, Sequence[str], None] = '042ffa2d641d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    """Delete employee 1007 as requested."""
    op.get_bind().execute(
        sa.text("DELETE FROM employees WHERE employee_id = :employee_id"),
        {"employee_id": 1007},
    )


def downgrade() -> None:
    """Restore employee 1007 if this migration is downgraded."""
    op.get_bind().execute(
        sa.text(
            "INSERT INTO employees "
            "(employee_id, name, department, salary, location, emp_email, "
            "phone_number, work_type) "
            "VALUES (:employee_id, :name, :department, :salary, :location, "
            ":emp_email, :phone_number, :work_type)"
        ),
        {
            "employee_id": 1007,
            "name": "jagan",
            "department": "IT",
            "salary": 20000,
            "location": "vij",
            "emp_email": "prashant@mohan.com",
            "phone_number": "+917894561151",
            "work_type": "work_from_office",
        },
    )
