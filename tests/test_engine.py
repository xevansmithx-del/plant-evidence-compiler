from __future__ import annotations

import pytest

from plant_evidence import (
    Disposition,
    ProjectSpec,
    preflight_project,
    required_gate_rules,
)
from plant_evidence.models import ClaimLevel, StudyKind

PUBLIC_RELEASE = {
    "data_classification": "public",
    "contains_unpublished_sequences": False,
    "contains_personal_data": False,
    "contains_secrets": False,
    "license": "Apache-2.0",
}
GROUNDED_IDENTITY_IDS = [
    "material",
    "reference",
    "target",
    "haplotype",
    "guide",
    "pathogen",
    "delivery-assay",
]


def complete_project(study_kind: StudyKind = StudyKind.PROVENANCE_AUDIT) -> ProjectSpec:
    gates = []
    evidence = []
    receipts = []
    for index, rule in enumerate(required_gate_rules(study_kind), start=1):
        evidence_id = f"ev-{rule.id}"
        receipt_id = f"receipt-{rule.id}"
        evidence_kind = sorted(rule.evidence_kinds, key=lambda item: item.value)[0].value
        receipts.append(
            {
                "id": receipt_id,
                "kind": "rights" if rule.id == "rights_and_licenses" else "execution",
                "title": f"Synthetic receipt for {rule.id}",
                "citation": "Repository-tracked truth-known synthetic test record.",
                "checksum_sha256": f"{index:064x}",
                "license": "Apache-2.0",
                "verified": True,
                "identity_ids": GROUNDED_IDENTITY_IDS,
            }
        )
        evidence.append(
            {
                "id": evidence_id,
                "kind": evidence_kind,
                "title": f"Synthetic evidence for {rule.id}",
                "method": "Deterministic truth-known test method",
                "verification": "verified",
                "receipt_ids": [receipt_id],
                "checksum_sha256": f"{index:064x}",
                "identity_ids": GROUNDED_IDENTITY_IDS,
                "gate_ids": [rule.id],
            }
        )
        gates.append(
            {
                "id": rule.id,
                "disposition": "PASS",
                "rationale": "The synthetic fixture satisfies this declared gate.",
                "evidence_ids": [evidence_id],
            }
        )
    return ProjectSpec.model_validate(
        {
            "schema_version": "1.0",
            "project": {
                "id": "engine-demo",
                "title": "Engine synthetic demo",
                "species": "Example plant",
                "study_kind": study_kind.value,
            },
            "identities": [
                {
                    "id": "material",
                    "kind": "germplasm",
                    "label": "Synthetic experimental material",
                    "accession": "SYNTHETIC:MATERIAL",
                },
                {
                    "id": "reference",
                    "kind": "assembly",
                    "label": "Synthetic material-matched assembly",
                    "accession": "SYNTHETIC:REFERENCE",
                },
                {
                    "id": "target",
                    "kind": "gene",
                    "label": "Synthetic target locus",
                    "accession": "SYNTHETIC:TARGET",
                },
                {
                    "id": "haplotype",
                    "kind": "haplotype",
                    "label": "Synthetic donor haplotype",
                    "accession": "SYNTHETIC:HAPLOTYPE",
                },
                {
                    "id": "guide",
                    "kind": "guide",
                    "label": "Synthetic guide",
                    "accession": "SYNTHETIC:GUIDE",
                },
                {
                    "id": "pathogen",
                    "kind": "isolate",
                    "label": "Synthetic authenticated pathogen isolate",
                    "accession": "SYNTHETIC:PATHOGEN",
                },
                {
                    "id": "delivery-assay",
                    "kind": "assay",
                    "label": "Synthetic delivery-validation assay",
                    "accession": "SYNTHETIC:DELIVERY",
                },
                {
                    "id": "dataset",
                    "kind": "dataset",
                    "label": "Synthetic public dataset",
                    "accession": "SYNTHETIC:DATASET",
                },
            ],
            "identity_edges": [
                {
                    "source_id": "material",
                    "target_id": "reference",
                    "relation": "sequenced_as",
                },
                {"source_id": "reference", "target_id": "target", "relation": "contains"},
                {
                    "source_id": "reference",
                    "target_id": "haplotype",
                    "relation": "contains",
                },
                {"source_id": "target", "target_id": "guide", "relation": "targeted_by"},
                {"source_id": "material", "target_id": "target", "relation": "carries"},
                {
                    "source_id": "material",
                    "target_id": "haplotype",
                    "relation": "carries",
                },
                {
                    "source_id": "material",
                    "target_id": "pathogen",
                    "relation": "challenged_with",
                },
                {
                    "source_id": "material",
                    "target_id": "delivery-assay",
                    "relation": "validated_with",
                },
            ],
            "source_receipts": receipts,
            "evidence": evidence,
            "gates": gates,
            "public_release": PUBLIC_RELEASE,
        }
    )


