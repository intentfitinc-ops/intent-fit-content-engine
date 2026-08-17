import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.exercise_library import (
    ALL_EQUIPMENT,
    ALL_LIMITATIONS,
    EXERCISES,
    EXERCISES_BY_ID,
    Impact,
    Level,
    Pattern,
    by_pattern,
    filter_exercises,
)
from src.programming import ALL_TEMPLATES

# Patterns that a session template can ask for.
TEMPLATE_PATTERNS = {
    slot.pattern for template in ALL_TEMPLATES.values() for slot in template.slots
}

# These two need external load or a bar by definition, so an equipment-free
# plan cannot fill them — the generator substitutes a related pattern instead
# (see test_plan_generator.py).
LOAD_DEPENDENT_PATTERNS = {Pattern.CARRY, Pattern.VERTICAL_PULL}


def test_ids_are_unique():
    assert len(EXERCISES_BY_ID) == len(EXERCISES)


def test_names_are_unique_within_a_pattern():
    """Names may repeat across patterns — a glute bridge is both a warm-up
    drill and a working hinge — but never inside one pattern, where a repeat
    would mean two library entries competing for the same slot."""
    for pattern in Pattern:
        names = [ex.name for ex in by_pattern(pattern)]
        assert len(set(names)) == len(names), pattern


def test_every_exercise_is_fully_tagged():
    for ex in EXERCISES:
        assert ex.equipment <= set(ALL_EQUIPMENT), ex.id
        assert ex.avoid_if <= set(ALL_LIMITATIONS), ex.id
        assert ex.primary_muscles, ex.id
        assert ex.cue.strip(), ex.id
        assert isinstance(ex.impact, Impact), ex.id


def test_every_template_pattern_has_exercises():
    for pattern in TEMPLATE_PATTERNS:
        assert by_pattern(pattern), pattern


@pytest.mark.parametrize(
    "pattern",
    sorted(TEMPLATE_PATTERNS - LOAD_DEPENDENT_PATTERNS, key=lambda p: p.value),
)
def test_every_template_pattern_is_fillable_with_no_equipment(pattern):
    """A beginner training at home with nothing but a floor.

    This is the invariant that keeps bodyweight plans complete: without it a
    whole movement pattern — pulling, most obviously — silently disappears
    from the plan.
    """
    assert filter_exercises(
        pattern, equipment=frozenset(), level=Level.BEGINNER
    ), f"no equipment-free option for {pattern.value}"


# The patterns a plan cannot do without. Accessory patterns may legitimately
# empty out for a given limitation — the generator substitutes a related
# pattern for those — but these six must always survive.
ESSENTIAL_PATTERNS = (
    Pattern.SQUAT, Pattern.HINGE, Pattern.HORIZONTAL_PUSH,
    Pattern.HORIZONTAL_PULL, Pattern.CORE, Pattern.CONDITIONING,
)


@pytest.mark.parametrize("limitation", sorted(ALL_LIMITATIONS))
def test_one_limitation_never_empties_an_essential_pattern(limitation):
    """Someone with one bad joint and no equipment can still train everything.

    Wrist pain, for instance, rules out every floor push-up variation, so the
    library has to carry a wrist-neutral option or the plan loses pushing
    entirely.
    """
    for pattern in ESSENTIAL_PATTERNS:
        assert filter_exercises(
            pattern,
            equipment=frozenset(),
            level=Level.BEGINNER,
            limitations=frozenset({limitation}),
        ), f"{pattern.value} is empty for someone working around {limitation}"


def test_filter_excludes_unavailable_equipment():
    results = filter_exercises(
        Pattern.SQUAT, equipment=frozenset(), level=Level.ADVANCED
    )
    assert results
    assert all(not ex.equipment for ex in results)


def test_filter_excludes_exercises_above_the_persons_level():
    results = filter_exercises(
        Pattern.SQUAT, equipment=frozenset(ALL_EQUIPMENT), level=Level.BEGINNER
    )
    assert all(ex.min_level is Level.BEGINNER for ex in results)


def test_filter_excludes_contraindicated_exercises():
    results = filter_exercises(
        Pattern.HINGE,
        equipment=frozenset(ALL_EQUIPMENT),
        level=Level.ADVANCED,
        limitations=frozenset({"lower_back"}),
    )
    assert results
    assert all("lower_back" not in ex.avoid_if for ex in results)
    assert "conventional_deadlift" not in {ex.id for ex in results}


def test_low_impact_filter_removes_jumping_and_running():
    results = filter_exercises(
        Pattern.CONDITIONING,
        equipment=frozenset(ALL_EQUIPMENT),
        level=Level.ADVANCED,
        low_impact_only=True,
    )
    assert results
    assert all(ex.impact is Impact.LOW for ex in results)
    assert {"jump_rope", "run_intervals", "burpees"}.isdisjoint({ex.id for ex in results})


def test_loadable_means_weight_can_be_added_not_just_equipment_used():
    assert EXERCISES_BY_ID["barbell_back_squat"].is_loadable
    assert EXERCISES_BY_ID["goblet_squat"].is_loadable
    # A bench makes a push-up harder but you cannot add 5 lb to it.
    assert not EXERCISES_BY_ID["incline_pushup"].is_loadable
    assert not EXERCISES_BY_ID["pushup"].is_loadable


def test_main_lift_patterns_offer_loadable_options_in_a_full_gym():
    full_gym = frozenset(ALL_EQUIPMENT)
    for pattern in (Pattern.SQUAT, Pattern.HINGE, Pattern.HORIZONTAL_PUSH,
                    Pattern.VERTICAL_PUSH, Pattern.HORIZONTAL_PULL,
                    Pattern.VERTICAL_PULL):
        options = filter_exercises(pattern, equipment=full_gym, level=Level.INTERMEDIATE)
        assert any(ex.is_loadable and ex.is_compound for ex in options), pattern
