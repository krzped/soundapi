"""init

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-06-20 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'api_clients',
        sa.Column('id',           sa.Integer(),     nullable=False),
        sa.Column('name',         sa.String(100),   nullable=False),
        sa.Column('api_key_hash', sa.String(64),    nullable=False),
        sa.Column('is_active',    sa.Boolean(),     nullable=False),
        sa.Column('created_at',   sa.DateTime(),    nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('api_key_hash'),
    )
    op.create_table(
        'analysis_jobs',
        sa.Column('id',          sa.String(36),  nullable=False),
        sa.Column('client_id',   sa.Integer(),   nullable=False),
        sa.Column('status',      sa.String(20),  nullable=False),
        sa.Column('source_type', sa.String(10),  nullable=False),
        sa.Column('source_url',  sa.Text(),      nullable=True),
        sa.Column('title',       sa.String(255), nullable=True),
        sa.Column('result_json', sa.Text(),      nullable=True),
        sa.Column('error',       sa.Text(),      nullable=True),
        sa.Column('created_at',  sa.DateTime(),  nullable=False),
        sa.Column('updated_at',  sa.DateTime(),  nullable=True),
        sa.ForeignKeyConstraint(['client_id'], ['api_clients.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_analysis_jobs_client_id',  'analysis_jobs', ['client_id'],  unique=False)
    op.create_index('ix_analysis_jobs_status',     'analysis_jobs', ['status'],     unique=False)
    op.create_index('ix_analysis_jobs_created_at', 'analysis_jobs', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_analysis_jobs_created_at', table_name='analysis_jobs')
    op.drop_index('ix_analysis_jobs_status',     table_name='analysis_jobs')
    op.drop_index('ix_analysis_jobs_client_id',  table_name='analysis_jobs')
    op.drop_table('analysis_jobs')
    op.drop_table('api_clients')
