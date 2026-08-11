from __future__ import annotations

import json
from importlib.resources import files

import pytest

tooluniverse = pytest.importorskip(
    "tooluniverse", reason="install the 'tooluniverse' extra to test plugin integration"
)

from tooluniverse import ToolUniverse  # noqa: E402
from tooluniverse.tool_registry import get_tool_registry  # noqa: E402

from plant_evidence_tu.plant_evidence_tool import PlantEvidenceTool  # noqa: E402


class _Result:
    def __init__(self, **values: object) -> None:
        self.values = values

    def model_dump(self, *, mode: str) -> dict[str, object]:
        assert mode == "json"
        return self.values


def _configs() -> list[dict[str, object]]:
    config_path = files("plant_evidence_tu").joinpath("data/plant_evidence_tools.json")
    return json.loads(config_path.read_text(encoding="utf-8"))


def _config(name: str) -> dict[str, object]:
    return next(config for config in _configs() if config["name"] == name)


def test_tool_names_configs_and_examples_are_public_contracts() -> None:
    configs = _configs()
    assert [config["name"] for config in configs] == [
        "PlantEvidence_preflight",
        "PlantEvidence_compile",
        "PlantEvidence_validate",
    ]
    assert all(len(config["name"]) <= 55 for config in configs)
    assert all(config["type"] == "PlantEvidenceTool" for config in configs)
    assert all(config["test_examples"] for config in configs)
    assert all("oneOf" in config["return_schema"] for config in configs)
    assert "PlantEvidenceTool" in get_tool_registry()


def test_direct_class_dispatches_all_wrappers(monkeypatch: pytest.MonkeyPatch) -> None:
    import plant_evidence

    monkeypatch.setattr(
        plant_evidence,
        "preflight_project",
        lambda project: _Result(disposition="HOLD", project=project),
        raising=False,
    )
    monkeypatch.setattr(
        plant_evidence,
        "compile_project",
        lambda project, out_dir: _Result(
            disposition="NO_RELEASE", project=project, out_dir=out_dir
        ),
        raising=False,
    )
    monkeypatch.setattr(
        plant_evidence,
        "validate_capsule",
        lambda capsule: _Result(valid=True, capsule=capsule),
        raising=False,
    )

    preflight = PlantEvidenceTool(_config("PlantEvidence_preflight")).run(
        {"project": {"schema_version": "1.0"}}
    )
    compiled = PlantEvidenceTool(_config("PlantEvidence_compile")).run(
        {"project": "project.yaml", "out_dir": "results/example"}
    )
    validated = PlantEvidenceTool(_config("PlantEvidence_validate")).run(
        {"capsule": "results/example"}
    )

    assert preflight["status"] == "success"
    assert preflight["data"]["decision"]["disposition"] == "HOLD"
    assert compiled["status"] == "success"
    assert compiled["data"]["capsule_path"] == "results/example"
    assert validated == {
        "status": "success",
        "operation": "validate",
        "data": {"validation": {"valid": True, "capsule": "results/example"}},
    }


def test_direct_class_returns_standard_error_dict() -> None:
    result = PlantEvidenceTool(_config("PlantEvidence_compile")).run({"project": "project.yaml"})
    assert result == {
        "status": "error",
        "operation": "compile",
        "error": "Missing required parameter: out_dir",
        "error_type": "ValueError",
    }


def test_compile_example_can_safely_reuse_only_an_identical_capsule(tmp_path) -> None:
    tool = PlantEvidenceTool(_config("PlantEvidence_compile"))
    capsule = tmp_path / "capsule"
    project = {
        "schema_version": "1.0",
        "project": {
            "id": "tu-idempotent",
            "title": "Synthetic ToolUniverse idempotence fixture",
            "species": "Illustrative plant",
            "study_kind": "provenance_audit",
        },
        "identities": [{"id": "dataset", "kind": "dataset", "label": "Synthetic public dataset"}],
        "public_release": {
            "data_classification": "public",
            "contains_unpublished_sequences": False,
            "contains_personal_data": False,
            "contains_secrets": False,
            "license": "CC0-1.0",
        },
    }
    arguments = {
        "project": project,
        "out_dir": str(capsule),
        "reuse_if_identical": True,
    }

    first = tool.run(arguments)
    second = tool.run(arguments)
    changed = json.loads(json.dumps(project))
    changed["project"]["title"] = "Different normalized input"
    rejected = tool.run({**arguments, "project": changed})

    assert first["status"] == "success"
    assert second["status"] == "success"
    assert second["data"]["decision"]["input_sha256"] == first["data"]["decision"]["input_sha256"]
    assert rejected["status"] == "error"
    assert rejected["error_type"] == "FileExistsError"
    assert "different input" in rejected["error"]


def test_tooluniverse_loads_installed_entry_point_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import plant_evidence

    monkeypatch.setattr(
        plant_evidence,
        "preflight_project",
        lambda project: _Result(disposition="HOLD", project_id=project["project"]["id"]),
        raising=False,
    )
    tu = ToolUniverse(tool_files={}, keep_default_tools=False)
    tu.load_tools(include_tools=["PlantEvidence_preflight"])

    result = tu.tools.PlantEvidence_preflight(project={"project": {"id": "public-example"}})
    assert result["status"] == "success"
    assert result["data"]["decision"] == {
        "disposition": "HOLD",
        "project_id": "public-example",
    }
