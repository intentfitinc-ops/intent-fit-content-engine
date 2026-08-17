"""The intake questionnaire and its validated answer model.

`QUESTIONS` is the single definition of the form. The CLI renders it as
prompts, the web app renders it as HTML inputs, and `parse_intake` validates
raw answers from either source into an `Intake`. Adding a question here makes
it appear in both front ends.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from src.exercise_library import ALL_EQUIPMENT, ALL_LIMITATIONS, Level


class Goal(str, Enum):
    FAT_LOSS = "fat_loss"
    MUSCLE_GAIN = "muscle_gain"
    STRENGTH = "strength"
    ENDURANCE = "endurance"
    GENERAL_FITNESS = "general_fitness"
    ATHLETICISM = "athleticism"


GOAL_LABELS = {
    Goal.FAT_LOSS: "Lose fat / get leaner",
    Goal.MUSCLE_GAIN: "Build muscle",
    Goal.STRENGTH: "Get stronger",
    Goal.ENDURANCE: "Build endurance / conditioning",
    Goal.GENERAL_FITNESS: "General health and fitness",
    Goal.ATHLETICISM: "Athletic performance",
}

LEVEL_LABELS = {
    Level.BEGINNER: "Beginner — new to training, or off for 6+ months",
    Level.INTERMEDIATE: "Intermediate — 6+ months consistent, know the main lifts",
    Level.ADVANCED: "Advanced — 2+ years consistent, comfortable pushing near failure",
}

EQUIPMENT_LABELS = {
    "dumbbells": "Dumbbells",
    "barbell": "Barbell and plates (with a rack)",
    "kettlebell": "Kettlebell(s)",
    "bands": "Resistance bands",
    "pullup_bar": "Pull-up bar",
    "bench": "Bench, box, or sturdy chair",
    "machines": "Machines and cables",
    "cardio_machine": "Cardio machine (treadmill, bike, rower)",
}

LIMITATION_LABELS = {
    "knee": "Knees",
    "lower_back": "Lower back",
    "shoulder": "Shoulders",
    "wrist": "Wrists",
    "elbow": "Elbows",
    "hip": "Hips",
    "ankle": "Ankles",
    "neck": "Neck",
}

# Preset equipment bundles, offered as shortcuts in both front ends.
EQUIPMENT_PRESETS = {
    "full_gym": list(ALL_EQUIPMENT),
    "home_gym": ["dumbbells", "kettlebell", "bands", "pullup_bar", "bench"],
    "dumbbells_only": ["dumbbells", "bench"],
    "bodyweight": [],
}

MIN_DAYS_PER_WEEK = 2
MAX_DAYS_PER_WEEK = 6
MIN_SESSION_MINUTES = 20
MAX_SESSION_MINUTES = 120


class ValidationError(ValueError):
    """Raised when submitted answers can't be turned into an `Intake`."""

    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))


@dataclass(frozen=True)
class Question:
    key: str
    prompt: str
    kind: str  # text | int | choice | multi | bool | date
    choices: tuple[tuple[str, str], ...] = ()  # (value, label)
    required: bool = True
    help_text: str = ""
    default: str = ""
    min_value: int | None = None
    max_value: int | None = None


QUESTIONS: tuple[Question, ...] = (
    Question("name", "What should we call you?", "text", required=False,
             default="Athlete"),
    Question("age", "How old are you?", "int", min_value=13, max_value=99,
             help_text="Used to set conditioning intensity and recovery guidance."),
    Question(
        "goal", "What is your main goal for the next 90 days?", "choice",
        choices=tuple((g.value, GOAL_LABELS[g]) for g in Goal),
        help_text="Pick one. The plan optimises for this — everything else is secondary.",
    ),
    Question(
        "experience", "How much lifting experience do you have?", "choice",
        choices=tuple((str(l.value), LEVEL_LABELS[l]) for l in Level),
        help_text="Be honest — this gates which exercises you're given.",
    ),
    Question("days_per_week", "How many days per week can you train?", "int",
             min_value=MIN_DAYS_PER_WEEK, max_value=MAX_DAYS_PER_WEEK,
             help_text=f"{MIN_DAYS_PER_WEEK}–{MAX_DAYS_PER_WEEK}. Pick what you can hold "
                       "for 13 weeks, not your best week."),
    Question("session_minutes", "How long can a session be, in minutes?", "int",
             min_value=MIN_SESSION_MINUTES, max_value=MAX_SESSION_MINUTES,
             help_text=f"{MIN_SESSION_MINUTES}–{MAX_SESSION_MINUTES}, including warm-up "
                       "and cool-down."),
    Question(
        "equipment", "What equipment can you access?", "multi",
        choices=tuple((e, EQUIPMENT_LABELS[e]) for e in ALL_EQUIPMENT),
        required=False,
        help_text="Select everything available. Nothing selected = bodyweight only.",
    ),
    Question(
        "limitations", "Any joints or areas you need to work around?", "multi",
        choices=tuple((l, LIMITATION_LABELS[l]) for l in ALL_LIMITATIONS),
        required=False,
        help_text="Exercises that stress a selected area are excluded from your plan.",
    ),
    Question("low_impact_only", "Do you need to avoid jumping and running?", "bool",
             required=False, help_text="Keeps all conditioning low-impact."),
    Question("start_date", "What date do you want to start? (YYYY-MM-DD)", "date",
             required=False, help_text="Defaults to today."),
    Question("bodyweight_lb", "Bodyweight in lb (optional)", "int", required=False,
             min_value=60, max_value=700,
             help_text="Only used to suggest starting loads on carries and conditioning."),
)

