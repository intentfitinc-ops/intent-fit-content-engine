"""Builds a customised 90-day training plan from questionnaire answers.

The generator is deterministic: the same answers always produce the same plan,
because every random choice is driven by a seed derived from the answers
themselves. Nothing here calls out to a model or a network.

Assembly runs in four steps per training day:

  1. Pick the session template for that weekday from the person's split.
  2. Fill each template slot with a real exercise the person can perform,
     holding the choice steady inside a training block so loads can progress.
  3. Prescribe sets, reps, RPE, and rest for the current week.
  4. Fit the session to the available minutes, trimming lowest-priority work
     and supersetting accessories before anything important is cut.
"""

import random
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from src.exercise_library import (
    Exercise,
    Impact,
    Pattern,
    filter_exercises,
)
from src.programming import (
    BLOCKS,
    COOLDOWN_MINUTES,
    PEAK_WEEK,
    PROGRESSION_RULE,
    SHORT_WARMUP_MINUTES,
    TOTAL_DAYS,
    WARMUP_MINUTES,
    Block,
    Prescription,
    Role,
    SessionTemplate,
    Slot,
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
from src.questionnaire import GOAL_LABELS, Goal, Intake

# Roles in trim-first order: the first entry is dropped first when a session
# doesn't fit its time budget, so a rank of 0 is the most expendable work.
_TRIM_ORDER = (Role.ACCESSORY, Role.CORE, Role.FINISHER, Role.SECONDARY, Role.PRIMARY)
# Goals where conditioning outranks secondary strength work.
_CONDITIONING_FIRST = frozenset({Goal.FAT_LOSS, Goal.ENDURANCE})

# When a slot's pattern has no usable options — a carry with no weights, a
# vertical pull with no bar — fall back to the nearest training equivalent
# rather than silently dropping the slot.
_PATTERN_FALLBACKS: dict[Pattern, tuple[Pattern, ...]] = {
    Pattern.CARRY: (Pattern.CORE,),
    Pattern.VERTICAL_PULL: (Pattern.HORIZONTAL_PULL,),
    Pattern.HORIZONTAL_PULL: (Pattern.VERTICAL_PULL,),
    Pattern.VERTICAL_PUSH: (Pattern.HORIZONTAL_PUSH,),
    Pattern.HORIZONTAL_PUSH: (Pattern.VERTICAL_PUSH,),
    Pattern.LEGS_ISO: (Pattern.LUNGE, Pattern.HINGE),
    Pattern.CALVES: (Pattern.LEGS_ISO,),
    Pattern.ARMS: (Pattern.SHOULDERS, Pattern.CORE),
    Pattern.SHOULDERS: (Pattern.HORIZONTAL_PULL, Pattern.CORE),
    Pattern.SQUAT: (Pattern.LUNGE,),
    Pattern.LUNGE: (Pattern.SQUAT,),
    Pattern.HINGE: (Pattern.LEGS_ISO,),
}

MIN_EXERCISES_PER_SESSION = 2
# Never prescribe a working exercise for fewer than this many sets.
MIN_SETS = 2
SECONDS_PER_REP = 3.5
SETUP_SECONDS = 45
SUPERSET_SETUP_SECONDS = 60
MIN_SUPERSET_REST = 60


@dataclass
class PrescribedExercise:
    """One line of a session: an exercise plus what to do with it."""

    exercise: Exercise
    role: Role
    prescription: Prescription | None = None
    duration_minutes: int | None = None
    detail: str = ""
    note: str = ""
    superset_group: int | None = None
    est_minutes: float = 0.0
    # Lower rank is trimmed first when a session overruns its time budget.
    priority_rank: int = 0

    @property
    def name(self) -> str:
        return self.exercise.name

    def to_dict(self) -> dict:
        data = {
            "exercise_id": self.exercise.id,
            "name": self.exercise.name,
            "pattern": self.exercise.pattern.value,
            "role": self.role.value,
            "detail": self.detail,
            "cue": self.exercise.cue,
            "note": self.note,
            "superset_group": self.superset_group,
            "est_minutes": self.est_minutes,
        }
        if self.prescription:
            data |= {
                "sets": self.prescription.sets,
                "rep_low": self.prescription.rep_low,
                "rep_high": self.prescription.rep_high,
                "rpe": self.prescription.rpe,
                "rest_seconds": self.prescription.rest_seconds,
            }
        if self.duration_minutes is not None:
            data["duration_minutes"] = self.duration_minutes
        return data


@dataclass
class Session:
    template_key: str
    name: str
    warmup: list[str] = field(default_factory=list)
    exercises: list[PrescribedExercise] = field(default_factory=list)
    cooldown: list[str] = field(default_factory=list)
    est_minutes: int = 0
    focus: str = ""
    trimmed: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "template_key": self.template_key,
            "name": self.name,
            "focus": self.focus,
            "warmup": self.warmup,
            "exercises": [e.to_dict() for e in self.exercises],
            "cooldown": self.cooldown,
            "est_minutes": self.est_minutes,
            "trimmed": self.trimmed,
        }


