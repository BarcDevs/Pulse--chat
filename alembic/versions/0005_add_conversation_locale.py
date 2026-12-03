"""add conversations.locale and messages.is_summary

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa

from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'conversations',
        sa.Column('locale', sa.String(2), nullable=False, server_default='he'),
    )
    op.add_column(
        'messages',
        sa.Column('is_summary', sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column('messages', 'is_summary')
    op.drop_column('conversations', 'locale')
