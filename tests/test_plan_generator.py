import itertools
import os
import sys
from datetime import timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.exercise_library import ALL_LIMITATIONS, EXERCISES_BY_ID, Impact
from src.plan_generator import MIN_EXERCISES_PER_SESSION, generate_plan
from src.programming import PEAK_WEEK, TOTAL_DAYS, Role
from src.questionnaire import EQUIPMENT_PRESETS, Goal, parse_intake

BASE = {
    "name": "Test Subject",
    "age": 34,
    "goal": "muscle_gain",
    "experience": 2,
    "days_per_week": 4,
    "session_minutes": 60,
    "equipment": "full_gym",
    "start_date": "2026-01-05",
}


def build(**overrides):
    return generate_plan(parse_intake(BASE | overrides))


# A spread of realistic people, used by the whole-plan invariant tests.
PROFILES = [
    pytest.param({}, id="default"),
    pytest.param({"goal": "fat_loss", "days_per_week": 5, "session_minutes": 45},
                 id="fat-loss-5day"),
    pytest.param({"goal": "strength", "experience": 3, "days_per_week": 4,
                  "session_minutes": 90}, id="advanced-strength"),
    pytest.param({"goal": "endurance", "days_per_week": 6, "session_minutes": 50},
                 id="endurance-6day"),
    pytest.param({"goal": "general_fitness", "experience": 1, "days_per_week": 2,
                  "session_minutes": 30, "equipment": "bodyweight"},
                 id="bodyweight-beginner"),
    pytest.param({"goal": "athleticism", "experience": 3, "days_per_week": 5,
                  "session_minutes": 75, "equipment": "home_gym"},
                 id="home-gym-athlete"),
    pytest.param({"age": 68, "goal": "general_fitness", "experience": 1,
                  "days_per_week": 3, "session_minutes": 40,
                  "equipment": "dumbbells_only", "limitations": ["knee", "lower_back"],
                  "low_impact_only": True}, id="older-adult-limited"),
    pytest.param({"goal": "muscle_gain", "days_per_week": 6, "session_minutes": 120,
                  "limitations": ["shoulder", "wrist"]}, id="six-day-shoulder-wrist"),
]


# --- Shape of the plan ------------------------------------------------------


@pytest.mark.parametrize("overrides", PROFILES)
def test_plan_is_exactly_ninety_consecutive_days(overrides):
    plan = build(**overrides)
    assert len(plan.days) == TOTAL_DAYS
    assert [d.day_number for d in plan.days] == list(range(1, TOTAL_DAYS + 1))
    start = plan.intake.start_date
    assert [d.day_date for d in plan.days] == [
        start + timedelta(days=i) for i in range(TOTAL_DAYS)
    ]


@pytest.mark.parametrize("overrides", PROFILES)
def test_every_day_is_either_a_session_or_a_rest_day_with_guidance(overrides):
    for day in build(**overrides).days:
        if day.kind == "training":
            assert day.session is not None
            assert day.session.name
        else:
            assert day.session is None
            assert day.note.strip(), f"day {day.day_number} has no rest guidance"


@pytest.mark.parametrize("days_per_week", range(2, 7))
def test_weeks_one_to_twelve_hold_the_requested_frequency(days_per_week):
    plan = build(days_per_week=days_per_week)
    for week in range(1, PEAK_WEEK):
        sessions = [d for d in plan.week(week) if d.kind == "training"]
        assert len(sessions) == days_per_week, f"week {week}"


@pytest.mark.parametrize("days_per_week", range(2, 7))
def test_retest_week_tapers_to_at_most_three_sessions(days_per_week):
    plan = build(days_per_week=days_per_week)
    peak = [d for d in plan.week(PEAK_WEEK) if d.kind == "training"]
    assert 1 <= len(peak) <= min(3, days_per_week)
    assert all("Retest" in d.session.name for d in peak)


@pytest.mark.parametrize("overrides", PROFILES)
def test_sessions_never_repeat_an_exercise_within_themselves(overrides):
    for day in build(**overrides).training_days:
        ids = [e.exercise.id for e in day.session.exercises]
        assert len(set(ids)) == len(ids), f"day {day.day_number}: {ids}"


# --- Honouring the answers --------------------------------------------------


