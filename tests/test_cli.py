from __future__ import annotations

import json

import yaml
from typer.testing import CliRunner

from plant_evidence import validate_capsule
from plant_evidence.cli import app

runner = CliRunner()


def project_payload() -> dict:
    return {
        "schema_version": "1.0",
        "project": {
            "id": "cli-demo",
            "title": "CLI synthetic demo",
            "species": "Example plant",
            "study_kind": "provenance_audit",
        },
        "identities": [{"id": "dataset", "kind": "dataset", "label": "Synthetic dataset"}],
        "public_release": {
            "data_classification": "public",
            "contains_unpublished_sequences": False,
            "contains_personal_data": False,
            "contains_secrets": False,
            "license": "CC0-1.0",
        },
    }


def write_project(tmp_path):
    path = tmp_path / "project.yaml"
    path.write_text(yaml.safe_dump(project_payload(), sort_keys=False), encoding="utf-8")
    return path


def test_version_smoke() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == "plant-evidence 0.1.0"


def test_schema_stdout_is_json_schema() -> None:
    result = runner.invoke(app, ["schema"])
    assert result.exit_code == 0, result.output
    schema = json.loads(result.stdout)
    assert schema["title"] == "ProjectSpec"
    assert schema["additionalProperties"] is False
    assert "project" in schema["properties"]


def test_schema_can_be_written(tmp_path) -> None:
    destination = tmp_path / "schema" / "project.schema.json"
    result = runner.invoke(app, ["schema", "--out", str(destination)])
    assert result.exit_code == 0, result.output
    assert json.loads(destination.read_text(encoding="utf-8"))["title"] == "ProjectSpec"


def test_preflight_outputs_machine_readable_decision(tmp_path) -> None:
    project = write_project(tmp_path)
    result = runner.invoke(app, ["preflight", str(project)])
    assert result.exit_code == 0, result.output
    decision = json.loads(result.stdout)
    assert decision["project_id"] == "cli-demo"
    assert decision["disposition"] == "HOLD"
    assert decision["decision_schema_version"] == "1.0"


def test_preflight_require_pass_returns_scientific_block_exit(tmp_path) -> None:
    project = write_project(tmp_path)
    result = runner.invoke(app, ["preflight", str(project), "--require-pass"])
    assert result.exit_code == 3, result.output
    assert json.loads(result.stdout)["disposition"] == "HOLD"


def test_compile_and_validate_smoke(tmp_path) -> None:
    project = write_project(tmp_path)
    capsule = tmp_path / "capsule"

    compile_result = runner.invoke(
        app,
        ["compile", str(project), "--out", str(capsule)],
    )
    assert compile_result.exit_code == 0, compile_result.output
    compilation = json.loads(compile_result.stdout)
    assert compilation["capsule"] == str(capsule)
    assert compilation["disposition"] == "HOLD"

    validate_result = runner.invoke(app, ["validate", str(capsule)])
    assert validate_result.exit_code == 0, validate_result.output
    validation = json.loads(validate_result.stdout)
    assert validation["valid"] is True
    assert validation["disposition"] == "HOLD"


def test_compile_require_pass_preserves_blocked_capsule_and_returns_exit_three(tmp_path) -> None:
    project = write_project(tmp_path)
    capsule = tmp_path / "capsule"

    result = runner.invoke(
        app,
        ["compile", str(project), "--out", str(capsule), "--require-pass"],
    )

    assert result.exit_code == 3, result.output
    assert json.loads(result.stdout)["disposition"] == "HOLD"
    assert validate_capsule(capsule).valid is True


def test_validate_returns_nonzero_for_tamper(tmp_path) -> None:
    project = write_project(tmp_path)
    capsule = tmp_path / "capsule"
    assert runner.invoke(app, ["compile", str(project), "--out", str(capsule)]).exit_code == 0
    (capsule / "evidence_ledger.tsv").write_text("tampered\n", encoding="utf-8")

    result = runner.invoke(app, ["validate", str(capsule)])
    assert result.exit_code == 1
    assert json.loads(result.stdout)["valid"] is False
