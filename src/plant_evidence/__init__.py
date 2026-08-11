"""Plant Evidence Compiler public API."""

from .capsule import compile_project, validate_capsule
from .engine import preflight_project, required_gate_rules
from .io import ProjectLoadError, load_project
from .models import (
    CapsuleValidation,
    Decision,
    Disposition,
    ProjectSpec,
    StudyKind,
    public_json_schema,
)

__version__ = "0.1.0"

__all__ = [
    "CapsuleValidation",
    "Decision",
    "Disposition",
    "ProjectLoadError",
    "ProjectSpec",
    "StudyKind",
    "compile_project",
    "load_project",
    "preflight_project",
    "public_json_schema",
    "required_gate_rules",
    "validate_capsule",
]
