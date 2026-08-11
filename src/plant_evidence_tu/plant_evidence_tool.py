"""ToolUniverse 1.4.0 wrappers for Plant Evidence Compiler."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from tooluniverse.base_tool import BaseTool
from tooluniverse.tool_registry import register_tool


@register_tool("PlantEvidenceTool")
class PlantEvidenceTool(BaseTool):
    """Dispatch the three public Plant Evidence Compiler operations.

    Scientific dispositions live inside ``data``. The wrapper-level ``status``
    reports only whether the requested software operation completed.
    """

    _OPERATIONS = frozenset({"preflight", "compile", "validate"})

    def run(self, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run one configured operation and always return a result dictionary."""

        args = dict(arguments or {})
        operation = args.get("operation") or self.get_schema_const_operation()

        if operation not in self._OPERATIONS:
            return self._error(
                str(operation or "unknown"),
                "Unknown operation; expected preflight, compile, or validate",
                "ValueError",
            )

        try:
            if operation == "preflight":
                return self._run_preflight(args)
            if operation == "compile":
                return self._run_compile(args)
            return self._run_validate(args)
        except Exception as exc:  # ToolUniverse tools return errors; they do not raise.
            return self._error(operation, str(exc) or type(exc).__name__, type(exc).__name__)

    def _run_preflight(self, arguments: dict[str, Any]) -> dict[str, Any]:
        project = self._required_project(arguments)
        from plant_evidence import preflight_project

        decision = preflight_project(project)
        return self._success("preflight", {"decision": _jsonable(decision)})

    def _run_compile(self, arguments: dict[str, Any]) -> dict[str, Any]:
        project = self._required_project(arguments)
        out_dir = _required_text(arguments, "out_dir")
        reuse_if_identical = arguments.get("reuse_if_identical", False)
        if not isinstance(reuse_if_identical, bool):
            raise ValueError("reuse_if_identical must be a boolean")
        from plant_evidence import compile_project

        try:
            decision = compile_project(project, out_dir)
        except FileExistsError:
            if not reuse_if_identical:
                raise
            decision = self._reuse_identical_capsule(project, out_dir)
        return self._success(
            "compile",
            {
                "decision": _jsonable(decision),
                "capsule_path": str(Path(out_dir)),
            },
        )

    @staticmethod
    def _reuse_identical_capsule(project: str | Mapping[str, Any], out_dir: str) -> Any:
        """Reuse only an intact capsule compiled from the byte-equivalent normalized input."""

        import json

        from plant_evidence import preflight_project, validate_capsule

        validation = validate_capsule(out_dir)
        if not validation.valid:
            raise FileExistsError(
                "capsule destination exists but is not an intact reusable capsule"
            )
        decision_path = Path(out_dir) / "decision.json"
        existing = json.loads(decision_path.read_text(encoding="utf-8"))
        desired = preflight_project(project)
        if existing.get("input_sha256") != desired.input_sha256:
            raise FileExistsError(
                "capsule destination exists but was compiled from different input"
            )
        return desired

    def _run_validate(self, arguments: dict[str, Any]) -> dict[str, Any]:
        capsule = _required_text(arguments, "capsule")
        from plant_evidence import validate_capsule

        validation = validate_capsule(capsule)
        return self._success("validate", {"validation": _jsonable(validation)})

    @staticmethod
    def _required_project(arguments: dict[str, Any]) -> str | Mapping[str, Any]:
        project = arguments.get("project")
        if isinstance(project, str):
            if project.strip():
                return project
        elif isinstance(project, Mapping) and project:
            return project
        raise ValueError("Missing required parameter: project")

    @staticmethod
    def _success(operation: str, data: dict[str, Any]) -> dict[str, Any]:
        return {"status": "success", "operation": operation, "data": data}

    @staticmethod
    def _error(operation: str, message: str, error_type: str) -> dict[str, Any]:
        return {
            "status": "error",
            "operation": operation,
            "error": message,
            "error_type": error_type,
        }


def _required_text(arguments: dict[str, Any], name: str) -> str:
    value = arguments.get(name)
    if isinstance(value, str) and value.strip():
        return value
    raise ValueError(f"Missing required parameter: {name}")


def _jsonable(value: Any) -> Any:
    """Convert supported model outputs to JSON-compatible deterministic values."""

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Enum):
        return _jsonable(value.value)
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump(mode="json"))
    if is_dataclass(value) and not isinstance(value, type):
        return _jsonable(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return [_jsonable(item) for item in sorted(value, key=repr)]
    return str(value)