def add_grounded_causal_claim(payload: dict) -> None:
    payload["source_receipts"].append(
        {
            "id": "receipt-causal",
            "kind": "execution",
            "title": "Synthetic causal execution receipt",
            "citation": "Truth-known blinded intervention record.",
            "checksum_sha256": "f" * 64,
            "license": "Apache-2.0",
            "verified": True,
            "identity_ids": ["material", "target"],
        }
    )
    payload["evidence"].append(
        {
            "id": "causal-result",
            "kind": "causal_experiment",
            "title": "Synthetic causal result",
            "method": "Blinded randomized truth-known intervention",
            "verification": "verified",
            "receipt_ids": ["receipt-causal"],
            "checksum_sha256": "f" * 64,
            "identity_ids": ["material", "target"],
            "claim_ids": ["causal-claim"],
            "gate_ids": [],
        }
    )
    payload["claims"] = [
        {
            "id": "causal-claim",
            "statement": "The intervention causes the synthetic phenotype.",
            "requested_level": "causal",
            "evidence_ids": ["causal-result"],
            "public": True,
        }
    ]


@pytest.mark.parametrize("study_kind", list(StudyKind))
def test_complete_grounded_project_passes(study_kind: StudyKind) -> None:
    decision = preflight_project(complete_project(study_kind))
    assert decision.disposition is Disposition.PASS
    assert all(gate.disposition is Disposition.PASS for gate in decision.gates)


def test_invalid_input_returns_explicit_invalid_decision() -> None:
    decision = preflight_project({"schema_version": "1.0", "project": {}})
    assert decision.disposition is Disposition.INVALID
    assert decision.project_id == "invalid"
    assert decision.claim_ceiling is ClaimLevel.DESCRIPTIVE


@pytest.mark.parametrize("study_kind", list(StudyKind))
def test_non_public_default_forces_no_release(study_kind: StudyKind) -> None:
    payload = complete_project(study_kind).model_dump(mode="json")
    payload.pop("public_release")
    decision = preflight_project(ProjectSpec.model_validate(payload))
    assert decision.disposition is Disposition.NO_RELEASE
    assert any("non-public by default" in reason for reason in decision.rationale)


def test_non_public_claim_blocks_otherwise_public_release() -> None:
    payload = complete_project().model_dump(mode="json")
    add_grounded_causal_claim(payload)
    payload["claims"][0]["public"] = False
    decision = preflight_project(payload)
    assert decision.disposition is Disposition.NO_RELEASE


def test_missing_required_gates_fail_closed() -> None:
    project = ProjectSpec.model_validate(
        {
            "project": {
                "id": "missing-gates",
                "title": "Missing gates",
                "species": "Example plant",
                "study_kind": "provenance_audit",
            },
            "identities": [{"id": "dataset", "kind": "dataset", "label": "Dataset"}],
            "public_release": PUBLIC_RELEASE,
        }
    )
    decision = preflight_project(project)
    assert decision.disposition is Disposition.HOLD
    assert {gate.id for gate in decision.gates if not gate.declared} == {
        "identity_lock",
        "input_provenance",
        "reproducibility",
        "contradiction_review",
        "artifact_manifest",
        "rights_and_licenses",
    }


def test_unlinked_pass_is_downgraded_to_hold() -> None:
    payload = complete_project().model_dump(mode="json")
    payload["gates"][0]["evidence_ids"] = []
    project = ProjectSpec.model_validate(payload)
    decision = preflight_project(project)
    gate = next(item for item in decision.gates if item.id == payload["gates"][0]["id"])
    assert gate.disposition is Disposition.HOLD
    assert "not evidence-linked" in gate.rationale
    assert decision.disposition is Disposition.HOLD


