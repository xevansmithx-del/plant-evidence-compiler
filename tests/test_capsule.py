from __future__ import annotations

import hashlib
import json
import os
from importlib.metadata import version
from pathlib import Path

import pytest

from plant_evidence import Disposition, ProjectSpec, compile_project, validate_capsule
from plant_evidence.capsule import CAPSULE_MEMBERS, MANIFEST_NAME
from plant_evidence.engine import required_gate_rules
from plant_evidence.models import StudyKind


def compilable_project() -> ProjectSpec:
    evidence = []
    gates = []
    receipts = []
    for rule in required_gate_rules(StudyKind.PROVENANCE_AUDIT):
        evidence_id = f"ev-{rule.id}"
        receipt_id = f"receipt-{rule.id}"
        receipt = {
            "id": receipt_id,
            "kind": "synthetic_fixture",
            "title": f"Synthetic receipt for {rule.id}",
            "source_uri": f"https://example.invalid/receipts/{rule.id}",
            "verified": True,
            "identity_ids": ["dataset"],
        }
        if rule.require_checksum_receipt:
            receipt["kind"] = "file_digest"
            receipt["checksum_sha256"] = hashlib.sha256(rule.id.encode()).hexdigest()
        if rule.require_license_receipt:
            receipt["kind"] = "rights"
            receipt["license"] = "CC0-1.0"
        receipts.append(receipt)
        evidence.append(
            {
                "id": evidence_id,
                "kind": sorted(rule.evidence_kinds, key=lambda item: item.value)[0].value,
                "title": f"Synthetic evidence for {rule.id}",
                "method": "Truth-known synthetic fixture inspection",
                "verification": "verified",
                "receipt_ids": [receipt_id],
                "identity_ids": (
                    ["dataset", "release-record"] if rule.require_identity_edge else ["dataset"]
                ),
                "gate_ids": [rule.id],
            }
        )
        gates.append(
            {
                "id": rule.id,
                "disposition": "PASS",
                "rationale": "Grounded by synthetic public evidence.",
                "evidence_ids": [evidence_id],
            }
        )
    return ProjectSpec.model_validate(
        {
            "project": {
                "id": "capsule-demo",
                "title": "Deterministic capsule demo",
                "species": "Example plant",
                "study_kind": "provenance_audit",
            },
            "identities": [
                {
                    "id": "dataset",
                    "kind": "dataset",
                    "label": "Synthetic public dataset",
                    "uri": "https://example.invalid/datasets/capsule-demo",
                },
                {
                    "id": "release-record",
                    "kind": "reference",
                    "label": "Synthetic release record",
                    "uri": "https://example.invalid/releases/capsule-demo",
                },
            ],
            "identity_edges": [
                {
                    "source_id": "dataset",
                    "target_id": "release-record",
                    "relation": "described_by",
                }
            ],
            "source_receipts": receipts,
            "evidence": evidence,
            "gates": gates,
            "public_release": {
                "data_classification": "public",
                "contains_unpublished_sequences": False,
                "contains_personal_data": False,
                "contains_secrets": False,
                "license": "CC0-1.0",
            },
        }
    )


def capsule_bytes(path: Path) -> dict[str, bytes]:
    return {item.name: item.read_bytes() for item in sorted(path.iterdir()) if item.is_file()}


def refresh_manifest_digest(capsule: Path, member: str) -> None:
    digest = hashlib.sha256((capsule / member).read_bytes()).hexdigest()
    manifest = capsule / MANIFEST_NAME
    lines = manifest.read_text(encoding="utf-8").splitlines()
    manifest.write_text(
        "\n".join(f"{digest}  {member}" if line.endswith(f"  {member}") else line for line in lines)
        + "\n",
        encoding="utf-8",
    )


