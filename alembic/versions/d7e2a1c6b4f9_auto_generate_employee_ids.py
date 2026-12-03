"""Generate employee IDs in PostgreSQL and sync the sequence with existing rows.

Revision ID: d7e2a1c6b4f9
Revises: b9e4c137a012
Create Date: 2026-12-03
"""

from typing import Sequence, Union

from alembic import op


revision: str = "d7e2a1c6b4f9"
down_revision: Union[str, Sequence[str], None] = "b9e4c137a012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
            employee_sequence text;
            next_employee_id bigint;
            employee_id_is_identity boolean;
        BEGIN
            employee_sequence := pg_get_serial_sequence(
                'public.employees', 'employee_id'
            );

            IF employee_sequence IS NULL THEN
                CREATE SEQUENCE IF NOT EXISTS public.employees_employee_id_seq;
                ALTER SEQUENCE public.employees_employee_id_seq
                    OWNED BY public.employees.employee_id;
                employee_sequence := 'public.employees_employee_id_seq';
            END IF;

            SELECT is_identity = 'YES'
            INTO employee_id_is_identity
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'employees'
              AND column_name = 'employee_id';

            IF NOT COALESCE(employee_id_is_identity, false) THEN
                EXECUTE format(
                    'ALTER TABLE public.employees '
                    'ALTER COLUMN employee_id SET DEFAULT nextval(%L::regclass)',
                    employee_sequence
                );
            END IF;

            SELECT COALESCE(MAX(employee_id), 0) + 1
            INTO next_employee_id
            FROM public.employees;

            PERFORM setval(employee_sequence::regclass, next_employee_id, false);
        END $$;
        """
    )


def downgrade() -> None:
    # Keep the generated sequence to protect existing data and older API versions.
    pass
