"""offers from the owner, what the owner told the AI, and what the owner's AI prepared for a waiting chat

Revision: 0004
After: 0003
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("requests", sa.Column("offer", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("conversations", sa.Column("owner_note", sa.Text(), nullable=True))
    op.add_column("conversations", sa.Column("prepared", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.drop_constraint(op.f("ck_conversations_channel"), "conversations", type_="check")
    op.create_check_constraint(op.f("ck_conversations_channel"), "conversations", "channel IN ('web', 'form', 'phone')")


def downgrade() -> None:
    op.execute("UPDATE conversations SET channel = 'web' WHERE channel = 'phone'")
    op.drop_constraint(op.f("ck_conversations_channel"), "conversations", type_="check")
    op.create_check_constraint(op.f("ck_conversations_channel"), "conversations", "channel IN ('web', 'form')")
    op.drop_column("conversations", "prepared")
    op.drop_column("conversations", "owner_note")
    op.drop_column("requests", "offer")