def test_allowed_evidence_kind_without_verification_or_receipt_cannot_pass() -> None:
    payload = complete_project().model_dump(mode="json")
    gate_id = "input_provenance"
    item = next(item for item in payload["evidence"] if gate_id in item["gate_ids"])
    item["verification"] = "unverified"
    item["receipt_ids"] = []
    gate = next(item for item in preflight_project(payload).gates if item.id == gate_id)
    assert gate.disposition is Disposition.HOLD
    assert "not structurally verified" in gate.rationale
    assert "evidence has no source receipt" in gate.rationale
    assert "evidence is not verified" in gate.rationale


def test_identity_lock_requires_anchored_edge_and_reproducibility_checksum() -> None:
    payload = complete_project().model_dump(mode="json")
    payload["identity_edges"] = []
    for identity in payload["identities"]:
        identity["accession"] = None
    reproducibility = next(
        item for item in payload["evidence"] if "reproducibility" in item["gate_ids"]
    )
    reproducibility["checksum_sha256"] = None
    receipt_id = reproducibility["receipt_ids"][0]
    next(item for item in payload["source_receipts"] if item["id"] == receipt_id)[
        "checksum_sha256"
    ] = None
    decision = preflight_project(payload)
    identity_gate = next(item for item in decision.gates if item.id == "identity_lock")
    reproducibility_gate = next(item for item in decision.gates if item.id == "reproducibility")
    assert identity_gate.disposition is Disposition.HOLD
    assert "explicit identity edge" in identity_gate.rationale
    assert "stable anchor" in identity_gate.rationale or "no accession" in identity_gate.rationale
    assert reproducibility_gate.disposition is Disposition.HOLD
    assert "checksum receipt" in reproducibility_gate.rationale


def test_rights_gate_requires_verified_licensed_receipt() -> None:
    payload = complete_project().model_dump(mode="json")
    rights_evidence = next(
        item for item in payload["evidence"] if "rights_and_licenses" in item["gate_ids"]
    )
    receipt = next(
        item for item in payload["source_receipts"] if item["id"] in rights_evidence["receipt_ids"]
    )
    receipt["license"] = None
    gate = next(
        item for item in preflight_project(payload).gates if item.id == "rights_and_licenses"
    )
    assert gate.disposition is Disposition.HOLD
    assert "rights receipt with a license" in gate.rationale


def test_similarity_never_supports_a_causal_claim() -> None:
    payload = complete_project().model_dump(mode="json")
    payload["source_receipts"].append(
        {
            "id": "receipt-similarity",
            "kind": "execution",
            "title": "Synthetic similarity receipt",
            "citation": "Truth-known similarity fixture.",
            "checksum_sha256": "e" * 64,
            "license": "Apache-2.0",
            "verified": True,
            "identity_ids": ["dataset"],
        }
    )
    payload["evidence"].append(
        {
            "id": "similarity-hit",
            "kind": "similarity",
            "title": "A sequence-similarity hit",
            "method": "Deterministic similarity fixture",
            "verification": "verified",
            "receipt_ids": ["receipt-similarity"],
            "identity_ids": ["dataset"],
            "claim_ids": ["causal-claim"],
            "gate_ids": [],
        }
    )
    payload["claims"] = [
        {
            "id": "causal-claim",
            "statement": "The candidate causes the phenotype.",
            "requested_level": "causal",
            "evidence_ids": ["similarity-hit"],
            "public": True,
        }
    ]
    decision = preflight_project(ProjectSpec.model_validate(payload))
    assert decision.disposition is Disposition.HOLD
    assert decision.claim_ceiling is ClaimLevel.SIMILARITY
    assert decision.claims[0].supported_ceiling is ClaimLevel.SIMILARITY
    assert "Similarity does not establish function or causality" in decision.claims[0].rationale


