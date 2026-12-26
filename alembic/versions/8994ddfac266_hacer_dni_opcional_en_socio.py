"""hacer dni opcional en socio

Revision ID: 8994ddfac266
Revises: 
Create Date: 2026-12-26 18:08:39.599686

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8994ddfac266'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("socio", schema=None) as batch_op:
        batch_op.alter_column(
            "dni",
            existing_type=sa.String(),
            nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("socio", schema=None) as batch_op:
        batch_op.alter_column(
            "dni",
            existing_type=sa.String(),
            nullable=False,
        )
