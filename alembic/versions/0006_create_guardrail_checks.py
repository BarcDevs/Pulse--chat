"""create guardrail_checks

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa

from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'guardrail_checks',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('check_type', sa.String(16), nullable=False),
        sa.Column('outcome', sa.String(16), nullable=False),
        sa.Column('rule', sa.String(200), nullable=True),
        sa.Column('fallback_used', sa.Boolean(), nullable=False),
    )
    op.create_index('ix_guardrail_checks_day', 'guardrail_checks', ['day'])


def downgrade() -> None:
    op.drop_index('ix_guardrail_checks_day', table_name='guardrail_checks')
    op.drop_table('guardrail_checks')