def test_audit_attack_allowed_kinds_without_receipts_cannot_yield_pass() -> None:
    study_kind = StudyKind.SUSCEPTIBILITY_KNOCKOUT
    gates = []
    evidence = []
    for rule in required_gate_rules(study_kind):
        evidence_id = f"ev-{rule.id}"
        evidence.append(
            {
                "id": evidence_id,
                "kind": sorted(rule.evidence_kinds, key=lambda item: item.value)[0].value,
                "title": f"Bare kind-only assertion for {rule.id}",
                "identity_ids": ["dataset"],
                "gate_ids": [rule.id],
            }
        )
        gates.append(
            {
                "id": rule.id,
                "disposition": "PASS",
                "rationale": "Declared PASS based only on an allowed evidence kind.",
                "evidence_ids": [evidence_id],
            }
        )
    evidence.append(
        {
            "id": "bare-causal",
            "kind": "causal_experiment",
            "title": "Unverified causal assertion",
            "identity_ids": ["dataset"],
            "claim_ids": ["causal-claim"],
        }
    )
    payload = {
        "project": {
            "id": "audit-kind-only-attack",
            "title": "Kind-only audit attack",
            "species": "Example plant",
            "study_kind": study_kind.value,
        },
        "identities": [{"id": "dataset", "kind": "dataset", "label": "Dataset"}],
        "identity_edges": [],
        "source_receipts": [],
        "evidence": evidence,
        "gates": gates,
        "claims": [
            {
                "id": "causal-claim",
                "statement": "The bare assertion causes the phenotype.",
                "requested_level": "causal",
                "evidence_ids": ["bare-causal"],
                "public": True,
            }
        ],
        "public_release": PUBLIC_RELEASE,
    }
    decision = preflight_project(payload)
    assert decision.disposition is Disposition.NO_RELEASE
    assert all(gate.disposition is not Disposition.PASS for gate in decision.gates)
    assert decision.claim_ceiling is ClaimLevel.DESCRIPTIVE
    assert decision.claims[0].disposition is Disposition.HOLD


def test_failed_required_gates_cap_grounded_causal_claim() -> None:
    payload = complete_project().model_dump(mode="json")
    for gate in payload["gates"]:
        gate["disposition"] = "HOLD"
    add_grounded_causal_claim(payload)
    decision = preflight_project(payload)
    assert decision.disposition is Disposition.HOLD
    assert decision.claim_ceiling is ClaimLevel.DESCRIPTIVE
    assert decision.claims[0].supported_ceiling is ClaimLevel.DESCRIPTIVE
    assert decision.claims[0].disposition is Disposition.HOLD
    assert "Required gates are unresolved or failed" in decision.claims[0].rationale


@pytest.mark.parametrize(
    "study_kind",
    [StudyKind.SUSCEPTIBILITY_KNOCKOUT, StudyKind.DOMINANT_RESISTANCE],
)
def test_grounded_causal_claim_can_pass_only_when_required_gates_pass(
    study_kind: StudyKind,
) -> None:
    payload = complete_project(study_kind).model_dump(mode="json")
    add_grounded_causal_claim(payload)
    decision = preflight_project(payload)
    assert decision.disposition is Disposition.PASS
    assert decision.claim_ceiling is ClaimLevel.CAUSAL
    assert decision.claims[0].disposition is Disposition.PASS


def test_generic_reference_dataset_cannot_pass_edit_identity_gates() -> None:
    payload = complete_project(StudyKind.SUSCEPTIBILITY_KNOCKOUT).model_dump(mode="json")
    add_grounded_causal_claim(payload)
    payload["identities"] = [
        {
            "id": "generic-reference",
            "kind": "reference",
            "label": "Generic reference",
            "accession": "SYNTHETIC:GENERIC-REFERENCE",
        },
        {
            "id": "generic-dataset",
            "kind": "dataset",
            "label": "Generic dataset",
            "accession": "SYNTHETIC:GENERIC-DATASET",
        },
    ]
    payload["identity_edges"] = [
        {
            "source_id": "generic-reference",
            "target_id": "generic-dataset",
            "relation": "describes",
        }
    ]
    generic_ids = ["generic-reference", "generic-dataset"]
    for receipt in payload["source_receipts"]:
        receipt["identity_ids"] = generic_ids
    for item in payload["evidence"]:
        item["identity_ids"] = generic_ids

    decision = preflight_project(payload)
    results = {gate.id: gate for gate in decision.gates}
    assert decision.disposition is Disposition.NO_RELEASE
    for gate_id in ("identity_lock", "target_genotype_sequence", "guide_specificity"):
        assert results[gate_id].disposition is Disposition.HOLD
        assert "experimental-material" in results[gate_id].rationale
    assert decision.claim_ceiling is ClaimLevel.DESCRIPTIVE
    assert decision.claims[0].disposition is Disposition.HOLD


