"""longtext for result_json and error

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-06-20 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import LONGTEXT

revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('analysis_jobs', 'result_json', type_=LONGTEXT, existing_nullable=True)
    op.alter_column('analysis_jobs', 'error',       type_=LONGTEXT, existing_nullable=True)
    op.alter_column('analysis_jobs', 'source_url',  type_=LONGTEXT, existing_nullable=True)


def downgrade() -> None:
    op.alter_column('analysis_jobs', 'result_json', type_=sa.Text(), existing_nullable=True)
    op.alter_column('analysis_jobs', 'error',       type_=sa.Text(), existing_nullable=True)
    op.alter_column('analysis_jobs', 'source_url',  type_=sa.Text(), existing_nullable=True)