@pytest.mark.parametrize("overrides", PROFILES)
def test_no_session_exceeds_the_time_the_person_has(overrides):
    plan = build(**overrides)
    limit = plan.intake.session_minutes
    for day in plan.training_days:
        assert day.session.est_minutes <= limit, (
            f"day {day.day_number} needs {day.session.est_minutes} min "
            f"but only {limit} were available"
        )


@pytest.mark.parametrize("overrides", PROFILES)
def test_every_session_prescribes_real_work(overrides):
    for day in build(**overrides).training_days:
        assert len(day.session.exercises) >= MIN_EXERCISES_PER_SESSION
        assert day.session.warmup and day.session.cooldown
        for item in day.session.exercises:
            assert item.detail.strip()
            if item.prescription:
                assert item.prescription.sets >= 1


@pytest.mark.parametrize("preset", sorted(EQUIPMENT_PRESETS))
def test_plans_only_use_equipment_the_person_has(preset):
    plan = build(equipment=preset)
    available = plan.intake.equipment
    for day in plan.training_days:
        for item in day.session.exercises:
            assert item.exercise.equipment <= available, (
                f"{item.name} needs {sorted(item.exercise.equipment)}, "
                f"person has {sorted(available)}"
            )


@pytest.mark.parametrize("limitation", sorted(ALL_LIMITATIONS))
def test_flagged_joints_are_never_loaded_anywhere_in_the_plan(limitation):
    plan = build(limitations=[limitation], equipment="full_gym")
    for day in plan.training_days:
        for item in day.session.exercises:
            assert limitation not in item.exercise.avoid_if, (
                f"day {day.day_number} prescribes {item.name} to someone "
                f"working around their {limitation}"
            )


def test_multiple_limitations_are_all_respected_at_once():
    limits = ["knee", "lower_back", "shoulder"]
    plan = build(limitations=limits, equipment="full_gym")
    for day in plan.training_days:
        for item in day.session.exercises:
            assert not (item.exercise.avoid_if & set(limits)), item.name


def test_low_impact_request_removes_all_jumping_and_running():
    plan = build(low_impact_only=True, equipment="full_gym", goal="fat_loss")
    for day in plan.training_days:
        for item in day.session.exercises:
            assert item.exercise.impact is Impact.LOW, item.name


@pytest.mark.parametrize("level", [1, 2, 3])
def test_nobody_is_given_an_exercise_above_their_experience(level):
    plan = build(experience=level, equipment="full_gym")
    for day in plan.training_days:
        for item in day.session.exercises:
            assert int(item.exercise.min_level) <= level, item.name


# --- Programming quality ----------------------------------------------------


def test_main_lifts_hold_steady_inside_a_block_so_load_can_progress():
    plan = build()
    for block_start in (1, 5, 9):
        weeks = range(block_start, block_start + 4)
        by_template: dict[str, set[tuple[str, ...]]] = {}
        for week in weeks:
            for day in plan.week(week):
                if day.kind != "training":
                    continue
                mains = tuple(
                    e.exercise.id for e in day.session.exercises
                    if e.role is Role.PRIMARY
                )
                by_template.setdefault(day.session.template_key, set()).add(mains)
        for template, variants in by_template.items():
            assert len(variants) == 1, (
                f"{template} changed its main lifts inside block starting "
                f"week {block_start}: {variants}"
            )


def test_main_lifts_rotate_between_blocks_to_keep_the_plan_fresh():
    plan = build()
    picks = []
    for week in (1, 5, 9):
        day = next(
            d for d in plan.week(week)
            if d.kind == "training" and d.session.template_key == "lower_a"
        )
        picks.append(tuple(
            e.exercise.id for e in day.session.exercises if e.role is Role.PRIMARY
        ))
    assert len(set(picks)) > 1, f"same main lifts all 90 days: {picks}"


def test_deload_weeks_cut_volume_against_the_week_before():
    plan = build()

    def week_sets(week):
        return sum(
            e.prescription.sets
            for d in plan.week(week) if d.kind == "training"
            for e in d.session.exercises if e.prescription
        )

    for deload in (4, 8, 12):
        assert week_sets(deload) < week_sets(deload - 1), f"week {deload}"