@dataclass
class PlannedDay:
    day_number: int
    day_date: date
    week: int
    block_name: str
    kind: str  # "training" | "rest"
    session: Session | None = None
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "day": self.day_number,
            "date": self.day_date.isoformat(),
            "week": self.week,
            "block": self.block_name,
            "kind": self.kind,
            "note": self.note,
            "session": self.session.to_dict() if self.session else None,
        }


@dataclass
class Plan:
    intake: Intake
    days: list[PlannedDay]
    blocks: list[Block]
    summary: dict
    notes: list[str]

    @property
    def training_days(self) -> list[PlannedDay]:
        return [d for d in self.days if d.kind == "training"]

    def week(self, number: int) -> list[PlannedDay]:
        return [d for d in self.days if d.week == number]

    def to_dict(self) -> dict:
        return {
            "intake": self.intake.to_dict(),
            "summary": self.summary,
            "blocks": [
                {
                    "index": b.index,
                    "name": b.name,
                    "weeks": f"{b.first_week}–{b.last_week}",
                    "focus": b.focus,
                }
                for b in self.blocks
            ],
            "notes": self.notes,
            "days": [d.to_dict() for d in self.days],
        }


# --- Exercise selection -----------------------------------------------------


def _candidate_pool(intake: Intake, slot: Slot) -> list[Exercise]:
    """Exercises that fit the slot and the person, best-fit first."""
    candidates = filter_exercises(
        slot.pattern,
        equipment=intake.equipment,
        level=intake.experience,
        limitations=intake.limitations,
        low_impact_only=intake.low_impact_only,
    )
    if not candidates:
        return []

    if slot.focus:
        focused = [c for c in candidates if slot.focus in c.primary_muscles]
        if focused:
            candidates = focused

    if slot.role is Role.PRIMARY:
        # Main lifts should be compound and loadable, so progression has
        # somewhere to go. Only narrow if such options actually exist.
        compounds = [c for c in candidates if c.is_compound]
        if compounds:
            candidates = compounds
        loadable = [c for c in candidates if c.is_loadable]
        if loadable:
            candidates = loadable
        candidates = _hardest_half(candidates)

    return candidates


