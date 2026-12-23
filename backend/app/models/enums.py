from enum import StrEnum


class UnitPreference(StrEnum):
    """Supported display weight units (canonical storage is always kg)."""

    KG = "kg"
    LBS = "lbs"


class EquipmentType(StrEnum):
    """Equipment categories for exercises."""

    BARBELL = "barbell"
    DUMBBELL = "dumbbell"
    MACHINE = "machine"
    CABLE = "cable"
    BODYWEIGHT = "bodyweight"
    KETTLEBELL = "kettlebell"
    OTHER = "other"


class MuscleGroup(StrEnum):
    """Canonical muscle groups used for exercise classification and volume analytics."""

    CHEST = "chest"
    BACK = "back"
    SHOULDERS = "shoulders"
    QUADS = "quads"
    HAMSTRINGS = "hamstrings"
    GLUTES = "glutes"
    BICEPS = "biceps"
    TRICEPS = "triceps"
    CALVES = "calves"
    CORE = "core"
    FOREARMS = "forearms"
    TRAPS = "traps"


class MuscleRole(StrEnum):
    """Muscle activation role determining effective volume factor (1.00 vs 0.50)."""

    PRIMARY = "primary"
    SECONDARY = "secondary"


class SetType(StrEnum):
    """Workout set classification; only WARMUP is excluded from effective volume and e1RM."""

    WARMUP = "warmup"
    WORKING = "working"
    DROPSET = "dropset"
    FAILURE = "failure"