def test_twin_capsules_are_byte_identical_and_valid(tmp_path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first_decision = compile_project(compilable_project(), first)
    second_decision = compile_project(compilable_project(), second)

    assert first_decision == second_decision
    assert capsule_bytes(first) == capsule_bytes(second)
    assert sorted(capsule_bytes(first)) == sorted((*CAPSULE_MEMBERS, MANIFEST_NAME))

    validation = validate_capsule(first)
    assert validation.valid is True
    assert validation.disposition is Disposition.PASS
    assert sorted(validation.files_verified) == sorted(CAPSULE_MEMBERS)

    ro_crate = json.loads((first / "ro-crate-metadata.json").read_text(encoding="utf-8"))
    software = next(
        item for item in ro_crate["@graph"] if item.get("@id") == "#plant-evidence-compiler"
    )
    assert software["softwareVersion"] == version("plant-evidence-compiler")


def test_content_tamper_is_rejected_by_digest(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    with (capsule / "decision_report.md").open("ab") as handle:
        handle.write(b"tampered\n")

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert validation.disposition is Disposition.INVALID
    assert "digest mismatch: decision_report.md" in validation.errors


def test_semantic_decision_tamper_is_rejected_even_with_refreshed_manifest(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    decision_path = capsule / "decision.json"
    decision = json.loads(decision_path.read_text(encoding="utf-8"))
    decision["disposition"] = "HOLD"
    decision["rationale"] = ["Attacker-supplied disposition."]
    decision_path.write_text(
        json.dumps(decision, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    refresh_manifest_digest(capsule, "decision.json")

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert validation.disposition is Disposition.INVALID
    assert "decision.json does not match deterministic project preflight" in validation.errors
    assert "derived member does not match project.json: decision.json" in validation.errors


def test_malformed_manifest_is_rejected(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    (capsule / MANIFEST_NAME).write_text("not a sha256 manifest\n", encoding="utf-8")

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert any("invalid manifest line" in error for error in validation.errors)
    assert any("manifest omits members" in error for error in validation.errors)


def test_extra_member_is_rejected(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    (capsule / "unexpected.txt").write_text("unexpected", encoding="utf-8")

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert "unexpected capsule members: unexpected.txt" in validation.errors


def test_extra_directory_is_rejected(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    (capsule / "unexpected-directory").mkdir()

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert any("unexpected-directory" in error for error in validation.errors)
    assert "capsule member must be a regular file: unexpected-directory" in validation.errors


def test_symlinked_expected_member_is_rejected_even_when_bytes_match(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    member = capsule / "evidence_ledger.tsv"
    external = tmp_path / "external-evidence.tsv"
    external.write_bytes(member.read_bytes())
    member.unlink()
    os.symlink(external, member)

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert "capsule member must not be a symlink: evidence_ledger.tsv" in validation.errors


def test_missing_manifest_is_rejected(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    (capsule / MANIFEST_NAME).unlink()

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert f"missing capsule members: {MANIFEST_NAME}" in validation.errors


def test_missing_required_member_is_rejected(tmp_path) -> None:
    capsule = tmp_path / "capsule"
    compile_project(compilable_project(), capsule)
    (capsule / "identity_lock.json").unlink()

    validation = validate_capsule(capsule)
    assert validation.valid is False
    assert any("identity_lock.json" in error for error in validation.errors)


def test_compile_refuses_nonempty_destination_without_overwrite(tmp_path) -> None:
    destination = tmp_path / "existing"
    destination.mkdir()
    sentinel = destination / "user-work.txt"
    sentinel.write_text("preserve me", encoding="utf-8")

    with pytest.raises(FileExistsError, match="not empty"):
        compile_project(compilable_project(), destination)
    assert sentinel.read_text(encoding="utf-8") == "preserve me"


def test_compile_refuses_destination_that_is_a_file(tmp_path) -> None:
    destination = tmp_path / "existing"
    destination.write_text("preserve me", encoding="utf-8")

    with pytest.raises(FileExistsError, match="not a directory"):
        compile_project(compilable_project(), destination)
    assert destination.read_text(encoding="utf-8") == "preserve me"