QUESTIONS_BY_KEY = {q.key: q for q in QUESTIONS}


@dataclass(frozen=True)
class Intake:
    """A validated set of questionnaire answers."""

    name: str
    age: int
    goal: Goal
    experience: Level
    days_per_week: int
    session_minutes: int
    equipment: frozenset[str] = frozenset()
    limitations: frozenset[str] = frozenset()
    low_impact_only: bool = False
    start_date: date = field(default_factory=date.today)
    bodyweight_lb: int | None = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "age": self.age,
            "goal": self.goal.value,
            "experience": int(self.experience),
            "days_per_week": self.days_per_week,
            "session_minutes": self.session_minutes,
            "equipment": sorted(self.equipment),
            "limitations": sorted(self.limitations),
            "low_impact_only": self.low_impact_only,
            "start_date": self.start_date.isoformat(),
            "bodyweight_lb": self.bodyweight_lb,
        }

    @property
    def seed(self) -> int:
        """Stable seed so identical answers always produce an identical plan."""
        payload = "|".join(
            str(v) for v in (
                self.name, self.age, self.goal.value, int(self.experience),
                self.days_per_week, self.session_minutes,
                ",".join(sorted(self.equipment)), ",".join(sorted(self.limitations)),
                self.low_impact_only, self.start_date.isoformat(),
            )
        )
        # Python's hash() is salted per process; use a stable digest instead.
        digest = 0
        for char in payload:
            digest = (digest * 131 + ord(char)) % (2**32)
        return digest


def _as_list(value) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return [str(v).strip() for v in value if str(v).strip()]


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _parse_int(raw, errors: dict[str, str], key: str, lo: int, hi: int) -> int | None:
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        errors[key] = f"must be a whole number between {lo} and {hi}"
        return None
    if not lo <= value <= hi:
        errors[key] = f"must be between {lo} and {hi} (got {value})"
        return None
    return value


def parse_intake(answers: dict) -> Intake:
    """Validate raw answers (CLI, JSON file, or web form) into an `Intake`.

    Raises `ValidationError` carrying a per-field error map so front ends can
    show the problems next to the right inputs.
    """
    errors: dict[str, str] = {}

    name = str(answers.get("name") or "Athlete").strip() or "Athlete"

    age = _parse_int(answers.get("age"), errors, "age", 13, 99)

    goal_raw = str(answers.get("goal") or "").strip()
    try:
        goal = Goal(goal_raw)
    except ValueError:
        errors["goal"] = f"must be one of: {', '.join(g.value for g in Goal)}"
        goal = None

    experience = None
    exp_raw = str(answers.get("experience") or "").strip()
    if exp_raw.isdigit() and int(exp_raw) in {l.value for l in Level}:
        experience = Level(int(exp_raw))
    else:
        by_name = {l.name.lower(): l for l in Level}
        if exp_raw.lower() in by_name:
            experience = by_name[exp_raw.lower()]
        else:
            errors["experience"] = "must be 1 (beginner), 2 (intermediate), or 3 (advanced)"

    days = _parse_int(answers.get("days_per_week"), errors, "days_per_week",
                      MIN_DAYS_PER_WEEK, MAX_DAYS_PER_WEEK)
    minutes = _parse_int(answers.get("session_minutes"), errors, "session_minutes",
                         MIN_SESSION_MINUTES, MAX_SESSION_MINUTES)

    equipment_raw = answers.get("equipment")
    if isinstance(equipment_raw, str) and equipment_raw in EQUIPMENT_PRESETS:
        equipment_list = EQUIPMENT_PRESETS[equipment_raw]
    else:
        equipment_list = _as_list(equipment_raw)
    unknown_equipment = sorted(set(equipment_list) - set(ALL_EQUIPMENT))
    if unknown_equipment:
        errors["equipment"] = f"unknown equipment: {', '.join(unknown_equipment)}"

    limitations = _as_list(answers.get("limitations"))
    unknown_limitations = sorted(set(limitations) - set(ALL_LIMITATIONS))
    if unknown_limitations:
        errors["limitations"] = f"unknown area: {', '.join(unknown_limitations)}"

    start_raw = str(answers.get("start_date") or "").strip()
    start = date.today()
    if start_raw:
        try:
            start = datetime.strptime(start_raw, "%Y-%m-%d").date()
        except ValueError:
            errors["start_date"] = "must be formatted YYYY-MM-DD"

    bodyweight = None
    bw_raw = answers.get("bodyweight_lb")
    if bw_raw not in (None, ""):
        bodyweight = _parse_int(bw_raw, errors, "bodyweight_lb", 60, 700)

    if errors:
        raise ValidationError(errors)

    return Intake(
        name=name,
        age=age,
        goal=goal,
        experience=experience,
        days_per_week=days,
        session_minutes=minutes,
        equipment=frozenset(equipment_list),
        limitations=frozenset(limitations),
        low_impact_only=_as_bool(answers.get("low_impact_only")),
        start_date=start,
        bodyweight_lb=bodyweight,
    )