def test_individually_grounded_gates_cannot_switch_materials_across_project() -> None:
    payload = complete_project(StudyKind.SUSCEPTIBILITY_KNOCKOUT).model_dump(mode="json")
    add_grounded_causal_claim(payload)
    payload["identities"] = [
        identity for identity in payload["identities"] if identity["id"] != "material"
    ]
    for suffix in ("a", "b", "c"):
        payload["identities"].append(
            {
                "id": f"material-{suffix}",
                "kind": "germplasm",
                "label": f"Synthetic experimental material {suffix.upper()}",
                "accession": f"SYNTHETIC:MATERIAL-{suffix.upper()}",
            }
        )
        payload["identity_edges"].extend(
            [
                {
                    "source_id": f"material-{suffix}",
                    "target_id": "reference",
                    "relation": "sequenced_as",
                },
                {
                    "source_id": f"material-{suffix}",
                    "target_id": "target",
                    "relation": "carries",
                },
            ]
        )
    payload["identity_edges"] = [
        edge
        for edge in payload["identity_edges"]
        if edge["source_id"] != "material" and edge["target_id"] != "material"
    ]

    gate_material = {
        "identity_lock": "material-a",
        "target_genotype_sequence": "material-b",
        "gene_family_resolution": "material-c",
        "guide_specificity": "material-a",
        "causal_design": "material-b",
        "phenotype_design": "material-c",
    }
    for item in payload["evidence"]:
        gate_id = item["gate_ids"][0] if item["gate_ids"] else None
        material_id = gate_material.get(gate_id, "material-a")
        item["identity_ids"] = [
            material_id if identity_id == "material" else identity_id
            for identity_id in item["identity_ids"]
        ]
        for receipt_id in item["receipt_ids"]:
            receipt = next(
                receipt for receipt in payload["source_receipts"] if receipt["id"] == receipt_id
            )
            receipt["identity_ids"] = [
                material_id if identity_id == "material" else identity_id
                for identity_id in receipt["identity_ids"]
            ]

    decision = preflight_project(payload)
    coherence_gates = {gate.id: gate for gate in decision.gates if gate.id in gate_material}
    assert decision.disposition is Disposition.NO_RELEASE
    assert all(gate.disposition is Disposition.HOLD for gate in coherence_gates.values())
    assert all(
        "Cross-gate identity coherence failed" in gate.rationale
        for gate in coherence_gates.values()
    )
    assert decision.claim_ceiling is ClaimLevel.DESCRIPTIVE
    assert decision.claims[0].disposition is Disposition.HOLD


def test_individually_grounded_gates_cannot_switch_target_loci() -> None:
    payload = complete_project(StudyKind.SUSCEPTIBILITY_KNOCKOUT).model_dump(mode="json")
    payload["identities"] = [
        identity for identity in payload["identities"] if identity["id"] not in {"target", "guide"}
    ]
    payload["identity_edges"] = [
        edge
        for edge in payload["identity_edges"]
        if not {edge["source_id"], edge["target_id"]}.intersection({"target", "guide"})
    ]
    for suffix in ("a", "b"):
        payload["identities"].extend(
            [
                {
                    "id": f"target-{suffix}",
                    "kind": "gene",
                    "label": f"Synthetic target locus {suffix.upper()}",
                    "accession": f"SYNTHETIC:TARGET-{suffix.upper()}",
                },
                {
                    "id": f"guide-{suffix}",
                    "kind": "guide",
                    "label": f"Synthetic guide {suffix.upper()}",
                    "accession": f"SYNTHETIC:GUIDE-{suffix.upper()}",
                },
            ]
        )
        payload["identity_edges"].extend(
            [
                {
                    "source_id": "reference",
                    "target_id": f"target-{suffix}",
                    "relation": "contains",
                },
                {
                    "source_id": "material",
                    "target_id": f"target-{suffix}",
                    "relation": "carries",
                },
                {
                    "source_id": f"target-{suffix}",
                    "target_id": f"guide-{suffix}",
                    "relation": "targeted_by",
                },
            ]
        )
    target_by_gate = {
        "identity_lock": "a",
        "target_genotype_sequence": "b",
        "gene_family_resolution": "a",
        "guide_specificity": "b",
        "causal_design": "a",
        "phenotype_design": "b",
    }
    for item in payload["evidence"]:
        gate_id = item["gate_ids"][0] if item["gate_ids"] else None
        suffix = target_by_gate.get(gate_id, "a")
        replacements = {"target": f"target-{suffix}", "guide": f"guide-{suffix}"}
        item["identity_ids"] = [
            replacements.get(identity_id, identity_id)
            for identity_id in item["identity_ids"]
            if identity_id != "haplotype"
        ]
        receipt = next(
            receipt
            for receipt in payload["source_receipts"]
            if receipt["id"] == item["receipt_ids"][0]
        )
        receipt["identity_ids"] = list(item["identity_ids"])

    decision = preflight_project(payload)
    coherence_gates = [gate for gate in decision.gates if gate.id in target_by_gate]
    assert decision.disposition is Disposition.NO_RELEASE
    assert all(gate.disposition is Disposition.HOLD for gate in coherence_gates)
    assert all("no anchored target locus" in gate.rationale for gate in coherence_gates)