def _hardest_half(candidates: list[Exercise]) -> list[Exercise]:
    """Keep the most demanding half of a main-lift pool.

    Everything in the pool is already safe and available, so the only question
    is which options are worth a main-lift slot. Sorting by required experience
    and keeping the top half stops an intermediate with a full rack from being
    handed a goblet squat as their heaviest lift of the day, while leaving
    enough options to rotate between blocks.
    """
    if len(candidates) < 3:
        return candidates
    ranked = sorted(candidates, key=lambda c: -int(c.min_level))
    return ranked[: max(2, (len(ranked) + 1) // 2)]


def _select(
    intake: Intake,
    slot: Slot,
    block_index: int,
    template_key: str,
    slot_index: int,
    used: set[str],
) -> Exercise | None:
    """Pick one exercise for a slot.

    The choice is stable for a given (person, session type, slot) across a
    whole block, so the same lift is trained for four weeks and can progress.
    Between blocks the pick rotates through the pool, which keeps variety
    without breaking progression mid-block.
    """
    pool = _candidate_pool(intake, slot)
    for fallback in _PATTERN_FALLBACKS.get(slot.pattern, ()):
        if pool:
            break
        pool = _candidate_pool(intake, replace(slot, pattern=fallback, focus=None))
    if not pool:
        return None

    rng = random.Random(f"{intake.seed}|{template_key}|{slot_index}|{slot.pattern.value}")
    start = rng.randrange(len(pool))
    offset = (start + block_index - 1) % len(pool)

    for step in range(len(pool)):
        candidate = pool[(offset + step) % len(pool)]
        if candidate.id not in used:
            return candidate
    return None  # every option is already in this session


# --- Session assembly -------------------------------------------------------


def _work_seconds(p: Prescription) -> float:
    return p.rep_high * SECONDS_PER_REP + 10


def _solo_minutes(p: Prescription) -> float:
    return (SETUP_SECONDS + p.sets * (_work_seconds(p) + p.rest_seconds)) / 60


def _pair_minutes(a: Prescription, b: Prescription) -> float:
    rest = max(MIN_SUPERSET_REST, min(a.rest_seconds, b.rest_seconds))
    sets = max(a.sets, b.sets)
    seconds = SUPERSET_SETUP_SECONDS + sets * (
        _work_seconds(a) + _work_seconds(b) + rest
    )
    return seconds / 60


def _conditioning_detail(
    intake: Intake, exercise: Exercise, week: int, minutes: int
) -> str:
    prefer_intervals = (
        exercise.impact is not Impact.LOW
        or "anaerobic" in exercise.primary_muscles
    )
    return conditioning_format(intake.goal, week, minutes, prefer_intervals)


def _build_conditioning(
    intake: Intake, slot: Slot, week: int, block_index: int, template_key: str,
    slot_index: int, used: set[str],
) -> PrescribedExercise | None:
    exercise = _select(intake, slot, block_index, template_key, slot_index, used)
    if exercise is None:
        return None
    minutes = conditioning_minutes(intake.goal, slot.role, week)
    detail = _conditioning_detail(intake, exercise, week, minutes)
    return PrescribedExercise(
        exercise=exercise,
        role=slot.role,
        duration_minutes=minutes,
        detail=detail,
        est_minutes=float(minutes),
    )


def _warmup_for(intake: Intake, template: SessionTemplate, rng: random.Random) -> list[str]:
    pool = filter_exercises(
        Pattern.WARMUP,
        equipment=intake.equipment,
        level=intake.experience,
        limitations=intake.limitations,
    )
    picks = pool[:] if len(pool) <= 5 else rng.sample(pool, 5)
    items = ["2–3 min easy cardio or brisk walking to raise body temperature"]
    items += [f"{ex.name} — {ex.cue}" for ex in picks]
    items.append(
        "Then 2 ramp-up sets of the first main lift: ~50% and ~75% of your "
        "working weight for a few reps."
    )
    return items


def _cooldown_for(intake: Intake, rng: random.Random) -> list[str]:
    pool = filter_exercises(
        Pattern.MOBILITY,
        equipment=intake.equipment,
        level=intake.experience,
        limitations=intake.limitations,
    )
    picks = pool[:] if len(pool) <= 3 else rng.sample(pool, 3)
    return [f"{ex.name} — {ex.cue}" for ex in picks]


def _trim_priority(intake: Intake) -> dict[Role, int]:
    order = list(_TRIM_ORDER)
    if intake.goal in _CONDITIONING_FIRST:
        order.remove(Role.FINISHER)
        order.insert(order.index(Role.SECONDARY) + 1, Role.FINISHER)
    return {role: i for i, role in enumerate(order)}


_PUSH_PATTERNS = frozenset({Pattern.HORIZONTAL_PUSH, Pattern.VERTICAL_PUSH})
_PULL_PATTERNS = frozenset({Pattern.HORIZONTAL_PULL, Pattern.VERTICAL_PULL})
_ALWAYS_PAIRABLE = frozenset({Pattern.CORE, Pattern.CALVES, Pattern.CARRY})


def _pairable(a: PrescribedExercise, b: PrescribedExercise) -> bool:
    """Whether two adjacent exercises can be run as a superset.

    Main lifts are never supersetted — they need full recovery to progress.
    Everything else pairs when the two don't compete for the same muscle:
    accessory and core work, and antagonist push/pull pairs, which is how
    upper-body days get done inside an hour in the real world.
    """
    if Role.PRIMARY in (a.role, b.role):
        return False
    if not (a.prescription and b.prescription):
        return False
    if {a.role, b.role} <= {Role.ACCESSORY, Role.CORE}:
        return True
    patterns = {a.exercise.pattern, b.exercise.pattern}
    if patterns & _ALWAYS_PAIRABLE:
        return True
    return bool(patterns & _PUSH_PATTERNS) and bool(patterns & _PULL_PATTERNS)


def _apply_supersets(items: list[PrescribedExercise]) -> None:
    """Pair adjacent non-competing work so the session actually fits."""
    for item in items:
        item.superset_group = None
    group = 1
    index = 0
    while index < len(items) - 1:
        a, b = items[index], items[index + 1]
        if _pairable(a, b):
            a.superset_group = b.superset_group = group
            paired = _pair_minutes(a.prescription, b.prescription)
            a.est_minutes = round(paired / 2, 1)
            b.est_minutes = round(paired / 2, 1)
            group += 1
            index += 2
        else:
            if a.prescription:
                a.est_minutes = round(_solo_minutes(a.prescription), 1)
            index += 1
    last = items[-1] if items else None
    if last is not None and last.superset_group is None and last.prescription:
        last.est_minutes = round(_solo_minutes(last.prescription), 1)


def _detail_for(exercise: Exercise, p: Prescription) -> str:
    suffix = " per side" if exercise.unilateral else ""
    return p.describe().replace(f"× {p.rep_range}", f"× {p.rep_range}{suffix}", 1)


def _refresh(item: PrescribedExercise) -> None:
    if item.prescription:
        item.detail = _detail_for(item.exercise, item.prescription)
        item.est_minutes = round(_solo_minutes(item.prescription), 1)


def _total_minutes(items: list[PrescribedExercise]) -> float:
    return sum(i.est_minutes for i in items)


# Rest compression passes applied, in order, before any exercise is cut:
# (multiplier, roles affected, floor in seconds).
_REST_COMPRESSION = (
    (0.75, frozenset({Role.SECONDARY, Role.ACCESSORY, Role.CORE}), 45),
    (0.80, frozenset({Role.PRIMARY}), 75),
)


def _compress_rest(items: list[PrescribedExercise], budget: float) -> bool:
    """Tighten rest periods to fit the clock before dropping any exercise.

    Someone with 30 minutes is better served by the full movement list at a
    brisker pace than by two exercises and long rests, so accessory rest gives
    way first and main-lift rest only if that wasn't enough.
    """
    compressed = False
    for factor, roles, floor in _REST_COMPRESSION:
        if _total_minutes(items) <= budget:
            break
        for item in items:
            if item.role not in roles or not item.prescription:
                continue
            tightened = max(floor, int(item.prescription.rest_seconds * factor))
            if tightened < item.prescription.rest_seconds:
                item.prescription = replace(item.prescription, rest_seconds=tightened)
                _refresh(item)
                compressed = True
        _apply_supersets(items)
    return compressed


MIN_CONDITIONING_MINUTES = 5


def _shrink_conditioning(
    items: list[PrescribedExercise], budget: float, intake: Intake, week: int
) -> bool:
    """Shorten conditioning blocks to fit the clock.

    A conditioning session has no sets to shave, so without this a dedicated
    cardio day would either overrun the time available or lose its core work
    to make room for a block of cardio that was too long to begin with.
    """
    shrunk = False
    while _total_minutes(items) > budget:
        overflow = _total_minutes(items) - budget
        resizable = [
            i for i in items
            if i.duration_minutes and i.duration_minutes > MIN_CONDITIONING_MINUTES
        ]
        if not resizable:
            break
        target = max(resizable, key=lambda i: i.duration_minutes)
        minutes = max(
            MIN_CONDITIONING_MINUTES,
            target.duration_minutes - max(1, int(overflow + 0.999)),
        )
        target.duration_minutes = minutes
        target.est_minutes = float(minutes)
        target.detail = _conditioning_detail(intake, target.exercise, week, minutes)
        shrunk = True
    return shrunk


def _fit_to_budget(
    items: list[PrescribedExercise], budget: float
) -> tuple[list[PrescribedExercise], list[str], bool]:
    """Make a session fit `budget` minutes, sacrificing the least useful work.

    Three passes, in the order a coach would use them: drop the marginal
    accessories, then shave sets off what's left, and only as a last resort cut
    into the main movements. Returns the surviving exercises, the names of
    anything cut, and whether sets had to be reduced.
    """
    kept = items[:]
    trimmed: list[str] = []
    primaries = sum(1 for i in kept if i.role is Role.PRIMARY)
    floor = min(3, max(MIN_EXERCISES_PER_SESSION, primaries))

    def drop_lowest_priority() -> None:
        # Lowest priority rank first; among equals, the latest in the session.
        victim = min(range(len(kept)), key=lambda i: (kept[i].priority_rank, -i))
        trimmed.append(kept[victim].name)
        kept.pop(victim)
        _apply_supersets(kept)

    while _total_minutes(kept) > budget and len(kept) > floor:
        drop_lowest_priority()

    shaved = False
    while _total_minutes(kept) > budget:
        shavable = [
            i for i, item in enumerate(kept)
            if item.prescription and item.prescription.sets > MIN_SETS
        ]
        if not shavable:
            break
        # Take from whatever currently has the most sets.
        index = max(shavable, key=lambda i: (kept[i].prescription.sets, i))
        item = kept[index]
        item.prescription = replace(
            item.prescription, sets=item.prescription.sets - 1
        )
        _refresh(item)
        _apply_supersets(kept)
        shaved = True

    while _total_minutes(kept) > budget and len(kept) > MIN_EXERCISES_PER_SESSION:
        drop_lowest_priority()

    return kept, trimmed, shaved


def build_session(
    intake: Intake, template: SessionTemplate, week: int, *, peak: bool = False
) -> Session:
    block = block_for_week(week)
    # Peak-week retests use the block 3 exercise selection so people retest the
    # exact lifts they have been training for the last four weeks.
    selection_block = 3 if peak else block.index

    slots = template.slots
    if peak:
        slots = tuple(
            s for s in template.slots
            if s.role in (Role.PRIMARY, Role.CORE)
        )

    used: set[str] = set()
    items: list[PrescribedExercise] = []

    for slot_index, slot in enumerate(slots):
        if slot.pattern is Pattern.CONDITIONING:
            item = _build_conditioning(
                intake, slot, week, selection_block, template.key, slot_index, used
            )
            if item is None:
                continue
            used.add(item.exercise.id)
            items.append(item)
            continue

        exercise = _select(
            intake, slot, selection_block, template.key, slot_index, used
        )
        if exercise is None:
            continue
        used.add(exercise.id)

        p = prescribe(intake.goal, slot.role, week, intake.experience)
        note = rpe_note(p.rpe)
        if peak and slot.role is Role.PRIMARY:
            note = (
                "Last set is an AMRAP: same weight, as many clean reps as you "
                "can. Write the number down — that is your 90-day result."
            )
        items.append(
            PrescribedExercise(
                exercise=exercise,
                role=slot.role,
                prescription=p,
                detail=_detail_for(exercise, p),
                note=note,
                est_minutes=round(_solo_minutes(p), 1),
            )
        )

    # Attach the trim ranking used by _fit_to_budget.
    ranks = _trim_priority(intake)
    for item in items:
        item.priority_rank = ranks[item.role]

    _apply_supersets(items)

    warmup_minutes = (
        WARMUP_MINUTES if intake.session_minutes >= 45 else SHORT_WARMUP_MINUTES
    )
    cooldown_minutes = COOLDOWN_MINUTES if intake.session_minutes >= 40 else 3
    budget = intake.session_minutes - warmup_minutes - cooldown_minutes

    compressed = _compress_rest(items, budget)
    _shrink_conditioning(items, budget, intake, week)
    items, trimmed, shaved = _fit_to_budget(items, budget)

    rng = random.Random(f"{intake.seed}|{template.key}|{week}|accessories")
    total = round(sum(i.est_minutes for i in items) + warmup_minutes + cooldown_minutes)

    if peak:
        focus = "Retest week — same lifts, heavier, and a recorded AMRAP set."
    elif is_deload(week):
        focus = (
            "Deload. Same movements, roughly 60% of the sets, and nothing near "
            "failure. This is what lets the next block work."
        )
    else:
        focus = (
            f"{block.name} block, week {week_in_block(week)} of "
            f"{block.last_week - block.first_week + 1}. {block.focus}"
        )

    if compressed:
        focus += (
            " Rest periods are compressed to fit your session length — keep "
            "the clock running and move between exercises promptly."
        )
    if len(items) < MIN_EXERCISES_PER_SESSION:
        focus += (
            " Your equipment and limitations leave very few safe options for "
            "this session. Consider working with a coach or physiotherapist who "
            "can prescribe around your restrictions in person."
        )
    if shaved:
        focus += (
            " Set counts are reduced to fit the time you have; the movements "
            "matter more than the extra sets."
        )

    return Session(
        template_key=template.key,
        name=template.name,
        warmup=_warmup_for(intake, template, rng),
        exercises=items,
        cooldown=_cooldown_for(intake, rng),
        est_minutes=total,
        focus=focus,
        trimmed=trimmed,
    )



# --- Rest days --------------------------------------------------------------

_ACTIVE_RECOVERY = (
    "20–30 min easy walk, plus the mobility list from your last session.",
    "15 min easy movement of your choice, then 5 min of stretching whatever is sore.",
    "Full rest. Aim for 7–9 hours of sleep — that's where the adaptation happens.",
    "20 min walk and 5–10 min of hip and thoracic mobility.",
)


def _rest_note(intake: Intake, day_number: int, week: int) -> str:
    rng = random.Random(f"{intake.seed}|rest|{day_number}")
    if is_deload(week):
        return (
            "Rest. Deload week — resist the urge to add extra sessions. "
            "Walk if you feel restless."
        )
    if intake.goal in _CONDITIONING_FIRST:
        return (
            "Active recovery: 30–45 min brisk walk or other easy low-impact "
            "movement. Keep it conversational."
        )
    return rng.choice(_ACTIVE_RECOVERY)


# --- Plan assembly ----------------------------------------------------------


def _peak_week_layout(days_per_week: int) -> dict[int, int]:
    """Offset-in-week -> index of the test session to run there."""
    count = min(3, days_per_week)
    offsets = {1: (0,), 2: (0, 3), 3: (0, 2, 4)}[count]
    return {offset: i for i, offset in enumerate(offsets)}


def _plan_notes(intake: Intake) -> list[str]:
    notes = [
        PROGRESSION_RULE,
        "RPE is 'reps in reserve'. RPE 8 means you could have done two more "
        "clean reps. If a prescribed RPE feels wrong, trust the RPE and change "
        "the weight — the numbers on the bar serve the effort, not the reverse.",
        "Weeks 4, 8, and 12 are deloads. They are part of the programme, not "
        "optional recovery weeks. Skipping them is the fastest way to stall.",
        "If you miss a day, do that session on the next available day and carry "
        "on. Never try to make up a missed week by doubling.",
        "Log the weight and reps for every set. Week 13 compares against week 1 "
        "and that comparison is the whole point of a 90-day block.",
    ]
    if intake.limitations:
        areas = ", ".join(sorted(intake.limitations)).replace("_", " ")
        notes.append(
            f"Exercises that commonly aggravate the {areas} have been excluded "
            "from every session. If something still hurts, stop that exercise "
            "and substitute another from the same movement pattern."
        )
    if intake.low_impact_only:
        notes.append(
            "All conditioning is low-impact: no running, jumping, or plyometrics "
            "anywhere in the 90 days."
        )
    if not intake.equipment:
        notes.append(
            "This is a bodyweight plan. Progress by slowing the tempo, pausing "
            "at the hardest position, and moving to harder variations — not by "
            "adding endless reps."
        )
    if intake.age >= 50:
        notes.append(
            "Warm-ups matter more with age, not less. Take the full ramp-up sets "
            "and add a set if the first working set still feels stiff."
        )
    notes.append(
        "This plan is general fitness programming, not medical advice. Clear "
        "new exercise with a clinician if you have a medical condition, are "
        "pregnant, or are returning from an injury."
    )
    return notes


def _summary(intake: Intake, days: list[PlannedDay]) -> dict:
    sessions = [d.session for d in days if d.session]
    total_minutes = sum(s.est_minutes for s in sessions)
    exercise_ids = {
        item.exercise.id for s in sessions for item in s.exercises
    }
    return {
        "goal": GOAL_LABELS[intake.goal],
        "days": TOTAL_DAYS,
        "weeks": 13,
        "training_sessions": len(sessions),
        "rest_days": len(days) - len(sessions),
        "avg_session_minutes": round(total_minutes / len(sessions)) if sessions else 0,
        "total_training_hours": round(total_minutes / 60, 1),
        "distinct_exercises": len(exercise_ids),
        "split": " / ".join(
            t.name for t in split_for(intake.goal, intake.days_per_week, intake.experience)
        ),
        "start_date": intake.start_date.isoformat(),
        "end_date": (intake.start_date + timedelta(days=TOTAL_DAYS - 1)).isoformat(),
    }


def generate_plan(intake: Intake) -> Plan:
    """Build the full 90-day plan for one person."""
    split = split_for(intake.goal, intake.days_per_week, intake.experience)
    offsets = training_day_offsets(intake.days_per_week)
    offset_to_session = {offset: i for i, offset in enumerate(offsets)}
    peak_layout = _peak_week_layout(intake.days_per_week)
    peak_templates = split[: max(peak_layout.values()) + 1] if peak_layout else ()

    days: list[PlannedDay] = []
    for day_number in range(1, TOTAL_DAYS + 1):
        week = week_of_day(day_number)
        block = block_for_week(week)
        day_date = intake.start_date + timedelta(days=day_number - 1)
        offset = (day_number - 1) % 7

        if week == PEAK_WEEK:
            if offset in peak_layout:
                template = peak_templates[peak_layout[offset]]
                session = build_session(intake, template, week, peak=True)
                session.name = f"Retest — {template.name}"
                days.append(PlannedDay(day_number, day_date, week, block.name,
                                       "training", session))
            else:
                days.append(PlannedDay(
                    day_number, day_date, week, block.name, "rest",
                    note="Recovery day. Easy walk and mobility only — you want "
                         "to be fresh for the retest sessions.",
                ))
            continue

        if offset in offset_to_session:
            template = split[offset_to_session[offset]]
            session = build_session(intake, template, week)
            days.append(PlannedDay(day_number, day_date, week, block.name,
                                   "training", session))
        else:
            days.append(PlannedDay(
                day_number, day_date, week, block.name, "rest",
                note=_rest_note(intake, day_number, week),
            ))

    return Plan(
        intake=intake,
        days=days,
        blocks=list(BLOCKS),
        summary=_summary(intake, days),
        notes=_plan_notes(intake),
    )
