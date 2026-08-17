import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.exercise_library import Level
from src.programming import (
    BLOCKS,
    DELOAD_WEEKS,
    PEAK_WEEK,
    TOTAL_DAYS,
    Role,
    block_for_week,
    conditioning_format,
    conditioning_minutes,
    is_deload,
    prescribe,
    rpe_note,
    split_for,
    training_day_offsets,
    week_in_block,
    week_of_day,
)
from src.questionnaire import Goal

ALL_WEEKS = range(1, 14)


def test_ninety_days_map_onto_thirteen_weeks():
    assert week_of_day(1) == 1
    assert week_of_day(7) == 1
    assert week_of_day(8) == 2
    assert week_of_day(TOTAL_DAYS) == PEAK_WEEK


def test_every_week_belongs_to_exactly_one_block():
    for week in ALL_WEEKS:
        block = block_for_week(week)
        assert block.first_week <= week <= block.last_week
    covered = [w for b in BLOCKS for w in range(b.first_week, b.last_week + 1)]
    assert covered == list(ALL_WEEKS)


def test_deloads_land_at_the_end_of_each_four_week_block():
    assert DELOAD_WEEKS == {4, 8, 12}
    for week in DELOAD_WEEKS:
        assert week_in_block(week) == 4
        assert is_deload(week)


@pytest.mark.parametrize("goal", list(Goal))
@pytest.mark.parametrize("level", list(Level))
def test_effort_rises_within_a_block_then_drops_on_the_deload(goal, level):
    for first_week in (1, 5, 9):
        rpes = [
            prescribe(goal, Role.PRIMARY, first_week + offset, level).rpe
            for offset in range(4)
        ]
        assert rpes[0] < rpes[1] < rpes[2], rpes
        assert rpes[3] < rpes[0], f"deload should be easiest: {rpes}"


@pytest.mark.parametrize("goal", list(Goal))
def test_deload_cuts_volume_not_movement(goal):
    hard = prescribe(goal, Role.PRIMARY, 3, Level.INTERMEDIATE)
    deload = prescribe(goal, Role.PRIMARY, 4, Level.INTERMEDIATE)
    assert deload.sets < hard.sets
    assert (deload.rep_low, deload.rep_high) == (hard.rep_low, hard.rep_high)


@pytest.mark.parametrize("goal", list(Goal))
def test_retest_week_is_heavier_and_shorter(goal):
    build = prescribe(goal, Role.PRIMARY, 9, Level.INTERMEDIATE)
    retest = prescribe(goal, Role.PRIMARY, PEAK_WEEK, Level.INTERMEDIATE)
    assert retest.rpe >= build.rpe
    assert retest.rep_high <= build.rep_high


@pytest.mark.parametrize("goal", list(Goal))
@pytest.mark.parametrize("week", list(ALL_WEEKS))
@pytest.mark.parametrize("level", list(Level))
def test_prescriptions_are_always_sane(goal, week, level):
    for role in (Role.PRIMARY, Role.SECONDARY, Role.ACCESSORY, Role.CORE):
        p = prescribe(goal, role, week, level)
        assert p.sets >= 1
        assert 1 <= p.rep_low <= p.rep_high <= 30
        assert 5.0 <= p.rpe <= 9.5
        assert 30 <= p.rest_seconds <= 240
        assert rpe_note(p.rpe).endswith(".")


def test_strength_work_uses_lower_reps_than_endurance_work():
    strength = prescribe(Goal.STRENGTH, Role.PRIMARY, 1, Level.INTERMEDIATE)
    endurance = prescribe(Goal.ENDURANCE, Role.PRIMARY, 1, Level.INTERMEDIATE)
    assert strength.rep_high < endurance.rep_low
    assert strength.rest_seconds > endurance.rest_seconds


@pytest.mark.parametrize("days", range(2, 7))
@pytest.mark.parametrize("goal", list(Goal))
@pytest.mark.parametrize("level", list(Level))
def test_the_split_has_one_session_per_training_day(days, goal, level):
    split = split_for(goal, days, level)
    assert len(split) == days
    offsets = training_day_offsets(days)
    assert len(offsets) == days
    assert len(set(offsets)) == days
    assert all(0 <= o < 7 for o in offsets)


@pytest.mark.parametrize("days", range(2, 7))
def test_training_days_never_run_more_than_three_in_a_row_below_five_days(days):
    if days >= 5:
        pytest.skip("five and six day splits are consecutive by design")
    offsets = set(training_day_offsets(days))
    streak = longest = 0
    for offset in range(7):
        streak = streak + 1 if offset in offsets else 0
        longest = max(longest, streak)
    assert longest <= 3


@pytest.mark.parametrize("goal", list(Goal))
def test_conditioning_volume_matches_the_goal(goal):
    finisher = conditioning_minutes(goal, Role.FINISHER, 1)
    assert finisher >= 5
    assert conditioning_minutes(goal, Role.PRIMARY, 1) > finisher
    # Deload conditioning never exceeds a normal week; goals with an already
    # short finisher sit on the six-minute floor rather than shrinking further.
    assert conditioning_minutes(goal, Role.FINISHER, 4) <= finisher


def test_fat_loss_gets_more_conditioning_than_strength():
    assert (
        conditioning_minutes(Goal.FAT_LOSS, Role.FINISHER, 1)
        > conditioning_minutes(Goal.STRENGTH, Role.FINISHER, 1)
    )


def test_deload_conditioning_is_always_easy_regardless_of_goal():
    for goal in Goal:
        text = conditioning_format(goal, 4, 10, prefer_intervals=True)
        assert "easy" in text
        assert "hard" not in text
