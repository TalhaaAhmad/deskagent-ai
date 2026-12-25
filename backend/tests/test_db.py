from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from alembic import command
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.connection import transaction
from app.db.models import Availability, Booking, Conversation, Customer, Faq, Product, Request, Service, Technician
from app.db.seed import seed
from tests.conftest import TODAY


def at(hour, minute=0):
    return datetime.fromisoformat(f"2026-12-24T{hour:02}:{minute:02}:00+05:00")


def add_visit(db, start, end, technician_id):
    """A confirmed AC service."""
    customer = Customer(name="Ahmed")
    chat = Conversation(channel="web", token_hash="x")
    db.add_all([customer, chat])
    db.flush()
    request = Request(customer_id=customer.id, conversation_id=chat.id, status="confirmed", total=3000)
    db.add(request)
    db.flush()
    db.add(
        Booking(
            request_id=request.id, service_id=1, technician_id=technician_id,
            start_at=start, end_at=end, price=2500, visit_fee=500,
        )
    )
    db.commit()


def test_migrations_match_the_models(engine, alembic_config):
    command.check(alembic_config)


def test_every_table_is_locked_from_the_supabase_web_api(db):
    """Failed? Add ALTER TABLE ... ENABLE ROW LEVEL SECURITY to the migration that makes the table."""
    unlocked = db.scalars(
        text(
            "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace"
            " AND relkind = 'r' AND NOT relrowsecurity"
        )
    ).all()
    assert unlocked == []


def test_seed_twice_changes_nothing(db):
    models = (Service, Product, Technician, Availability, Faq)
    db.get(Service, 1).price = 9999
    db.commit()
    before = [db.scalar(select(func.count()).select_from(m)) for m in models]
    seed(db, TODAY)
    assert before == [db.scalar(select(func.count()).select_from(m)) for m in models]
    assert db.get(Service, 1).price == 9999


def test_a_later_seed_adds_weeks_but_nothing_the_owner_removed(db):
    """Every deployment runs it."""

    def rows(blocked):
        return select(func.count()).select_from(Availability).where(Availability.blocked == blocked)

    off, first_day = db.scalar(rows(True)), select(Availability).where(~Availability.blocked).order_by(Availability.id)
    assert off > 0
    db.execute(delete(Availability).where(Availability.blocked))
    db.delete(db.scalars(first_day).first())
    db.commit()
    before = db.scalar(rows(False))
    seed(db, TODAY)
    assert (db.scalar(rows(False)), db.scalar(rows(True))) == (before, 0)
    seed(db, TODAY + timedelta(weeks=1))
    assert (db.scalar(rows(False)), db.scalar(rows(True))) == (before + 3 * 6, 0)


def test_new_items_can_be_added_after_the_sample_data(db):
    product = Product(name="Gree filter", price=700, stock=1)
    db.add(product)
    db.commit()
    assert product.id == 21


def test_failed_transaction_saves_nothing(db):
    with pytest.raises(RuntimeError):
        with transaction(db):
            db.get(Product, 1).stock = 0
            db.flush()
            raise RuntimeError
    assert db.get(Product, 1).stock == 6


def test_stock_cannot_go_below_zero(db):
    db.get(Product, 1).stock -= 7
    with pytest.raises(IntegrityError):
        db.commit()


def test_one_technician_cannot_have_two_visits_at_once(db):
    add_visit(db, at(15), at(16, 30), technician_id=1)
    with pytest.raises(IntegrityError, match="bookings_no_overlap"):
        add_visit(db, at(16), at(17, 30), technician_id=1)


def test_visits_that_do_not_clash_are_allowed(db):
    add_visit(db, at(15), at(16, 30), technician_id=1)
    add_visit(db, at(16, 30), at(18), technician_id=1)
    add_visit(db, at(15), at(16, 30), technician_id=2)
    add_visit(db, at(15), at(16, 30), technician_id=None)
    add_visit(db, at(15), at(16, 30), technician_id=None)
    assert db.scalar(select(func.count()).select_from(Booking)) == 5


@pytest.mark.xdist_group("race")
def test_only_one_of_two_customers_gets_the_last_item(engine, db):
    db.get(Product, 1).stock = 1
    db.commit()

    def buy(_):
        with Session(engine) as mine:
            mine.get(Product, 1)  # read it before the lock, as a real request might
            with transaction(mine, lock=True):
                product = mine.get(Product, 1)
                if product.stock == 0:
                    return "out_of_stock"
                product.stock -= 1
                return "bought"

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(buy, range(4)))
    assert sorted(results) == ["bought"] + ["out_of_stock"] * 3


def test_reading_takes_one_trip_and_saving_a_real_transaction(engine, db):
    """AUTOCOMMIT makes reading quick. It must never reach a transaction, or a failure would save half."""

    def is_quick():
        return db.connection().connection.dbapi_connection.autocommit

    db.get(Product, 1)
    assert is_quick()
    with transaction(db):
        assert not is_quick()
        db.get(Product, 1).stock = 5
        db.flush()
        with Session(engine) as other:
            assert other.get(Product, 1).stock == 6  # not visible before the end
    assert db.get(Product, 1).stock == 5
    assert is_quick()
