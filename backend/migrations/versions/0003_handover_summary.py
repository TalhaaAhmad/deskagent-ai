"""a summary for the team when the AI hands a chat over

Revision: 0003
After: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("handover_summary", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("conversations", "handover_summary")