def test_dominant_resistance_readiness_boundaries_are_required() -> None:
    payload = complete_project(StudyKind.DOMINANT_RESISTANCE).model_dump(mode="json")
    omitted = {
        "authenticated_material",
        "authenticated_pathogen_isolate",
        "transformation_readiness",
    }
    removed_evidence = {
        evidence_id
        for gate in payload["gates"]
        if gate["id"] in omitted
        for evidence_id in gate["evidence_ids"]
    }
    removed_receipts = {
        receipt_id
        for item in payload["evidence"]
        if item["id"] in removed_evidence
        for receipt_id in item["receipt_ids"]
    }
    payload["gates"] = [gate for gate in payload["gates"] if gate["id"] not in omitted]
    payload["evidence"] = [
        item for item in payload["evidence"] if item["id"] not in removed_evidence
    ]
    payload["source_receipts"] = [
        receipt for receipt in payload["source_receipts"] if receipt["id"] not in removed_receipts
    ]

    decision = preflight_project(payload)
    assert decision.disposition is Disposition.HOLD
    assert {gate.id for gate in decision.gates if gate.required and not gate.declared} == omitted


def test_stop_precedes_no_release() -> None:
    payload = {
        "project": {
            "id": "stop-before-release",
            "title": "STOP precedence",
            "species": "Example plant",
            "study_kind": "susceptibility_knockout",
        },
        "identities": [{"id": "dataset", "kind": "dataset", "label": "Dataset"}],
        "gates": [
            {
                "id": "fatal-safety-blocker",
                "disposition": "STOP",
                "rationale": "A declared fatal blocker is unresolved.",
            }
        ],
    }
    decision = preflight_project(ProjectSpec.model_validate(payload))
    assert decision.disposition is Disposition.STOP
    assert any("fatal-safety-blocker" in reason for reason in decision.rationale)


def test_no_release_precedes_ordinary_hold() -> None:
    payload = {
        "project": {
            "id": "release-blocked",
            "title": "Release gate precedence",
            "species": "Example plant",
            "study_kind": "susceptibility_knockout",
        },
        "identities": [{"id": "dataset", "kind": "dataset", "label": "Dataset"}],
        "gates": [
            {
                "id": "custom-review",
                "disposition": "HOLD",
                "rationale": "An ordinary review remains open.",
            }
        ],
        "public_release": PUBLIC_RELEASE,
    }
    decision = preflight_project(ProjectSpec.model_validate(payload))
    assert decision.disposition is Disposition.NO_RELEASE
    assert {gate.id for gate in decision.gates if gate.release_gate} == {
        "target_genotype_sequence",
        "gene_family_resolution",
        "guide_specificity",
    }


def test_unresolved_fatal_contradiction_forces_stop() -> None:
    payload = complete_project().model_dump(mode="json")
    payload["contradictions"] = [
        {
            "id": "identity-conflict",
            "statement": "Two public records identify different target objects.",
            "severity": "fatal",
            "resolved": False,
        }
    ]
    decision = preflight_project(ProjectSpec.model_validate(payload))
    assert decision.disposition is Disposition.STOP
    assert decision.unresolved_contradictions == ["identity-conflict"]