def test_retest_sessions_ask_for_a_recorded_amrap():
    plan = build()
    peak = [d for d in plan.week(PEAK_WEEK) if d.kind == "training"]
    assert peak
    for day in peak:
        mains = [e for e in day.session.exercises if e.role is Role.PRIMARY]
        assert mains
        assert all("AMRAP" in e.note for e in mains)


def test_retest_uses_the_lifts_from_the_final_training_block():
    plan = build()
    block_three = {
        e.exercise.id
        for week in range(9, 13)
        for d in plan.week(week) if d.kind == "training"
        for e in d.session.exercises if e.role is Role.PRIMARY
    }
    retest = {
        e.exercise.id
        for d in plan.week(PEAK_WEEK) if d.kind == "training"
        for e in d.session.exercises if e.role is Role.PRIMARY
    }
    assert retest <= block_three, retest - block_three


def test_a_week_of_training_covers_push_pull_and_legs():
    for days in range(2, 7):
        plan = build(days_per_week=days)
        patterns = {
            e.exercise.pattern.value
            for d in plan.week(1) if d.kind == "training"
            for e in d.session.exercises
        }
        assert any("push" in p for p in patterns), days
        assert any("pull" in p for p in patterns), days
        assert patterns & {"squat", "hinge", "lunge"}, days


def test_main_lifts_are_loadable_when_the_person_has_weights():
    plan = build(equipment="full_gym")
    mains = [
        e for d in plan.training_days for e in d.session.exercises
        if e.role is Role.PRIMARY
    ]
    assert mains
    assert all(e.exercise.is_loadable for e in mains)


def test_supersets_never_pair_two_main_lifts():
    for overrides in ({}, {"session_minutes": 45}, {"days_per_week": 6}):
        for day in build(**overrides).training_days:
            groups: dict[int, list] = {}
            for item in day.session.exercises:
                if item.superset_group is not None:
                    groups.setdefault(item.superset_group, []).append(item)
            for members in groups.values():
                assert len(members) == 2
                assert Role.PRIMARY not in {m.role for m in members}


# --- Determinism ------------------------------------------------------------


def test_identical_answers_always_produce_an_identical_plan():
    assert build().to_dict() == build().to_dict()


def test_different_answers_produce_different_plans():
    assert build().to_dict() != build(goal="strength").to_dict()
    assert build().to_dict() != build(days_per_week=3).to_dict()


# --- Nothing in the answer space crashes the generator ----------------------


@pytest.mark.parametrize(
    "goal,days,minutes",
    list(itertools.product([g.value for g in Goal], [2, 4, 6], [20, 60, 120])),
)
def test_every_goal_frequency_and_duration_combination_generates(goal, days, minutes):
    plan = build(goal=goal, days_per_week=days, session_minutes=minutes)
    assert len(plan.days) == TOTAL_DAYS
    assert plan.summary["training_sessions"] > 0


def test_the_most_constrained_person_still_gets_a_usable_plan():
    plan = build(
        age=75, experience=1, days_per_week=2, session_minutes=20,
        equipment="bodyweight", limitations=list(ALL_LIMITATIONS),
        low_impact_only=True,
    )
    assert len(plan.days) == TOTAL_DAYS
    for day in plan.training_days:
        assert day.session.exercises
        for item in day.session.exercises:
            assert not item.exercise.equipment
            assert item.exercise.impact is Impact.LOW


def test_summary_counts_match_the_generated_days():
    plan = build()
    assert plan.summary["training_sessions"] == len(plan.training_days)
    assert plan.summary["rest_days"] == TOTAL_DAYS - len(plan.training_days)
    assert plan.summary["training_sessions"] + plan.summary["rest_days"] == TOTAL_DAYS
    ids = {e.exercise.id for d in plan.training_days for e in d.session.exercises}
    assert plan.summary["distinct_exercises"] == len(ids)
    assert all(i in EXERCISES_BY_ID for i in ids)


def test_notes_warn_about_deloads_and_carry_a_disclaimer():
    notes = " ".join(build().notes).lower()
    assert "deload" in notes
    assert "not medical advice" in notes


def test_notes_mention_the_persons_own_restrictions():
    notes = " ".join(build(limitations=["knee"], low_impact_only=True).notes).lower()
    assert "knee" in notes
    assert "low-impact" in notes
