from datetime import date

import pytest

from app.db.models import Service
from app.errors import ApiError
from app.services import slots
from tests.helpers import at, confirm

THURSDAY = date(2026, 12, 24)


def starts(found):
    return [slot["start_at"][11:16] for slot in found]


def test_a_visit_ends_by_closing_time(db):
    found = slots.free_slots(db, 1, "Hayatabad", THURSDAY)
    assert starts(found) == ["09:00", "10:30", "12:00", "13:30", "15:00", "16:30"]
    assert found[-1] == {"start_at": at(16, 30), "end_at": at(18)}


def test_the_area_can_be_part_of_an_address(db):
    assert slots.free_slots(db, 1, "hayatabad  phase 3", THURSDAY)
    with pytest.raises(ApiError) as problem:
        slots.free_slots(db, 1, "Lahore", THURSDAY)
    assert problem.value.code == "invalid_input" and "Hayatabad" in problem.value.message


def test_only_technicians_with_the_skill_and_area_count(db):
    assert slots.free_slots(db, 4, "Hayatabad", THURSDAY)  # Bilal repairs geysers
    assert slots.free_slots(db, 4, "Saddar", THURSDAY) == []  # but doesn't go to Saddar


def test_time_off_wins_over_working_hours(db):
    # In Gulbahar only Imran does AC work, and he is off from 1 pm.
    assert starts(slots.free_slots(db, 1, "Gulbahar", THURSDAY)) == ["09:00", "10:30"]
    assert slots.free_slots(db, 1, "Hayatabad", date(2026, 12, 25)) == []


def test_times_that_have_passed_are_not_offered(db):
    # The tests run at 1 pm on the 23rd.
    assert starts(slots.free_slots(db, 1, "Hayatabad", date(2026, 12, 23))) == ["13:30", "15:00", "16:30"]


def test_visits_without_a_technician_use_up_the_time(db):
    # At 3 pm only Bilal and Usman are free, so two visits fill it.
    for _ in range(2):
        assert "15:00" in starts(slots.free_slots(db, 1, "Hayatabad", THURSDAY))
        confirm(db, at(15))
    found = starts(slots.free_slots(db, 1, "Hayatabad", THURSDAY))
    assert "15:00" not in found and "16:30" in found


def test_an_overlapping_time_is_taken_too(db):
    for _ in range(2):
        confirm(db, at(14))
    assert starts(slots.free_slots(db, 1, "Hayatabad", THURSDAY)) == ["09:00", "10:30", "12:00", "16:30"]


def test_the_next_day_with_free_times_is_found(db):
    found = slots.next_free_days(db, 1, "Hayatabad", date(2026, 12, 25))[0]["slots"]
    assert found[0]["start_at"] == at(9, day=26)


def test_a_paused_service_has_no_times(db):
    db.get(Service, 1).active = False
    db.commit()
    with pytest.raises(ApiError):
        slots.free_slots(db, 1, "Hayatabad", THURSDAY)
