"""voice messages: the recordings of customers, and the answers they can hear

Revision: 0006
After: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recordings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("sound", sa.LargeBinary(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], name=op.f("fk_recordings_conversation_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recordings")),
    )
    op.execute("ALTER TABLE recordings ENABLE ROW LEVEL SECURITY")
    op.add_column("messages", sa.Column("voice", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("messages", sa.Column("recording_id", sa.Integer(), nullable=True))
    op.create_foreign_key(op.f("fk_messages_recording_id"), "messages", "recordings", ["recording_id"], ["id"])
    op.create_unique_constraint(op.f("uq_messages_recording_id"), "messages", ["recording_id"])


def downgrade() -> None:
    op.drop_column("messages", "recording_id")
    op.drop_column("messages", "voice")
    op.drop_table("recordings")
