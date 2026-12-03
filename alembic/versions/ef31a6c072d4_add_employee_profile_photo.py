"""Add optional employee profile photo reference.

Revision ID: ef31a6c072d4
Revises: d7e2a1c6b4f9
Create Date: 2026-12-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ef31a6c072d4"
down_revision: Union[str, Sequence[str], None] = "d7e2a1c6b4f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "employees",
        sa.Column("profile_photo_file_id", sa.Integer(), nullable=True),
    )
    op.create_unique_constraint(
        "uq_employees_profile_photo_file_id",
        "employees",
        ["profile_photo_file_id"],
    )
    op.create_foreign_key(
        "fk_employees_profile_photo_file_id_uploaded_files",
        "employees",
        "uploaded_files",
        ["profile_photo_file_id"],
        ["file_id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_employees_profile_photo_file_id_uploaded_files",
        "employees",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_employees_profile_photo_file_id",
        "employees",
        type_="unique",
    )
    op.drop_column("employees", "profile_photo_file_id")
