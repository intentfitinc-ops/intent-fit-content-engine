"""Programming rules: the 90-day block plan, weekly splits, and set/rep math.

This module holds the training decisions and no assembly logic. It answers
three questions the generator asks over and over:

  * Which block and week is day N in, and is it a deload?
  * Which session types does someone training D days a week run?
  * For this goal, role, and week, how many sets, reps, and how much rest?

Loads are prescribed by RPE and double progression rather than a percentage of
a one-rep max, because the questionnaire never asks for tested maxes.
"""

from dataclasses import dataclass
from enum import Enum

from src.exercise_library import Level, Pattern
from src.questionnaire import Goal

TOTAL_DAYS = 90
DAYS_PER_WEEK = 7


class Role(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    ACCESSORY = "accessory"
    CORE = "core"
    FINISHER = "finisher"


ROLE_LABELS = {
    Role.PRIMARY: "Main lift",
    Role.SECONDARY: "Secondary",
    Role.ACCESSORY: "Accessory",
    Role.CORE: "Core",
    Role.FINISHER: "Conditioning finisher",
}


@dataclass(frozen=True)
class Slot:
    """One position in a session template, filled by exercise selection."""

    pattern: Pattern
    role: Role
    focus: str | None = None  # optional primary-muscle filter, e.g. "triceps"


@dataclass(frozen=True)
class SessionTemplate:
    key: str
    name: str
    slots: tuple[Slot, ...]


@dataclass(frozen=True)
class Block:
    index: int  # 1-based
    name: str
    first_week: int
    last_week: int
    focus: str


BLOCKS: tuple[Block, ...] = (
    Block(1, "Foundation", 1, 4,
          "Groove technique and build a work capacity base. Volume climbs, "
          "loads stay controllable."),
    Block(2, "Build", 5, 8,
          "More total sets on the main lifts. This is the block where most of "
          "the muscle and work capacity is added."),
    Block(3, "Intensify", 9, 12,
          "Volume backs off slightly and intensity rises. Reps get heavier and "
          "closer to failure."),
    Block(4, "Peak & Retest", 13, 13,
          "Six days of reduced volume and retesting, so you finish the 90 days "
          "with numbers to compare against week 1."),
)

DELOAD_WEEKS = frozenset({4, 8, 12})
PEAK_WEEK = 13


def week_of_day(day_number: int) -> int:
    """1-based training week containing 1-based `day_number`."""
    return (day_number - 1) // DAYS_PER_WEEK + 1


def block_for_week(week: int) -> Block:
    for block in BLOCKS:
        if block.first_week <= week <= block.last_week:
            return block
    raise ValueError(f"week {week} is outside the 90-day plan")


def week_in_block(week: int) -> int:
    """1-based position of `week` inside its block."""
    return week - block_for_week(week).first_week + 1


def is_deload(week: int) -> bool:
    return week in DELOAD_WEEKS


# --- Splits -----------------------------------------------------------------

_FULL_A = SessionTemplate("full_a", "Full Body A", (
    Slot(Pattern.SQUAT, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PUSH, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PULL, Role.PRIMARY),
    Slot(Pattern.HINGE, Role.SECONDARY),
    Slot(Pattern.SHOULDERS, Role.ACCESSORY),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_FULL_B = SessionTemplate("full_b", "Full Body B", (
    Slot(Pattern.HINGE, Role.PRIMARY),
    Slot(Pattern.VERTICAL_PULL, Role.PRIMARY),
    Slot(Pattern.VERTICAL_PUSH, Role.PRIMARY),
    Slot(Pattern.LUNGE, Role.SECONDARY),
    Slot(Pattern.ARMS, Role.ACCESSORY),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_FULL_C = SessionTemplate("full_c", "Full Body C", (
    Slot(Pattern.LUNGE, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PULL, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PUSH, Role.PRIMARY),
    Slot(Pattern.SQUAT, Role.SECONDARY),
    Slot(Pattern.CALVES, Role.ACCESSORY),
    Slot(Pattern.CARRY, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_UPPER_A = SessionTemplate("upper_a", "Upper A — Press Focus", (
    Slot(Pattern.HORIZONTAL_PUSH, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PULL, Role.PRIMARY),
    Slot(Pattern.VERTICAL_PUSH, Role.SECONDARY),
    Slot(Pattern.VERTICAL_PULL, Role.SECONDARY),
    Slot(Pattern.SHOULDERS, Role.ACCESSORY),
    Slot(Pattern.ARMS, Role.ACCESSORY, focus="triceps"),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_UPPER_B = SessionTemplate("upper_b", "Upper B — Pull Focus", (
    Slot(Pattern.VERTICAL_PULL, Role.PRIMARY),
    Slot(Pattern.VERTICAL_PUSH, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PULL, Role.SECONDARY),
    Slot(Pattern.HORIZONTAL_PUSH, Role.SECONDARY),
    Slot(Pattern.ARMS, Role.ACCESSORY, focus="biceps"),
    Slot(Pattern.SHOULDERS, Role.ACCESSORY),
    Slot(Pattern.CARRY, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_LOWER_A = SessionTemplate("lower_a", "Lower A — Squat Focus", (
    Slot(Pattern.SQUAT, Role.PRIMARY),
    Slot(Pattern.HINGE, Role.SECONDARY),
    Slot(Pattern.LUNGE, Role.SECONDARY),
    Slot(Pattern.LEGS_ISO, Role.ACCESSORY),
    Slot(Pattern.CALVES, Role.ACCESSORY),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_LOWER_B = SessionTemplate("lower_b", "Lower B — Hinge Focus", (
    Slot(Pattern.HINGE, Role.PRIMARY),
    Slot(Pattern.SQUAT, Role.SECONDARY),
    Slot(Pattern.LUNGE, Role.SECONDARY),
    Slot(Pattern.LEGS_ISO, Role.ACCESSORY),
    Slot(Pattern.CALVES, Role.ACCESSORY),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_PUSH = SessionTemplate("push", "Push", (
    Slot(Pattern.HORIZONTAL_PUSH, Role.PRIMARY),
    Slot(Pattern.VERTICAL_PUSH, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PUSH, Role.SECONDARY),
    Slot(Pattern.SHOULDERS, Role.ACCESSORY),
    Slot(Pattern.ARMS, Role.ACCESSORY, focus="triceps"),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_PULL = SessionTemplate("pull", "Pull", (
    Slot(Pattern.VERTICAL_PULL, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PULL, Role.PRIMARY),
    Slot(Pattern.HORIZONTAL_PULL, Role.SECONDARY),
    Slot(Pattern.SHOULDERS, Role.ACCESSORY, focus="rear_delts"),
    Slot(Pattern.ARMS, Role.ACCESSORY, focus="biceps"),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_LEGS = SessionTemplate("legs", "Legs", (
    Slot(Pattern.SQUAT, Role.PRIMARY),
    Slot(Pattern.HINGE, Role.PRIMARY),
    Slot(Pattern.LUNGE, Role.SECONDARY),
    Slot(Pattern.LEGS_ISO, Role.ACCESSORY),
    Slot(Pattern.CALVES, Role.ACCESSORY),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CONDITIONING, Role.FINISHER),
))

_CONDITIONING_DAY = SessionTemplate("conditioning", "Conditioning & Core", (
    Slot(Pattern.CONDITIONING, Role.PRIMARY),
    Slot(Pattern.CARRY, Role.SECONDARY),
    Slot(Pattern.CORE, Role.CORE),
    Slot(Pattern.CORE, Role.CORE),
))

ALL_TEMPLATES = {
    t.key: t for t in (
        _FULL_A, _FULL_B, _FULL_C, _UPPER_A, _UPPER_B, _LOWER_A, _LOWER_B,
        _PUSH, _PULL, _LEGS, _CONDITIONING_DAY,
    )
}

# Which session types run on which training day of the week, by frequency.
# Goal-specific overrides come next.
_BASE_SPLITS: dict[int, tuple[SessionTemplate, ...]] = {
    2: (_FULL_A, _FULL_B),
    3: (_FULL_A, _FULL_B, _FULL_C),
    4: (_UPPER_A, _LOWER_A, _UPPER_B, _LOWER_B),
    5: (_UPPER_A, _LOWER_A, _PUSH, _PULL, _LEGS),
    6: (_PUSH, _PULL, _LEGS, _UPPER_A, _LOWER_A, _CONDITIONING_DAY),
}


def split_for(goal: Goal, days_per_week: int, level: Level) -> tuple[SessionTemplate, ...]:
    """The session types for one training week.

    Beginners stay on full-body work up to 4 days a week because frequency per
    movement matters more than per-muscle volume when technique is still being
    learned. Endurance and fat-loss goals trade one strength day for a
    dedicated conditioning day once there are enough days to spare.
    """
    if level is Level.BEGINNER and days_per_week == 4:
        split = (_FULL_A, _FULL_B, _FULL_C, _UPPER_A)
    else:
        split = _BASE_SPLITS[days_per_week]

    if goal in (Goal.ENDURANCE, Goal.FAT_LOSS) and days_per_week >= 4:
        split = split[:-1] + (_CONDITIONING_DAY,)
    return split


# Training-day offsets inside each 7-day week, chosen to spread rest days out.
_DAY_OFFSETS: dict[int, tuple[int, ...]] = {
    2: (0, 3),
    3: (0, 2, 4),
    4: (0, 1, 3, 4),
    5: (0, 1, 2, 4, 5),
    6: (0, 1, 2, 3, 4, 5),
}


def training_day_offsets(days_per_week: int) -> tuple[int, ...]:
    return _DAY_OFFSETS[days_per_week]


# --- Set / rep / rest prescription -----------------------------------------

@dataclass(frozen=True)
class Scheme:
    sets: int
    rep_low: int
    rep_high: int
    rest_seconds: int


# (goal, role) -> baseline scheme for block 1, week 1.
_SCHEMES: dict[tuple[Goal, Role], Scheme] = {}


def _fill(goal: Goal, primary: Scheme, secondary: Scheme, accessory: Scheme,
          core: Scheme) -> None:
    _SCHEMES[(goal, Role.PRIMARY)] = primary
    _SCHEMES[(goal, Role.SECONDARY)] = secondary
    _SCHEMES[(goal, Role.ACCESSORY)] = accessory
    _SCHEMES[(goal, Role.CORE)] = core


_fill(Goal.STRENGTH,
      Scheme(4, 4, 6, 180), Scheme(3, 6, 8, 150), Scheme(3, 8, 12, 90),
      Scheme(3, 8, 12, 60))
_fill(Goal.MUSCLE_GAIN,
      Scheme(4, 6, 8, 120), Scheme(3, 8, 12, 90), Scheme(3, 12, 15, 75),
      Scheme(3, 10, 15, 60))
_fill(Goal.FAT_LOSS,
      Scheme(3, 8, 10, 90), Scheme(3, 10, 12, 75), Scheme(3, 12, 15, 60),
      Scheme(3, 12, 20, 45))
_fill(Goal.ENDURANCE,
      Scheme(3, 10, 12, 75), Scheme(3, 12, 15, 60), Scheme(2, 15, 20, 45),
      Scheme(3, 15, 20, 45))
_fill(Goal.GENERAL_FITNESS,
      Scheme(3, 8, 10, 120), Scheme(3, 10, 12, 90), Scheme(3, 12, 15, 60),
      Scheme(3, 10, 15, 60))
_fill(Goal.ATHLETICISM,
      Scheme(4, 5, 6, 180), Scheme(3, 8, 10, 120), Scheme(3, 10, 12, 75),
      Scheme(3, 10, 15, 60))

# Extra working sets added to primaries in block 2, removed again in block 3
# where intensity carries the load instead.
_BLOCK_SET_DELTA = {1: 0, 2: 1, 3: 0, 4: -1}

# Base RPE by block, before the within-block weekly ramp.
_BLOCK_BASE_RPE = {1: 6.5, 2: 7.0, 3: 8.0, 4: 7.5}

DELOAD_RPE = 5.5


@dataclass(frozen=True)
class Prescription:
    sets: int
    rep_low: int
    rep_high: int
    rpe: float
    rest_seconds: int

    @property
    def rep_range(self) -> str:
        if self.rep_low == self.rep_high:
            return str(self.rep_low)
        return f"{self.rep_low}–{self.rep_high}"

    def describe(self) -> str:
        return (
            f"{self.sets} × {self.rep_range} @ RPE {self.rpe:g} · "
            f"rest {self.rest_seconds}s"
        )


def prescribe(goal: Goal, role: Role, week: int, level: Level) -> Prescription:
    """Sets, reps, RPE, and rest for one exercise in a given week."""
    scheme = _SCHEMES[(goal, role)]
    block = block_for_week(week)
    position = week_in_block(week)

    sets = scheme.sets
    if role is Role.PRIMARY:
        sets += _BLOCK_SET_DELTA[block.index]
    elif role is Role.SECONDARY and block.index == 2:
        sets += 1

    # Beginners run one fewer set on non-primary work; advanced lifters get an
    # extra accessory set.
    if level is Level.BEGINNER and role in (Role.SECONDARY, Role.ACCESSORY):
        sets -= 1
    elif level is Level.ADVANCED and role is Role.ACCESSORY:
        sets += 1

    rpe = _BLOCK_BASE_RPE[block.index] + 0.5 * (position - 1)
    rep_low, rep_high = scheme.rep_low, scheme.rep_high

    if is_deload(week):
        sets = max(2, round(sets * 0.6))
        rpe = DELOAD_RPE
    elif week == PEAK_WEEK and role is Role.PRIMARY:
        # Retest week: heavier, fewer reps, real intent.
        sets = 3
        rep_low = max(3, rep_low - 2)
        rep_high = max(rep_low, rep_high - 3)
        rpe = 9.0

    sets = max(1, sets)
    rpe = min(rpe, 9.5)
    return Prescription(sets, rep_low, rep_high, rpe, scheme.rest_seconds)


# --- Conditioning -----------------------------------------------------------

# Finisher minutes per session by goal.
_FINISHER_MINUTES = {
    Goal.FAT_LOSS: 14,
    Goal.ENDURANCE: 20,
    Goal.GENERAL_FITNESS: 10,
    Goal.ATHLETICISM: 10,
    Goal.MUSCLE_GAIN: 7,
    Goal.STRENGTH: 6,
}

_INTERVAL_GOALS = frozenset({Goal.FAT_LOSS, Goal.ATHLETICISM, Goal.ENDURANCE})


def conditioning_minutes(goal: Goal, role: Role, week: int) -> int:
    minutes = _FINISHER_MINUTES[goal]
    if role is Role.PRIMARY:  # dedicated conditioning session
        minutes = max(minutes * 2, 25)
    if is_deload(week):
        minutes = max(6, round(minutes * 0.6))
    return minutes


def conditioning_format(goal: Goal, week: int, minutes: int, prefer_intervals: bool) -> str:
    """Human-readable work/rest structure for a conditioning block."""
    if is_deload(week):
        return f"{minutes} min easy, conversational pace (nose breathing the whole way)"
    if prefer_intervals and goal in _INTERVAL_GOALS:
        # Intervals get longer as the blocks progress.
        work = 30 + 10 * (block_for_week(week).index - 1)
        rounds = max(4, round(minutes * 60 / (work + 60)))
        return (
            f"{rounds} rounds: {work}s hard effort (RPE 8) / 60s easy — "
            f"about {minutes} min total"
        )
    return f"{minutes} min steady effort at RPE 6 (you can speak in short sentences)"


# --- Warm-up / cool-down / recovery ----------------------------------------

WARMUP_MINUTES = 8
SHORT_WARMUP_MINUTES = 5
COOLDOWN_MINUTES = 5

PROGRESSION_RULE = (
    "Double progression: start at the bottom of the rep range. When you hit the "
    "top of the range on every set at the prescribed RPE, add load next session "
    "(5–10 lb on lower-body lifts, 2.5–5 lb on upper-body lifts) and drop back "
    "to the bottom of the range."
)

RPE_GUIDE = {
    5.5: "Leave about 5 reps in the tank — this should feel easy.",
    6.0: "Leave about 4 reps in the tank.",
    6.5: "Leave 3–4 reps in the tank.",
    7.0: "Leave about 3 reps in the tank.",
    7.5: "Leave 2–3 reps in the tank.",
    8.0: "Leave about 2 reps in the tank.",
    8.5: "Leave 1–2 reps in the tank.",
    9.0: "Leave 1 rep in the tank.",
    9.5: "All-out set — nothing left in the tank.",
}


def rpe_note(rpe: float) -> str:
    return RPE_GUIDE.get(round(rpe * 2) / 2, "Leave 1–3 reps in the tank.")
