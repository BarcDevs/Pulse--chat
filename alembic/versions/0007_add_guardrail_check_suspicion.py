"""add suspicion score to guardrail_checks

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa

from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('guardrail_checks', sa.Column('suspicion', sa.SmallInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column('guardrail_checks', 'suspicion')
