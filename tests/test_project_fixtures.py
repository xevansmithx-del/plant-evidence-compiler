from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from plant_evidence import compile_project, load_project, validate_capsule

FIXTURE_DIR = Path(__file__).parents[1] / "examples" / "projects"


@pytest.mark.parametrize(
    ("filename", "expected_disposition", "expected_blockers"),
    [
        (
            "susceptibility_knockout.yaml",
            "NO_RELEASE",
            {"target_genotype_sequence", "guide_specificity"},
        ),
        (
            "dominant_resistance.yaml",
            "HOLD",
            {
                "donor_haplotype",
                "authenticated_material",
                "authenticated_pathogen_isolate",
                "transformation_readiness",
            },
        ),
        (
            "annotation_robustness.yaml",
            "HOLD",
            {"denominator_definition", "corpus_completeness"},
        ),
        (
            "provenance_audit.yaml",
            "HOLD",
            {"artifact_manifest", "record_publication_identity_bridge"},
        ),
        (
            "comparative_identity.yaml",
            "HOLD",
            {
                "publication_family_identity",
                "deduplication",
                "qualified_blinded_adjudication",
                "biological_run",
            },
        ),
    ],
)
def test_public_fixture_compiles_fail_closed(
    tmp_path: Path,
    filename: str,
    expected_disposition: str,
    expected_blockers: set[str],
) -> None:
    """Every archetype must compile and preserve its decisive blockers."""

    fixture = FIXTURE_DIR / filename
    output = tmp_path / fixture.stem

    compile_project(fixture, output)

    decision = json.loads((output / "decision.json").read_text(encoding="utf-8"))
    assert decision["disposition"] == expected_disposition

    blocker_ids = {gate["id"] for gate in decision["gates"] if gate["disposition"] != "PASS"}
    assert expected_blockers <= blocker_ids

    validation = validate_capsule(output)
    assert validation.valid, validation.errors


@pytest.mark.parametrize("fixture", sorted(FIXTURE_DIR.glob("*.yaml")), ids=lambda p: p.stem)
def test_public_fixture_contains_only_synthetic_metadata(fixture: Path) -> None:
    """Guard against accidentally turning local research inputs into examples."""

    raw = fixture.read_text(encoding="utf-8")
    project = load_project(fixture)

    assert project.project.species.startswith("Illustrative")
    assert "synthetic" in (project.project.summary or "").casefold()
    assert project.public_release.data_classification == "public"
    assert project.public_release.contains_unpublished_sequences is False
    assert project.public_release.contains_personal_data is False
    assert project.public_release.contains_secrets is False

    assert all(
        item.accession is None or item.accession.startswith("SYNTH-") for item in project.identities
    )
    assert all(item.checksum_sha256 is None for item in project.identities)
    assert all(item.uri is None for item in project.identities)
    assert all(item.accession is None for item in project.evidence)
    assert all(item.checksum_sha256 is None for item in project.evidence)
    assert all(item.source_uri is None for item in project.evidence)
    assert project.source_receipts
    assert all(item.kind.value == "synthetic_fixture" for item in project.source_receipts)
    assert all(item.verified is True for item in project.source_receipts)
    assert all(
        (item.citation or "").startswith("Plant Evidence Compiler synthetic fixture")
        for item in project.source_receipts
    )
    assert all(item.source_uri is None for item in project.source_receipts)
    assert all(item.accession is None for item in project.source_receipts)
    assert all(item.checksum_sha256 is not None for item in project.source_receipts)

    assert "/Users/" not in raw
    assert "file://" not in raw
    assert re.search(r"[ACGT]{20,}", raw, flags=re.IGNORECASE) is None
