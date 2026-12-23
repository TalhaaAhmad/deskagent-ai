"""lock every table from the Supabase web API

Supabase offers the tables in "public" over a web API. With row level security on and
no policies, that API can read and change nothing. Our backend owns the tables, so it
is not affected.

Revision: 0002
After: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = [
    "alembic_version",
    "availability",
    "bookings",
    "changes",
    "conversations",
    "customers",
    "faqs",
    "messages",
    "order_items",
    "products",
    "requests",
    "services",
    "technicians",
    "tool_logs",
    "users",
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
