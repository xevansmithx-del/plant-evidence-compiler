"""Safe loading and canonical serialization helpers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from .models import ProjectSpec

MAX_PROJECT_BYTES = 2 * 1024 * 1024


class ProjectLoadError(ValueError):
    """Raised when a project file cannot be safely parsed or validated."""


class _UniqueKeySafeLoader(yaml.SafeLoader):
    pass


def _construct_unique_mapping(
    loader: _UniqueKeySafeLoader,
    node: yaml.MappingNode,
    deep: bool = False,
) -> dict[Any, Any]:
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise ProjectLoadError("project YAML contains an unhashable mapping key") from exc
        if duplicate:
            raise ProjectLoadError(f"project YAML contains duplicate key: {key!r}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeySafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


def load_project(path: str | Path) -> ProjectSpec:
    """Load a strict public project document from YAML or JSON.

    ``safe_load`` semantics, duplicate-key rejection, a small input-size limit,
    and strict Pydantic models keep the public document free of executable YAML
    tags and accidental undeclared fields.
    """

    project_path = Path(path)
    try:
        size = project_path.stat().st_size
    except OSError as exc:
        raise ProjectLoadError(f"cannot read project file: {project_path}") from exc
    if size > MAX_PROJECT_BYTES:
        raise ProjectLoadError(
            f"project file is {size} bytes; maximum allowed size is {MAX_PROJECT_BYTES} bytes"
        )

    try:
        raw_text = project_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ProjectLoadError(f"cannot read UTF-8 project file: {project_path}") from exc

    try:
        if project_path.suffix.casefold() == ".json":
            raw = json.loads(raw_text, object_pairs_hook=_unique_json_object)
        else:
            raw = yaml.load(raw_text, Loader=_UniqueKeySafeLoader)
    except (json.JSONDecodeError, yaml.YAMLError, ProjectLoadError) as exc:
        raise ProjectLoadError(f"cannot parse project file {project_path}: {exc}") from exc

    if not isinstance(raw, Mapping):
        raise ProjectLoadError("project document root must be a mapping")
    try:
        return ProjectSpec.model_validate(dict(raw))
    except ValidationError as exc:
        raise ProjectLoadError(_format_validation_error(exc)) from exc


def coerce_project(spec_or_path: ProjectSpec | Mapping[str, Any] | str | Path) -> ProjectSpec:
    """Normalize a model, mapping, or path to a validated ``ProjectSpec``."""

    if isinstance(spec_or_path, ProjectSpec):
        return spec_or_path
    if isinstance(spec_or_path, (str, Path)):
        return load_project(spec_or_path)
    if isinstance(spec_or_path, Mapping):
        try:
            return ProjectSpec.model_validate(dict(spec_or_path))
        except ValidationError as exc:
            raise ProjectLoadError(_format_validation_error(exc)) from exc
    raise ProjectLoadError(
        "project must be a ProjectSpec, mapping, or path to a YAML/JSON project file"
    )


def canonical_json_bytes(value: Any, *, newline: bool = True) -> bytes:
    """Serialize JSON deterministically for hashing and capsule output."""

    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json", exclude_none=True)
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if newline:
        text += "\n"
    return text.encode("utf-8")


def canonical_project_sha256(project: ProjectSpec) -> str:
    payload = canonical_json_bytes(project, newline=False)
    return hashlib.sha256(payload).hexdigest()


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProjectLoadError(f"project JSON contains duplicate key: {key!r}")
        result[key] = value
    return result


def _format_validation_error(error: ValidationError) -> str:
    messages: list[str] = []
    for detail in error.errors(include_url=False, include_context=False):
        location = ".".join(str(part) for part in detail["loc"]) or "document"
        messages.append(f"{location}: {detail['msg']}")
    return "project validation failed: " + "; ".join(messages)
