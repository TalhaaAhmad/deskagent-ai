"""whether the customer has checked their name, number and address

Revision: 0005
After: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("customers", sa.Column("checked", sa.Boolean(), server_default="false", nullable=False))
    # What was confirmed is right, so these customers aren't asked again.
    op.execute("UPDATE customers SET checked = true WHERE id IN (SELECT customer_id FROM requests WHERE status <> 'draft')")


def downgrade() -> None:
    op.drop_column("customers", "checked")
