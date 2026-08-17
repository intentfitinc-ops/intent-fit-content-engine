import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.exercise_library import ALL_EQUIPMENT, ALL_LIMITATIONS, Level
from src.questionnaire import (
    EQUIPMENT_PRESETS,
    QUESTIONS,
    Goal,
    ValidationError,
    parse_intake,
)

MINIMAL = {
    "age": 30,
    "goal": "muscle_gain",
    "experience": 2,
    "days_per_week": 4,
    "session_minutes": 60,
}


def test_minimal_answers_produce_an_intake():
    intake = parse_intake(MINIMAL)
    assert intake.goal is Goal.MUSCLE_GAIN
    assert intake.experience is Level.INTERMEDIATE
    assert intake.name == "Athlete"  # default when not supplied
    assert intake.start_date == date.today()
    assert intake.equipment == frozenset()


def test_equipment_preset_expands_to_real_tags():
    intake = parse_intake(MINIMAL | {"equipment": "full_gym"})
    assert intake.equipment == frozenset(ALL_EQUIPMENT)
    assert parse_intake(MINIMAL | {"equipment": "bodyweight"}).equipment == frozenset()


def test_equipment_accepts_both_a_list_and_a_comma_string():
    from_list = parse_intake(MINIMAL | {"equipment": ["dumbbells", "bench"]})
    from_string = parse_intake(MINIMAL | {"equipment": "dumbbells, bench"})
    assert from_list.equipment == from_string.equipment == {"dumbbells", "bench"}


def test_experience_accepts_a_level_name():
    assert parse_intake(MINIMAL | {"experience": "beginner"}).experience is Level.BEGINNER


def test_low_impact_flag_reads_checkbox_and_text_values():
    for truthy in (True, "yes", "on", "1", "true"):
        assert parse_intake(MINIMAL | {"low_impact_only": truthy}).low_impact_only
    for falsy in (False, "", "no", None):
        assert not parse_intake(MINIMAL | {"low_impact_only": falsy}).low_impact_only


def test_every_invalid_field_is_reported_at_once():
    with pytest.raises(ValidationError) as caught:
        parse_intake({
            "age": 4, "goal": "beach_body", "experience": 7,
            "days_per_week": 9, "session_minutes": 5,
            "equipment": ["jetpack"], "limitations": ["soul"],
            "start_date": "next tuesday",
        })
    assert set(caught.value.errors) == {
        "age", "goal", "experience", "days_per_week", "session_minutes",
        "equipment", "limitations", "start_date",
    }


def test_boundary_values_are_accepted():
    assert parse_intake(MINIMAL | {"days_per_week": 2}).days_per_week == 2
    assert parse_intake(MINIMAL | {"days_per_week": 6}).days_per_week == 6
    assert parse_intake(MINIMAL | {"session_minutes": 20}).session_minutes == 20
    assert parse_intake(MINIMAL | {"session_minutes": 120}).session_minutes == 120


def test_seed_is_stable_for_identical_answers_and_differs_otherwise():
    a = parse_intake(MINIMAL | {"start_date": "2026-01-01"})
    b = parse_intake(MINIMAL | {"start_date": "2026-01-01"})
    c = parse_intake(MINIMAL | {"start_date": "2026-01-01", "days_per_week": 3})
    assert a.seed == b.seed
    assert a.seed != c.seed


def test_to_dict_round_trips_through_parse_intake():
    original = parse_intake(MINIMAL | {
        "name": "Sam", "equipment": "home_gym", "limitations": ["knee"],
        "start_date": "2026-03-04", "bodyweight_lb": 170,
    })
    assert parse_intake(original.to_dict()) == original


def test_questions_cover_every_intake_field_and_use_known_choices():
    keys = {q.key for q in QUESTIONS}
    assert keys == set(parse_intake(MINIMAL).to_dict())
    by_key = {q.key: q for q in QUESTIONS}
    assert {v for v, _ in by_key["equipment"].choices} == set(ALL_EQUIPMENT)
    assert {v for v, _ in by_key["limitations"].choices} == set(ALL_LIMITATIONS)
    assert {v for v, _ in by_key["goal"].choices} == {g.value for g in Goal}


def test_every_preset_lists_only_real_equipment():
    for name, tags in EQUIPMENT_PRESETS.items():
        assert set(tags) <= set(ALL_EQUIPMENT), name
