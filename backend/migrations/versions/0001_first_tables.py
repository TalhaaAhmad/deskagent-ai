"""first tables

Revision: 0001
After: 
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Lets bookings_no_overlap compare a technician and a time range together.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table('customers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=True),
    sa.Column('phone', sa.Text(), nullable=True),
    sa.Column('area', sa.Text(), nullable=True),
    sa.Column('address', sa.Text(), nullable=True),
    sa.Column('language', sa.Text(), nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_customers'))
    )
    op.create_index(op.f('ix_customers_phone'), 'customers', ['phone'], unique=False)
    op.create_table('faqs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_faqs'))
    )
    op.create_table('products',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('other_names', sa.ARRAY(sa.Text()), server_default='{}', nullable=False),
    sa.Column('size', sa.Text(), nullable=True),
    sa.Column('price', sa.Integer(), nullable=False),
    sa.Column('stock', sa.Integer(), nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('price >= 0', name=op.f('ck_products_price')),
    sa.CheckConstraint('stock >= 0', name=op.f('ck_products_stock')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_products'))
    )
    op.create_table('services',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('other_names', sa.ARRAY(sa.Text()), server_default='{}', nullable=False),
    sa.Column('skill', sa.Text(), nullable=False),
    sa.Column('duration_min', sa.Integer(), nullable=False),
    sa.Column('price', sa.Integer(), nullable=False),
    sa.Column('visit_fee', sa.Integer(), nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('duration_min > 0', name=op.f('ck_services_duration_min')),
    sa.CheckConstraint('price >= 0', name=op.f('ck_services_price')),
    sa.CheckConstraint('visit_fee >= 0', name=op.f('ck_services_visit_fee')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_services'))
    )
    op.create_table('technicians',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('phone', sa.Text(), nullable=False),
    sa.Column('skills', sa.ARRAY(sa.Text()), server_default='{}', nullable=False),
    sa.Column('areas', sa.ARRAY(sa.Text()), server_default='{}', nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_technicians'))
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('password_hash', sa.Text(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.CheckConstraint("role IN ('owner', 'staff')", name=op.f('ck_users_role')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table('availability',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('technician_id', sa.Integer(), nullable=False),
    sa.Column('start_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('end_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('blocked', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.CheckConstraint('start_at < end_at', name=op.f('ck_availability_times')),
    sa.ForeignKeyConstraint(['technician_id'], ['technicians.id'], name=op.f('fk_availability_technician_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_availability')),
    sa.UniqueConstraint('technician_id', 'start_at', 'blocked', name=op.f('uq_availability_technician_id_start_at_blocked'))
    )
    op.create_table('conversations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=True),
    sa.Column('channel', sa.Text(), nullable=False),
    sa.Column('token_hash', sa.Text(), nullable=False),
    sa.Column('state', sa.Text(), server_default='collecting', nullable=False),
    sa.Column('status', sa.Text(), server_default='ai', nullable=False),
    sa.Column('handover_reason', sa.Text(), nullable=True),
    sa.Column('handed_over_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("channel IN ('web', 'form')", name=op.f('ck_conversations_channel')),
    sa.CheckConstraint("handover_reason IN ('danger', 'unclear', 'customer_asked', 'unusual_request')", name=op.f('ck_conversations_handover_reason')),
    sa.CheckConstraint("state IN ('collecting', 'choosing_slot', 'reviewing', 'reviewing_change', 'confirmed', 'handed_over')", name=op.f('ck_conversations_state')),
    sa.CheckConstraint("status IN ('ai', 'waiting', 'person', 'finished')", name=op.f('ck_conversations_status')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_conversations_customer_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_conversations'))
    )
    op.create_table('messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('conversation_id', sa.Integer(), nullable=False),
    sa.Column('sender', sa.Text(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('client_message_id', sa.Text(), nullable=True),
    sa.Column('response', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("sender IN ('customer', 'ai', 'person', 'system')", name=op.f('ck_messages_sender')),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], name=op.f('fk_messages_conversation_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_messages')),
    sa.UniqueConstraint('conversation_id', 'client_message_id', name=op.f('uq_messages_conversation_id_client_message_id'))
    )
    op.create_table('requests',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('reference', sa.Text(), nullable=True),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('conversation_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), server_default='draft', nullable=False),
    sa.Column('order_status', sa.Text(), nullable=True),
    sa.Column('version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('total', sa.Integer(), nullable=False),
    sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("order_status IN ('to_pack', 'packed')", name=op.f('ck_requests_order_status')),
    sa.CheckConstraint("status IN ('draft', 'confirmed', 'completed', 'cancelled')", name=op.f('ck_requests_status')),
    sa.CheckConstraint('total >= 0', name=op.f('ck_requests_total')),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], name=op.f('fk_requests_conversation_id')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_requests_customer_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_requests')),
    sa.UniqueConstraint('reference', name=op.f('uq_requests_reference'))
    )
    op.create_index(op.f('ix_requests_conversation_id'), 'requests', ['conversation_id'], unique=False)
    op.create_table('tool_logs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('conversation_id', sa.Integer(), nullable=True),
    sa.Column('tool', sa.Text(), nullable=False),
    sa.Column('input', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('result', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('duration_ms', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], name=op.f('fk_tool_logs_conversation_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_tool_logs'))
    )
    op.create_table('bookings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.Integer(), nullable=False),
    sa.Column('service_id', sa.Integer(), nullable=False),
    sa.Column('technician_id', sa.Integer(), nullable=True),
    sa.Column('start_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('end_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('address', sa.Text(), nullable=True),
    sa.Column('problem', sa.Text(), server_default='', nullable=False),
    sa.Column('price', sa.Integer(), nullable=False),
    sa.Column('visit_fee', sa.Integer(), nullable=False),
    postgresql.ExcludeConstraint((sa.text('technician_id'), '='), (sa.text('tstzrange(start_at, end_at)'), '&&'), where=sa.text('technician_id IS NOT NULL'), using='gist', name='bookings_no_overlap'),
    sa.CheckConstraint('price >= 0', name=op.f('ck_bookings_price')),
    sa.CheckConstraint('start_at < end_at', name=op.f('ck_bookings_times')),
    sa.CheckConstraint('visit_fee >= 0', name=op.f('ck_bookings_visit_fee')),
    sa.ForeignKeyConstraint(['request_id'], ['requests.id'], name=op.f('fk_bookings_request_id')),
    sa.ForeignKeyConstraint(['service_id'], ['services.id'], name=op.f('fk_bookings_service_id')),
    sa.ForeignKeyConstraint(['technician_id'], ['technicians.id'], name=op.f('fk_bookings_technician_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_bookings')),
    sa.UniqueConstraint('request_id', name=op.f('uq_bookings_request_id'))
    )
    op.create_table('changes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.Integer(), nullable=False),
    sa.Column('conversation_id', sa.Integer(), nullable=False),
    sa.Column('type', sa.Text(), nullable=False),
    sa.Column('new_start_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('request_version', sa.Integer(), nullable=False),
    sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("type IN ('reschedule', 'cancel')", name=op.f('ck_changes_type')),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], name=op.f('fk_changes_conversation_id')),
    sa.ForeignKeyConstraint(['request_id'], ['requests.id'], name=op.f('fk_changes_request_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_changes'))
    )
    op.create_table('order_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('unit_price', sa.Integer(), nullable=False),
    sa.CheckConstraint('quantity > 0', name=op.f('ck_order_items_quantity')),
    sa.CheckConstraint('unit_price >= 0', name=op.f('ck_order_items_unit_price')),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], name=op.f('fk_order_items_product_id')),
    sa.ForeignKeyConstraint(['request_id'], ['requests.id'], name=op.f('fk_order_items_request_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_order_items')),
    sa.UniqueConstraint('request_id', 'product_id', name=op.f('uq_order_items_request_id_product_id'))
    )


def downgrade() -> None:
    op.drop_table('order_items')
    op.drop_table('changes')
    op.drop_table('bookings')
    op.drop_table('tool_logs')
    op.drop_index(op.f('ix_requests_conversation_id'), table_name='requests')
    op.drop_table('requests')
    op.drop_table('messages')
    op.drop_table('conversations')
    op.drop_table('availability')
    op.drop_table('users')
    op.drop_table('technicians')
    op.drop_table('services')
    op.drop_table('products')
    op.drop_table('faqs')
    op.drop_index(op.f('ix_customers_phone'), table_name='customers')
    op.drop_table('customers')
