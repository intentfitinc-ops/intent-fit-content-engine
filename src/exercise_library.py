"""Exercise library for the 90-day plan generator.

Every exercise carries the metadata the generator needs to decide whether it
belongs in a given person's plan: which movement pattern it trains, what
equipment it needs, the minimum experience level to run it safely, joint
impact, and which reported limitations rule it out.

Selection is pure filtering over this list — no exercise is hardcoded into a
session template, so adding an entry here immediately widens what the
generator can prescribe.
"""

from dataclasses import dataclass
from enum import Enum


class Pattern(str, Enum):
    """Movement pattern. Session templates are written in terms of these."""

    SQUAT = "squat"
    HINGE = "hinge"
    LUNGE = "lunge"
    HORIZONTAL_PUSH = "horizontal_push"
    VERTICAL_PUSH = "vertical_push"
    HORIZONTAL_PULL = "horizontal_pull"
    VERTICAL_PULL = "vertical_pull"
    CARRY = "carry"
    CORE = "core"
    ARMS = "arms"
    SHOULDERS = "shoulders"
    LEGS_ISO = "legs_iso"
    CALVES = "calves"
    CONDITIONING = "conditioning"
    WARMUP = "warmup"
    MOBILITY = "mobility"


class Level(int, Enum):
    """Experience level. Higher levels inherit everything below them."""

    BEGINNER = 1
    INTERMEDIATE = 2
    ADVANCED = 3


class Impact(str, Enum):
    """Joint impact, used to honour a low-impact-only request."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# Equipment tags. `BODYWEIGHT` is implicit: an exercise with no equipment
# requirement is always available.
DUMBBELLS = "dumbbells"
BARBELL = "barbell"
KETTLEBELL = "kettlebell"
BANDS = "bands"
PULLUP_BAR = "pullup_bar"
BENCH = "bench"
MACHINES = "machines"
CARDIO_MACHINE = "cardio_machine"

# Equipment you can add weight to in small increments. A main lift should
# normally come from this set, otherwise progressive overload has nowhere to go
# — a bench raises the difficulty of a push-up but you can't add 5 lb to it.
LOADABLE_EQUIPMENT = frozenset({DUMBBELLS, BARBELL, KETTLEBELL, MACHINES})

ALL_EQUIPMENT = (
    DUMBBELLS,
    BARBELL,
    KETTLEBELL,
    BANDS,
    PULLUP_BAR,
    BENCH,
    MACHINES,
    CARDIO_MACHINE,
)

# Limitation tags a user can report. An exercise listing one of these in
# `avoid_if` is never prescribed to someone who reported it.
KNEE = "knee"
LOWER_BACK = "lower_back"
SHOULDER = "shoulder"
WRIST = "wrist"
ELBOW = "elbow"
HIP = "hip"
ANKLE = "ankle"
NECK = "neck"

ALL_LIMITATIONS = (KNEE, LOWER_BACK, SHOULDER, WRIST, ELBOW, HIP, ANKLE, NECK)


@dataclass(frozen=True)
class Exercise:
    id: str
    name: str
    pattern: Pattern
    primary_muscles: tuple[str, ...]
    equipment: frozenset[str] = frozenset()
    min_level: Level = Level.BEGINNER
    is_compound: bool = False
    unilateral: bool = False
    impact: Impact = Impact.LOW
    avoid_if: frozenset[str] = frozenset()
    cue: str = ""

    def is_available(self, equipment: frozenset[str]) -> bool:
        return self.equipment <= equipment

    @property
    def is_loadable(self) -> bool:
        """True when weight can be added in small increments over a block."""
        return bool(self.equipment & LOADABLE_EQUIPMENT)


def _ex(
    id: str,
    name: str,
    pattern: Pattern,
    muscles: tuple[str, ...],
    *,
    equipment: tuple[str, ...] = (),
    level: Level = Level.BEGINNER,
    compound: bool = False,
    unilateral: bool = False,
    impact: Impact = Impact.LOW,
    avoid: tuple[str, ...] = (),
    cue: str = "",
) -> Exercise:
    return Exercise(
        id=id,
        name=name,
        pattern=pattern,
        primary_muscles=muscles,
        equipment=frozenset(equipment),
        min_level=level,
        is_compound=compound,
        unilateral=unilateral,
        impact=impact,
        avoid_if=frozenset(avoid),
        cue=cue,
    )


# --- Squat ------------------------------------------------------------------

_SQUAT = [
    _ex("bodyweight_squat", "Bodyweight Squat", Pattern.SQUAT, ("quads", "glutes"),
        compound=True, cue="Sit between your hips, knees tracking over the toes."),
    _ex("box_squat", "Box Squat", Pattern.SQUAT, ("quads", "glutes"),
        equipment=(BENCH,), compound=True,
        cue="Touch the box under control, don't collapse onto it."),
    _ex("goblet_squat", "Goblet Squat", Pattern.SQUAT, ("quads", "glutes", "core"),
        equipment=(DUMBBELLS,), compound=True,
        cue="Elbows inside the knees at the bottom, chest tall."),
    _ex("kb_goblet_squat", "Kettlebell Goblet Squat", Pattern.SQUAT,
        ("quads", "glutes", "core"), equipment=(KETTLEBELL,), compound=True,
        cue="Squeeze the bell into your chest to brace the trunk."),
    _ex("heels_elevated_goblet_squat", "Heels-Elevated Goblet Squat", Pattern.SQUAT,
        ("quads",), equipment=(DUMBBELLS,), compound=True,
        cue="Elevating the heels lets you sit deeper if ankles are stiff."),
    _ex("db_front_squat", "Dumbbell Front Squat", Pattern.SQUAT, ("quads", "glutes"),
        equipment=(DUMBBELLS,), level=Level.INTERMEDIATE, compound=True,
        cue="Dumbbells resting on the shoulders, ribs down."),
    _ex("barbell_back_squat", "Barbell Back Squat", Pattern.SQUAT,
        ("quads", "glutes", "spinal_erectors"), equipment=(BARBELL,),
        level=Level.INTERMEDIATE, compound=True,
        cue="Brace hard before you unrack; break at hips and knees together."),
    _ex("barbell_front_squat", "Barbell Front Squat", Pattern.SQUAT, ("quads", "core"),
        equipment=(BARBELL,), level=Level.ADVANCED, compound=True, avoid=(WRIST,),
        cue="Elbows high the whole rep — if they drop, the bar dumps forward."),
    _ex("leg_press", "Leg Press", Pattern.SQUAT, ("quads", "glutes"),
        equipment=(MACHINES,), compound=True,
        cue="Stop just short of your lower back rounding off the pad."),
    _ex("wall_sit", "Wall Sit", Pattern.SQUAT, ("quads",),
        cue="Thighs parallel, breathe normally — time under tension is the point."),
]

# --- Hinge ------------------------------------------------------------------

_HINGE = [
    _ex("glute_bridge", "Glute Bridge", Pattern.HINGE, ("glutes", "hamstrings"),
        cue="Drive through the heels, ribs stay down at the top."),
    _ex("hip_thrust_bw", "Bench Hip Thrust", Pattern.HINGE, ("glutes", "hamstrings"),
        equipment=(BENCH,), cue="Shoulder blades on the bench, chin tucked."),
    _ex("db_hip_thrust", "Dumbbell Hip Thrust", Pattern.HINGE, ("glutes", "hamstrings"),
        equipment=(DUMBBELLS, BENCH), compound=True,
        cue="Pause one second at lockout every rep."),
    _ex("barbell_hip_thrust", "Barbell Hip Thrust", Pattern.HINGE,
        ("glutes", "hamstrings"), equipment=(BARBELL, BENCH),
        level=Level.INTERMEDIATE, compound=True,
        cue="Use a pad; finish with the hips, not the lower back."),
    _ex("db_romanian_deadlift", "Dumbbell Romanian Deadlift", Pattern.HINGE,
        ("hamstrings", "glutes"), equipment=(DUMBBELLS,), compound=True,
        cue="Push the hips back, dumbbells stay in contact with the legs."),
    _ex("barbell_romanian_deadlift", "Barbell Romanian Deadlift", Pattern.HINGE,
        ("hamstrings", "glutes", "spinal_erectors"), equipment=(BARBELL,),
        level=Level.INTERMEDIATE, compound=True,
        cue="Stop where the hamstrings stop — not where the floor is."),
    _ex("kb_deadlift", "Kettlebell Deadlift", Pattern.HINGE,
        ("hamstrings", "glutes", "spinal_erectors"), equipment=(KETTLEBELL,),
        compound=True, cue="Bell between the arches, chest proud, push the floor away."),
    _ex("conventional_deadlift", "Conventional Deadlift", Pattern.HINGE,
        ("hamstrings", "glutes", "spinal_erectors", "lats"), equipment=(BARBELL,),
        level=Level.INTERMEDIATE, compound=True, avoid=(LOWER_BACK,),
        cue="Take the slack out of the bar before you pull."),
    _ex("single_leg_rdl", "Single-Leg Romanian Deadlift", Pattern.HINGE,
        ("hamstrings", "glutes"), equipment=(DUMBBELLS,), level=Level.INTERMEDIATE,
        compound=True, unilateral=True,
        cue="Hips square — imagine headlights on your pelvis pointing down."),
    _ex("good_morning", "Barbell Good Morning", Pattern.HINGE,
        ("hamstrings", "spinal_erectors"), equipment=(BARBELL,), level=Level.ADVANCED,
        compound=True, avoid=(LOWER_BACK,),
        cue="Light load, long lever. Hinge, don't squat."),
    _ex("kb_swing", "Kettlebell Swing", Pattern.HINGE,
        ("glutes", "hamstrings", "core"), equipment=(KETTLEBELL,),
        level=Level.INTERMEDIATE, compound=True, impact=Impact.MEDIUM,
        avoid=(LOWER_BACK,), cue="Snap the hips; the arms are just rope."),
    _ex("back_extension", "45° Back Extension", Pattern.HINGE,
        ("spinal_erectors", "glutes"), equipment=(MACHINES,),
        avoid=(LOWER_BACK,), cue="Round-free reps; squeeze the glutes at the top."),
    _ex("cable_pull_through", "Cable Pull-Through", Pattern.HINGE,
        ("glutes", "hamstrings"), equipment=(MACHINES,),
        cue="Great hinge teacher — the cable cues the hips back."),
    _ex("band_pull_through", "Band Pull-Through", Pattern.HINGE, ("glutes",),
        equipment=(BANDS,), cue="Stand tall at the finish, don't lean back."),
]

# --- Lunge / single leg -----------------------------------------------------

_LUNGE = [
    _ex("reverse_lunge", "Reverse Lunge", Pattern.LUNGE, ("quads", "glutes"),
        compound=True, unilateral=True, avoid=(KNEE,),
        cue="Step back and down; front shin near vertical."),
    _ex("db_reverse_lunge", "Dumbbell Reverse Lunge", Pattern.LUNGE,
        ("quads", "glutes"), equipment=(DUMBBELLS,), compound=True, unilateral=True,
        avoid=(KNEE,), cue="Control the descent — no bouncing off the back knee."),
    _ex("split_squat", "Split Squat", Pattern.LUNGE, ("quads", "glutes"),
        compound=True, unilateral=True, avoid=(KNEE,),
        cue="Both feet stay planted; just move up and down."),
    _ex("bulgarian_split_squat", "Bulgarian Split Squat", Pattern.LUNGE,
        ("quads", "glutes"), equipment=(DUMBBELLS, BENCH), level=Level.INTERMEDIATE,
        compound=True, unilateral=True, avoid=(KNEE,),
        cue="Back foot is a kickstand, not a driver."),
    _ex("walking_lunge", "Walking Lunge", Pattern.LUNGE, ("quads", "glutes"),
        equipment=(DUMBBELLS,), level=Level.INTERMEDIATE, compound=True,
        unilateral=True, impact=Impact.MEDIUM, avoid=(KNEE,),
        cue="Long steps hit glutes, short steps hit quads."),
    _ex("step_up", "Step-Up", Pattern.LUNGE, ("quads", "glutes"),
        equipment=(BENCH,), compound=True, unilateral=True, avoid=(KNEE,),
        cue="Drive through the top foot; don't push off the floor."),
    _ex("db_step_up", "Dumbbell Step-Up", Pattern.LUNGE, ("quads", "glutes"),
        equipment=(DUMBBELLS, BENCH), level=Level.INTERMEDIATE, compound=True,
        unilateral=True, avoid=(KNEE,), cue="Lower under control — that's the half that builds legs."),
    _ex("lateral_lunge", "Lateral Lunge", Pattern.LUNGE, ("quads", "glutes", "adductors"),
        level=Level.INTERMEDIATE, compound=True, unilateral=True, avoid=(KNEE, HIP),
        cue="Sit into the bent-leg hip, opposite leg stays straight."),
]

# --- Horizontal push --------------------------------------------------------

_H_PUSH = [
    _ex("wall_pushup", "Wall Push-Up", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps", "shoulders"), compound=True,
        cue="Hands on the wall at chest height — the gentlest push-up there is."),
    _ex("fist_pushup", "Fist Push-Up", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps", "shoulders"), compound=True,
        cue="On the fists with the wrists straight — the way to push when wrist "
            "extension hurts."),
    _ex("incline_pushup", "Incline Push-Up", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps", "shoulders"), equipment=(BENCH,), compound=True,
        cue="Higher hands = easier. Body stays one straight line."),
    _ex("pushup", "Push-Up", Pattern.HORIZONTAL_PUSH, ("chest", "triceps", "shoulders"),
        compound=True, avoid=(WRIST,), cue="Elbows about 45°, squeeze glutes to stop the sag."),
    _ex("decline_pushup", "Decline Push-Up", Pattern.HORIZONTAL_PUSH,
        ("chest", "shoulders", "triceps"), equipment=(BENCH,), level=Level.INTERMEDIATE,
        compound=True, avoid=(WRIST, SHOULDER),
        cue="Feet elevated shifts load to the upper chest and shoulders."),
    _ex("close_grip_pushup", "Close-Grip Push-Up", Pattern.HORIZONTAL_PUSH,
        ("triceps", "chest"), level=Level.INTERMEDIATE, compound=True,
        avoid=(WRIST, ELBOW), cue="Elbows tight to the ribs."),
    _ex("db_floor_press", "Dumbbell Floor Press", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps"), equipment=(DUMBBELLS,), compound=True,
        cue="Floor limits the range — a friendly option for cranky shoulders."),
    _ex("db_bench_press", "Dumbbell Bench Press", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps", "shoulders"), equipment=(DUMBBELLS, BENCH), compound=True,
        cue="Wrists stacked over elbows, shoulder blades pinned back."),
    _ex("db_incline_press", "Dumbbell Incline Press", Pattern.HORIZONTAL_PUSH,
        ("chest", "shoulders", "triceps"), equipment=(DUMBBELLS, BENCH),
        level=Level.INTERMEDIATE, compound=True,
        cue="30–45° bench; press slightly back over the eyes."),
    _ex("barbell_bench_press", "Barbell Bench Press", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps", "shoulders"), equipment=(BARBELL, BENCH),
        level=Level.INTERMEDIATE, compound=True, avoid=(SHOULDER,),
        cue="Bar to the lower chest, forearms vertical at the bottom."),
    _ex("machine_chest_press", "Machine Chest Press", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps"), equipment=(MACHINES,), compound=True,
        cue="Set the seat so the handles line up with mid-chest."),
    _ex("band_chest_press", "Band Chest Press", Pattern.HORIZONTAL_PUSH,
        ("chest", "triceps"), equipment=(BANDS,), compound=True,
        cue="Anchor at chest height; resist the return."),
    _ex("db_fly", "Dumbbell Fly", Pattern.HORIZONTAL_PUSH, ("chest",),
        equipment=(DUMBBELLS, BENCH), level=Level.INTERMEDIATE, avoid=(SHOULDER,),
        cue="Soft elbows, stretch — don't chase depth with heavy weight."),
    _ex("cable_fly", "Cable Fly", Pattern.HORIZONTAL_PUSH, ("chest",),
        equipment=(MACHINES,), level=Level.INTERMEDIATE,
        cue="Think 'hug a barrel', finish with hands touching."),
]

# --- Vertical push ----------------------------------------------------------

_V_PUSH = [
    _ex("band_overhead_press", "Band Overhead Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps"), equipment=(BANDS,), compound=True,
        cue="Stand on the band, press without leaning back."),
    _ex("db_shoulder_press", "Dumbbell Shoulder Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps"), equipment=(DUMBBELLS,), compound=True,
        cue="Ribs down, glutes tight — the press is not a lean-back."),
    _ex("seated_db_press", "Seated Dumbbell Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps"), equipment=(DUMBBELLS, BENCH), compound=True,
        cue="Back supported so the shoulders do the work."),
    _ex("arnold_press", "Arnold Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps"), equipment=(DUMBBELLS,), level=Level.INTERMEDIATE,
        avoid=(SHOULDER,), cue="Rotate as you press, slow on the way down."),
    _ex("kb_overhead_press", "Kettlebell Overhead Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps", "core"), equipment=(KETTLEBELL,),
        level=Level.INTERMEDIATE, compound=True, unilateral=True,
        cue="Grip the bell hard; the whole body braces."),
    _ex("overhead_press", "Barbell Overhead Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps", "core"), equipment=(BARBELL,),
        level=Level.INTERMEDIATE, compound=True, avoid=(SHOULDER, LOWER_BACK),
        cue="Move the head back, then push it through at lockout."),
    _ex("downward_dog_pushup", "Downward Dog Push-Up", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps"), compound=True, avoid=(WRIST, SHOULDER),
        cue="Hips high, bend the elbows to bring the head toward the hands."),
    _ex("pike_pushup", "Pike Push-Up", Pattern.VERTICAL_PUSH, ("shoulders", "triceps"),
        level=Level.INTERMEDIATE, compound=True, avoid=(WRIST, SHOULDER, NECK),
        cue="Hips high, crown of the head toward the floor."),
    _ex("machine_shoulder_press", "Machine Shoulder Press", Pattern.VERTICAL_PUSH,
        ("shoulders", "triceps"), equipment=(MACHINES,), compound=True,
        cue="Press to just short of the elbows locking out."),
]

# --- Horizontal pull --------------------------------------------------------

_H_PULL = [
    _ex("table_row", "Under-Table Row", Pattern.HORIZONTAL_PULL,
        ("upper_back", "lats", "biceps"), compound=True,
        cue="Lie under a sturdy table, grip the edge, pull your chest to it."),
    _ex("towel_door_row", "Towel Door Row", Pattern.HORIZONTAL_PULL,
        ("upper_back", "lats", "biceps"), compound=True,
        cue="Towel around a secure door handle, lean back, row yourself upright."),
    _ex("prone_y_raise", "Prone Y Raise", Pattern.HORIZONTAL_PULL,
        ("upper_back", "rear_delts"),
        cue="Face down, arms in a Y, lift the thumbs — slow and small."),
    _ex("reverse_snow_angel", "Reverse Snow Angel", Pattern.HORIZONTAL_PULL,
        ("upper_back", "rear_delts"),
        cue="Face down, sweep the arms from hips to overhead without touching down."),
    _ex("band_row", "Band Row", Pattern.HORIZONTAL_PULL, ("lats", "upper_back", "biceps"),
        equipment=(BANDS,), compound=True, cue="Pull the elbows past the ribs, pause, return slow."),
    _ex("db_row", "One-Arm Dumbbell Row", Pattern.HORIZONTAL_PULL,
        ("lats", "upper_back", "biceps"), equipment=(DUMBBELLS, BENCH), compound=True,
        unilateral=True, cue="Row to the hip, not the armpit; no torso twist."),
    _ex("chest_supported_row", "Chest-Supported Dumbbell Row", Pattern.HORIZONTAL_PULL,
        ("upper_back", "lats", "biceps"), equipment=(DUMBBELLS, BENCH), compound=True,
        cue="Chest stays glued to the bench — takes the low back out of it."),
    _ex("kb_row", "Kettlebell Row", Pattern.HORIZONTAL_PULL,
        ("lats", "upper_back", "biceps"), equipment=(KETTLEBELL,), compound=True,
        unilateral=True, cue="Hinge to about 45°, brace the free hand on a knee."),
    _ex("inverted_row", "Inverted Row", Pattern.HORIZONTAL_PULL,
        ("upper_back", "lats", "biceps"), equipment=(PULLUP_BAR,), compound=True,
        cue="Body rigid; the lower the bar, the harder the row."),
    _ex("barbell_row", "Barbell Bent-Over Row", Pattern.HORIZONTAL_PULL,
        ("lats", "upper_back", "biceps"), equipment=(BARBELL,), level=Level.INTERMEDIATE,
        compound=True, avoid=(LOWER_BACK,),
        cue="Torso angle stays fixed for every rep of the set."),
    _ex("seated_cable_row", "Seated Cable Row", Pattern.HORIZONTAL_PULL,
        ("upper_back", "lats", "biceps"), equipment=(MACHINES,), compound=True,
        cue="Let the shoulder blades travel; don't row with a locked upper back."),
    _ex("machine_row", "Machine Row", Pattern.HORIZONTAL_PULL,
        ("upper_back", "lats"), equipment=(MACHINES,), compound=True,
        cue="Squeeze for a beat at the end of every rep."),
]

# --- Vertical pull ----------------------------------------------------------

_V_PULL = [
    _ex("band_lat_pulldown", "Band Lat Pulldown", Pattern.VERTICAL_PULL,
        ("lats", "biceps"), equipment=(BANDS,), compound=True,
        cue="Anchor high, pull the elbows down and in."),
    _ex("lat_pulldown", "Lat Pulldown", Pattern.VERTICAL_PULL, ("lats", "biceps"),
        equipment=(MACHINES,), compound=True,
        cue="Pull to the collarbone; don't lean back past ~15°."),
    _ex("assisted_pullup", "Band-Assisted Pull-Up", Pattern.VERTICAL_PULL,
        ("lats", "biceps"), equipment=(PULLUP_BAR, BANDS), compound=True,
        cue="Use the least assistance that still lets you finish the set."),
    _ex("negative_pullup", "Pull-Up Negative", Pattern.VERTICAL_PULL, ("lats", "biceps"),
        equipment=(PULLUP_BAR,), compound=True,
        cue="Jump to the top, lower for a 5-count. Best pull-up builder there is."),
    _ex("chinup", "Chin-Up", Pattern.VERTICAL_PULL, ("lats", "biceps"),
        equipment=(PULLUP_BAR,), level=Level.INTERMEDIATE, compound=True,
        avoid=(ELBOW,), cue="Chest to the bar, full hang at the bottom."),
    _ex("pullup", "Pull-Up", Pattern.VERTICAL_PULL, ("lats", "upper_back", "biceps"),
        equipment=(PULLUP_BAR,), level=Level.INTERMEDIATE, compound=True,
        avoid=(SHOULDER,), cue="Start each rep from a dead hang with the shoulders set."),
    _ex("straight_arm_pulldown", "Straight-Arm Pulldown", Pattern.VERTICAL_PULL,
        ("lats",), equipment=(MACHINES,), level=Level.INTERMEDIATE,
        cue="Arms stay long; drive the bar to the thighs."),
]

# --- Carry ------------------------------------------------------------------

_CARRY = [
    _ex("farmers_carry", "Farmer's Carry", Pattern.CARRY, ("grip", "core", "traps"),
        equipment=(DUMBBELLS,), compound=True, cue="Tall posture, quiet feet, don't rush."),
    _ex("kb_farmers_carry", "Kettlebell Farmer's Carry", Pattern.CARRY,
        ("grip", "core", "traps"), equipment=(KETTLEBELL,), compound=True,
        cue="Crush the handles; ribs stacked over hips."),
    _ex("suitcase_carry", "Suitcase Carry", Pattern.CARRY, ("core", "obliques", "grip"),
        equipment=(DUMBBELLS,), compound=True, unilateral=True,
        cue="One side loaded — the work is refusing to lean."),
    _ex("overhead_carry", "Kettlebell Overhead Carry", Pattern.CARRY,
        ("shoulders", "core"), equipment=(KETTLEBELL,), level=Level.INTERMEDIATE,
        compound=True, unilateral=True, avoid=(SHOULDER,),
        cue="Elbow locked, bicep by the ear."),
]

# --- Core -------------------------------------------------------------------

_CORE = [
    _ex("dead_bug", "Dead Bug", Pattern.CORE, ("core",), avoid=(),
        cue="Low back stays flat on the floor the entire time."),
    _ex("bird_dog", "Bird Dog", Pattern.CORE, ("core", "spinal_erectors"),
        cue="Long, slow reps — no rocking at the hips."),
    _ex("plank", "Plank", Pattern.CORE, ("core",), avoid=(WRIST,),
        cue="Squeeze glutes and quads; a good plank is hard at 30 seconds."),
    _ex("side_plank", "Side Plank", Pattern.CORE, ("obliques", "core"),
        unilateral=True, avoid=(SHOULDER, WRIST),
        cue="Hips stacked and lifted, not sagging back."),
    _ex("hollow_hold", "Hollow Body Hold", Pattern.CORE, ("core",),
        level=Level.INTERMEDIATE, avoid=(NECK, LOWER_BACK),
        cue="Press the low back down first, then lower the limbs."),
    _ex("reverse_crunch", "Reverse Crunch", Pattern.CORE, ("core",),
        cue="Curl the pelvis up — it's not a leg swing."),
    _ex("leg_raise", "Lying Leg Raise", Pattern.CORE, ("core", "hip_flexors"),
        level=Level.INTERMEDIATE, avoid=(LOWER_BACK,),
        cue="Hands under the hips, stop before the back arches."),
    _ex("hanging_knee_raise", "Hanging Knee Raise", Pattern.CORE, ("core", "hip_flexors"),
        equipment=(PULLUP_BAR,), level=Level.INTERMEDIATE, avoid=(SHOULDER,),
        cue="No swinging; pause at the top."),
    _ex("pallof_press", "Pallof Press", Pattern.CORE, ("core", "obliques"),
        equipment=(BANDS,), cue="Anti-rotation — resist the pull, don't fight it."),
    _ex("cable_crunch", "Cable Crunch", Pattern.CORE, ("core",),
        equipment=(MACHINES,), level=Level.INTERMEDIATE,
        cue="Flex the spine, hips stay put."),
    _ex("db_side_bend", "Dumbbell Side Bend", Pattern.CORE, ("obliques",),
        equipment=(DUMBBELLS,), unilateral=True, avoid=(LOWER_BACK,),
        cue="Slow both directions, no momentum."),
    _ex("weighted_carry_hold", "Suitcase Hold", Pattern.CORE, ("core", "grip"),
        equipment=(DUMBBELLS,), unilateral=True,
        cue="Stand still and refuse to tilt."),
]

# --- Arms -------------------------------------------------------------------

_ARMS = [
    _ex("sphinx_press", "Sphinx Press", Pattern.ARMS, ("triceps",),
        avoid=(ELBOW,),
        cue="From forearms on the floor, press up onto the hands using triceps only."),
    _ex("self_resisted_curl", "Self-Resisted Towel Curl", Pattern.ARMS, ("biceps",),
        avoid=(ELBOW,),
        cue="Pull up against your own hand or a towel; fight the whole way down."),
    _ex("db_curl", "Dumbbell Curl", Pattern.ARMS, ("biceps",), equipment=(DUMBBELLS,),
        avoid=(ELBOW,), cue="Elbows pinned at the ribs, no swinging."),
    _ex("hammer_curl", "Hammer Curl", Pattern.ARMS, ("biceps", "forearms"),
        equipment=(DUMBBELLS,), avoid=(ELBOW,), cue="Neutral grip is easier on the elbows."),
    _ex("band_curl", "Band Curl", Pattern.ARMS, ("biceps",), equipment=(BANDS,),
        avoid=(ELBOW,), cue="Squeeze at the top where the band is hardest."),
    _ex("barbell_curl", "Barbell Curl", Pattern.ARMS, ("biceps",), equipment=(BARBELL,),
        level=Level.INTERMEDIATE, avoid=(ELBOW, WRIST),
        cue="If the hips move, the weight is too heavy."),
    _ex("cable_curl", "Cable Curl", Pattern.ARMS, ("biceps",), equipment=(MACHINES,),
        avoid=(ELBOW,), cue="Constant tension top to bottom."),
    _ex("overhead_triceps_extension", "Overhead Triceps Extension", Pattern.ARMS,
        ("triceps",), equipment=(DUMBBELLS,), avoid=(ELBOW, SHOULDER),
        cue="Elbows point forward and stay there."),
    _ex("skullcrusher", "Dumbbell Skullcrusher", Pattern.ARMS, ("triceps",),
        equipment=(DUMBBELLS, BENCH), level=Level.INTERMEDIATE, avoid=(ELBOW,),
        cue="Lower to the forehead, keep the upper arms still."),
    _ex("triceps_pushdown", "Triceps Pushdown", Pattern.ARMS, ("triceps",),
        equipment=(MACHINES,), avoid=(ELBOW,), cue="Lock the elbows to your sides."),
    _ex("band_pushdown", "Band Triceps Pushdown", Pattern.ARMS, ("triceps",),
        equipment=(BANDS,), avoid=(ELBOW,), cue="Full lockout each rep."),
    _ex("bench_dip", "Bench Dip", Pattern.ARMS, ("triceps",), equipment=(BENCH,),
        avoid=(SHOULDER, WRIST), cue="Stay close to the bench; don't drift out front."),
]

# --- Shoulders (isolation) --------------------------------------------------

_SHOULDERS = [
    _ex("wall_slide", "Wall Slide", Pattern.SHOULDERS, ("upper_back", "shoulders"),
        cue="Forearms on the wall, slide up without letting the ribs flare."),
    _ex("prone_t_raise", "Prone T Raise", Pattern.SHOULDERS,
        ("rear_delts", "upper_back"),
        cue="Face down, arms straight out, squeeze the shoulder blades and lift."),
    _ex("lateral_raise", "Lateral Raise", Pattern.SHOULDERS, ("side_delts",),
        equipment=(DUMBBELLS,), cue="Lead with the elbows, stop at shoulder height."),
    _ex("band_lateral_raise", "Band Lateral Raise", Pattern.SHOULDERS, ("side_delts",),
        equipment=(BANDS,), cue="Light and high-rep; the delts don't need heavy."),
    _ex("rear_delt_fly", "Rear Delt Fly", Pattern.SHOULDERS, ("rear_delts", "upper_back"),
        equipment=(DUMBBELLS,), cue="Thumbs down, pull wide — not a row."),
    _ex("face_pull", "Face Pull", Pattern.SHOULDERS, ("rear_delts", "upper_back"),
        equipment=(BANDS,), cue="Pull to the forehead, externally rotate at the end."),
    _ex("cable_face_pull", "Cable Face Pull", Pattern.SHOULDERS,
        ("rear_delts", "upper_back"), equipment=(MACHINES,),
        cue="The single best insurance policy for pressing shoulders."),
    _ex("band_pull_apart", "Band Pull-Apart", Pattern.SHOULDERS,
        ("rear_delts", "upper_back"), equipment=(BANDS,),
        cue="Arms long, pull until the band touches the chest."),
]

# --- Legs (isolation) + calves ---------------------------------------------

_LEGS_ISO = [
    _ex("single_leg_glute_bridge", "Single-Leg Glute Bridge", Pattern.LEGS_ISO,
        ("glutes", "hamstrings"), unilateral=True,
        cue="Hips level throughout — the working glute does all of it."),
    _ex("standing_hip_abduction", "Standing Hip Abduction", Pattern.LEGS_ISO,
        ("glute_medius",), unilateral=True,
        cue="Stand tall, lift the leg out to the side without leaning."),
    _ex("glute_bridge_walkout", "Glute Bridge Walkout", Pattern.LEGS_ISO,
        ("hamstrings", "glutes"),
        cue="Hips up, walk the heels out and back without letting the hips drop."),
    _ex("leg_extension", "Leg Extension", Pattern.LEGS_ISO, ("quads",),
        equipment=(MACHINES,), avoid=(KNEE,), cue="Pause a beat at full extension."),
    _ex("leg_curl", "Leg Curl", Pattern.LEGS_ISO, ("hamstrings",), equipment=(MACHINES,),
        cue="Slow eccentric — hamstrings grow on the way back."),
    _ex("nordic_curl_eccentric", "Nordic Curl (Eccentric)", Pattern.LEGS_ISO,
        ("hamstrings",), level=Level.ADVANCED, avoid=(KNEE,),
        cue="Lower as slowly as you can, catch with the hands."),
    _ex("band_glute_kickback", "Band Glute Kickback", Pattern.LEGS_ISO, ("glutes",),
        equipment=(BANDS,), unilateral=True, cue="Squeeze at the top, no lower-back arch."),
    _ex("band_hip_abduction", "Band Hip Abduction", Pattern.LEGS_ISO,
        ("glute_medius",), equipment=(BANDS,), cue="Band above the knees, press out slowly."),
    _ex("db_calf_raise", "Dumbbell Calf Raise", Pattern.CALVES, ("calves",),
        equipment=(DUMBBELLS,), avoid=(ANKLE,), cue="Full stretch at the bottom, pause at the top."),
    _ex("bodyweight_calf_raise", "Bodyweight Calf Raise", Pattern.CALVES, ("calves",),
        avoid=(ANKLE,), cue="High reps, slow tempo."),
    _ex("machine_calf_raise", "Machine Calf Raise", Pattern.CALVES, ("calves",),
        equipment=(MACHINES,), avoid=(ANKLE,), cue="Don't bounce out of the bottom."),
]

# --- Conditioning -----------------------------------------------------------

_CONDITIONING = [
    _ex("brisk_walk", "Brisk Walk", Pattern.CONDITIONING, ("aerobic",),
        cue="Conversational pace you could hold for an hour."),
    _ex("incline_treadmill_walk", "Incline Treadmill Walk", Pattern.CONDITIONING,
        ("aerobic", "glutes"), equipment=(CARDIO_MACHINE,),
        cue="8–12% grade, 3.0–3.5 mph, no holding the rails."),
    _ex("steady_bike", "Steady-State Bike", Pattern.CONDITIONING, ("aerobic",),
        equipment=(CARDIO_MACHINE,), cue="Zone 2: nose-breathing pace."),
    _ex("row_intervals", "Rowing Intervals", Pattern.CONDITIONING, ("aerobic", "full_body"),
        equipment=(CARDIO_MACHINE,), level=Level.INTERMEDIATE, impact=Impact.LOW,
        cue="Legs, then back, then arms. Reverse it on the return."),
    _ex("bike_sprints", "Bike Sprints", Pattern.CONDITIONING, ("anaerobic", "legs"),
        equipment=(CARDIO_MACHINE,), level=Level.INTERMEDIATE,
        cue="All-out on the work interval, easy spin on the rest."),
    _ex("stair_climber", "Stair Climber", Pattern.CONDITIONING, ("aerobic", "glutes"),
        equipment=(CARDIO_MACHINE,), impact=Impact.MEDIUM, avoid=(KNEE,),
        cue="Stand tall, light hands."),
    _ex("easy_jog", "Easy Jog", Pattern.CONDITIONING, ("aerobic",),
        impact=Impact.MEDIUM, avoid=(KNEE, ANKLE),
        cue="Nasal breathing pace; slower than you think."),
    _ex("run_intervals", "Run Intervals", Pattern.CONDITIONING, ("aerobic", "anaerobic"),
        level=Level.INTERMEDIATE, impact=Impact.HIGH, avoid=(KNEE, ANKLE, HIP),
        cue="Hard effort, then walk until you can breathe through the nose again."),
    _ex("jump_rope", "Jump Rope", Pattern.CONDITIONING, ("aerobic", "calves"),
        level=Level.INTERMEDIATE, impact=Impact.HIGH, avoid=(KNEE, ANKLE),
        cue="Small hops, wrists do the turning."),
    _ex("burpees", "Burpees", Pattern.CONDITIONING, ("full_body", "anaerobic"),
        level=Level.INTERMEDIATE, impact=Impact.HIGH,
        avoid=(KNEE, WRIST, LOWER_BACK, SHOULDER),
        cue="Pace it — the goal is steady reps, not a sprint you can't finish."),
    _ex("mountain_climbers", "Mountain Climbers", Pattern.CONDITIONING,
        ("core", "anaerobic"), impact=Impact.MEDIUM, avoid=(WRIST,),
        cue="Hips low, drive the knees, don't let the shoulders drift back."),
    _ex("kb_swing_intervals", "Kettlebell Swing Intervals", Pattern.CONDITIONING,
        ("glutes", "anaerobic"), equipment=(KETTLEBELL,), level=Level.INTERMEDIATE,
        impact=Impact.MEDIUM, avoid=(LOWER_BACK,),
        cue="30s on / 30s off. Hips, not arms."),
    _ex("bodyweight_circuit", "Bodyweight Circuit", Pattern.CONDITIONING,
        ("full_body", "aerobic"), impact=Impact.MEDIUM,
        cue="Squat / push-up / reverse lunge / plank — rotate for the full block."),
    _ex("db_complex", "Dumbbell Complex", Pattern.CONDITIONING, ("full_body", "anaerobic"),
        equipment=(DUMBBELLS,), level=Level.INTERMEDIATE, impact=Impact.MEDIUM,
        cue="RDL → row → clean → press → squat. 6 reps each, no setting the bells down."),
    _ex("ruck_walk", "Weighted Ruck Walk", Pattern.CONDITIONING, ("aerobic", "core"),
        equipment=(DUMBBELLS,), impact=Impact.LOW, avoid=(LOWER_BACK,),
        cue="A loaded backpack or carry — steady pace, tall posture."),
]

# --- Warm-up and mobility ---------------------------------------------------

_WARMUP = [
    _ex("arm_circles", "Arm Circles", Pattern.WARMUP, ("shoulders",),
        cue="10 forward, 10 back, growing bigger each rep."),
    _ex("leg_swings", "Leg Swings", Pattern.WARMUP, ("hips",),
        cue="10 per leg front-to-back, 10 side-to-side. Hold something."),
    _ex("hip_circles", "Hip Circles", Pattern.WARMUP, ("hips",),
        cue="Slow, big circles both directions."),
    _ex("scap_pushup", "Scapular Push-Up", Pattern.WARMUP, ("upper_back",),
        avoid=(WRIST,), cue="Arms locked; only the shoulder blades move."),
    _ex("bodyweight_squat_warmup", "Bodyweight Squat", Pattern.WARMUP, ("quads", "hips"),
        cue="10 slow reps, sinking a little deeper each time."),
    _ex("glute_bridge_warmup", "Glute Bridge", Pattern.WARMUP, ("glutes",),
        cue="15 reps with a one-second squeeze — wakes the glutes up."),
    _ex("inchworm", "Inchworm", Pattern.WARMUP, ("hamstrings", "core"),
        avoid=(WRIST, LOWER_BACK), cue="Walk the hands out to a plank, walk the feet back in."),
    _ex("dead_bug_warmup", "Dead Bug", Pattern.WARMUP, ("core",),
        cue="8 per side, slow, low back flat."),
    _ex("band_pull_apart_warmup", "Band Pull-Apart", Pattern.WARMUP, ("upper_back",),
        equipment=(BANDS,), cue="20 reps to prime the upper back before pressing."),
    _ex("worlds_greatest_stretch", "World's Greatest Stretch", Pattern.WARMUP,
        ("hips", "thoracic"), cue="Lunge, elbow to instep, rotate and reach up."),
]

_MOBILITY = [
    _ex("hip_flexor_stretch", "Kneeling Hip Flexor Stretch", Pattern.MOBILITY, ("hips",),
        unilateral=True, cue="Squeeze the glute of the down leg; 45s per side."),
    _ex("hamstring_stretch", "Seated Hamstring Stretch", Pattern.MOBILITY, ("hamstrings",),
        cue="Hinge from the hips with a long spine; 45s."),
    _ex("figure_four_stretch", "Figure-Four Glute Stretch", Pattern.MOBILITY, ("glutes",),
        unilateral=True, cue="45s per side, breathe into it."),
    _ex("cat_cow", "Cat-Cow", Pattern.MOBILITY, ("spine",), avoid=(WRIST,),
        cue="10 slow cycles, moving one vertebra at a time."),
    _ex("thoracic_rotation", "Open Book Thoracic Rotation", Pattern.MOBILITY, ("thoracic",),
        unilateral=True, cue="8 per side, eyes follow the hand."),
    _ex("childs_pose", "Child's Pose", Pattern.MOBILITY, ("lats", "spine"),
        cue="60s, reaching long and breathing slow."),
    _ex("doorway_chest_stretch", "Doorway Chest Stretch", Pattern.MOBILITY, ("chest",),
        avoid=(SHOULDER,), cue="45s per side after pressing days."),
    _ex("ankle_rocks", "Ankle Rocks", Pattern.MOBILITY, ("ankles",),
        cue="Knee over the toes, heel down; 10 per side."),
    _ex("calf_stretch", "Wall Calf Stretch", Pattern.MOBILITY, ("calves",),
        unilateral=True, cue="45s per side."),
    _ex("supine_twist", "Supine Spinal Twist", Pattern.MOBILITY, ("spine", "glutes"),
        cue="60s per side to finish and downshift."),
]

EXERCISES: list[Exercise] = (
    _SQUAT + _HINGE + _LUNGE + _H_PUSH + _V_PUSH + _H_PULL + _V_PULL + _CARRY
    + _CORE + _ARMS + _SHOULDERS + _LEGS_ISO + _CONDITIONING + _WARMUP + _MOBILITY
)

EXERCISES_BY_ID: dict[str, Exercise] = {ex.id: ex for ex in EXERCISES}


def by_pattern(pattern: Pattern) -> list[Exercise]:
    return [ex for ex in EXERCISES if ex.pattern is pattern]


def filter_exercises(
    pattern: Pattern,
    *,
    equipment: frozenset[str],
    level: Level,
    limitations: frozenset[str] = frozenset(),
    low_impact_only: bool = False,
    compound_only: bool = False,
) -> list[Exercise]:
    """Every exercise in `pattern` this person can actually perform.

    Order is the library's declaration order, which runs easiest-to-hardest
    within each pattern, so callers that just take the first match get a
    sensible default.
    """
    results = []
    for ex in by_pattern(pattern):
        if not ex.is_available(equipment):
            continue
        if ex.min_level > level:
            continue
        if ex.avoid_if & limitations:
            continue
        if low_impact_only and ex.impact is not Impact.LOW:
            continue
        if compound_only and not ex.is_compound:
            continue
        results.append(ex)
    return results
