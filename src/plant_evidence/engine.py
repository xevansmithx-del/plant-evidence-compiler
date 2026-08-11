"""Deterministic fail-closed decision engine."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Any

from .io import ProjectLoadError, canonical_project_sha256, coerce_project
from .models import (
    ClaimLevel,
    ClaimResult,
    ContradictionSeverity,
    Decision,
    Disposition,
    EvidenceKind,
    GateAssessment,
    GateResult,
    IdentityKind,
    ProjectSpec,
    StudyKind,
    VerificationStatus,
)


@dataclass(frozen=True)
class IdentityRole:
    name: str
    kinds: frozenset[IdentityKind]


@dataclass(frozen=True)
class IdentityLink:
    left_role: str
    right_role: str
    relations: frozenset[str]


@dataclass(frozen=True)
class IdentityProfile:
    """Declarative identity roles and semantic links needed by a gate."""

    label: str
    roles: tuple[IdentityRole, ...]
    links: tuple[IdentityLink, ...]


@dataclass(frozen=True)
class GateRule:
    id: str
    evidence_kinds: frozenset[EvidenceKind]
    release_gate: bool = False
    require_identity_edge: bool = False
    require_checksum_receipt: bool = False
    require_license_receipt: bool = False
    identity_profile: IdentityProfile | None = None


MATERIAL_KINDS = frozenset({IdentityKind.GERMPLASM, IdentityKind.CULTIVAR, IdentityKind.SAMPLE})
REFERENCE_KINDS = frozenset({IdentityKind.ASSEMBLY, IdentityKind.REFERENCE})
LOCUS_KINDS = frozenset({IdentityKind.GENE, IdentityKind.HAPLOTYPE})
FAMILY_LOCUS_KINDS = frozenset(
    {IdentityKind.GENE, IdentityKind.GENE_FAMILY, IdentityKind.HAPLOTYPE}
)
GUIDE_KINDS = frozenset({IdentityKind.GUIDE})
HAPLOTYPE_KINDS = frozenset({IdentityKind.HAPLOTYPE})
PATHOGEN_KINDS = frozenset({IdentityKind.PATHOGEN, IdentityKind.ISOLATE})
DELIVERY_KINDS = frozenset({IdentityKind.ASSAY, IdentityKind.CONSTRUCT, IdentityKind.EVENT})

MATERIAL_REFERENCE_RELATIONS = frozenset(
    {
        "authenticated_by",
        "derived_from",
        "has_assembly",
        "has_reference",
        "represented_by",
        "sequenced_as",
        "source_of",
    }
)
REFERENCE_TARGET_RELATIONS = frozenset(
    {"annotates", "contains", "has_target", "includes", "resolves"}
)
TARGET_GUIDE_RELATIONS = frozenset({"designed_for", "targets", "targeted_by"})
MATERIAL_TARGET_RELATIONS = frozenset({"carries", "contains", "harbors", "has_haplotype"})
MATERIAL_PATHOGEN_RELATIONS = frozenset({"challenged_with", "inoculated_with", "tested_with"})
MATERIAL_DELIVERY_RELATIONS = frozenset(
    {"delivery_tested_with", "transformed_by", "uses_assay", "validated_with"}
)


def _material_reference_target_profile(
    label: str,
    target_kinds: frozenset[IdentityKind],
) -> IdentityProfile:
    return IdentityProfile(
        label=label,
        roles=(
            IdentityRole("experimental material", MATERIAL_KINDS),
            IdentityRole("assembly or reference", REFERENCE_KINDS),
            IdentityRole("target locus", target_kinds),
        ),
        links=(
            IdentityLink(
                "experimental material", "assembly or reference", MATERIAL_REFERENCE_RELATIONS
            ),
            IdentityLink("assembly or reference", "target locus", REFERENCE_TARGET_RELATIONS),
        ),
    )


EDIT_LOCUS_PROFILE = _material_reference_target_profile(
    "coherent experimental-material to reference to target-locus identity chain",
    LOCUS_KINDS,
)
FAMILY_LOCUS_PROFILE = _material_reference_target_profile(
    "coherent experimental-material to reference to resolved-family identity chain",
    FAMILY_LOCUS_KINDS,
)
DONOR_HAPLOTYPE_PROFILE = _material_reference_target_profile(
    "coherent donor-material to reference to haplotype identity chain",
    HAPLOTYPE_KINDS,
)
GUIDE_SPECIFICITY_PROFILE = IdentityProfile(
    label="coherent experimental-material to reference to target-locus to guide identity chain",
    roles=EDIT_LOCUS_PROFILE.roles + (IdentityRole("guide", GUIDE_KINDS),),
    links=EDIT_LOCUS_PROFILE.links
    + (IdentityLink("target locus", "guide", TARGET_GUIDE_RELATIONS),),
)
MATERIAL_TARGET_PROFILE = IdentityProfile(
    label="coherent experimental-material to target-locus identity link",
    roles=(
        IdentityRole("experimental material", MATERIAL_KINDS),
        IdentityRole("target locus", LOCUS_KINDS),
    ),
    links=(IdentityLink("experimental material", "target locus", MATERIAL_TARGET_RELATIONS),),
)
MATERIAL_PATHOGEN_PROFILE = IdentityProfile(
    label="coherent experimental-material to authenticated-pathogen identity link",
    roles=(
        IdentityRole("experimental material", MATERIAL_KINDS),
        IdentityRole("authenticated pathogen", PATHOGEN_KINDS),
    ),
    links=(
        IdentityLink(
            "experimental material", "authenticated pathogen", MATERIAL_PATHOGEN_RELATIONS
        ),
    ),
)
TRANSFORMATION_READINESS_PROFILE = IdentityProfile(
    label="coherent experimental-material, target-locus, and delivery-validation identity chain",
    roles=MATERIAL_TARGET_PROFILE.roles + (IdentityRole("delivery validation", DELIVERY_KINDS),),
    links=MATERIAL_TARGET_PROFILE.links
    + (IdentityLink("experimental material", "delivery validation", MATERIAL_DELIVERY_RELATIONS),),
)


IDENTITY_EVIDENCE = frozenset(
    {EvidenceKind.IDENTITY, EvidenceKind.SEQUENCE, EvidenceKind.PROVENANCE, EvidenceKind.METADATA}
)
PROVENANCE_EVIDENCE = frozenset({EvidenceKind.PROVENANCE, EvidenceKind.METADATA})
DESIGN_EVIDENCE = frozenset(
    {EvidenceKind.PROVENANCE, EvidenceKind.METADATA, EvidenceKind.FUNCTIONAL}
)
COMPARATIVE_EVIDENCE = frozenset(
    {EvidenceKind.SEQUENCE, EvidenceKind.SIMILARITY, EvidenceKind.COMPARATIVE}
)


COMMON_GATES = (
    GateRule("identity_lock", IDENTITY_EVIDENCE, require_identity_edge=True),
    GateRule("input_provenance", PROVENANCE_EVIDENCE),
    GateRule("reproducibility", PROVENANCE_EVIDENCE, require_checksum_receipt=True),
    GateRule(
        "contradiction_review",
        frozenset({EvidenceKind.PROVENANCE, EvidenceKind.METADATA, EvidenceKind.LITERATURE}),
    ),
)

STUDY_GATES: dict[StudyKind, tuple[GateRule, ...]] = {
    StudyKind.SUSCEPTIBILITY_KNOCKOUT: (
        GateRule(
            "target_genotype_sequence",
            frozenset({EvidenceKind.SEQUENCE}),
            True,
            require_identity_edge=True,
            require_checksum_receipt=True,
            identity_profile=EDIT_LOCUS_PROFILE,
        ),
        GateRule(
            "gene_family_resolution",
            COMPARATIVE_EVIDENCE,
            True,
            identity_profile=FAMILY_LOCUS_PROFILE,
        ),
        GateRule(
            "guide_specificity",
            frozenset({EvidenceKind.SEQUENCE, EvidenceKind.COMPARATIVE}),
            True,
            require_checksum_receipt=True,
            identity_profile=GUIDE_SPECIFICITY_PROFILE,
        ),
        GateRule("causal_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
        GateRule("phenotype_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
    ),
    StudyKind.DOMINANT_RESISTANCE: (
        GateRule("candidate_identity", IDENTITY_EVIDENCE, identity_profile=EDIT_LOCUS_PROFILE),
        GateRule(
            "donor_haplotype",
            frozenset({EvidenceKind.SEQUENCE}),
            require_identity_edge=True,
            require_checksum_receipt=True,
            identity_profile=DONOR_HAPLOTYPE_PROFILE,
        ),
        GateRule("necessity_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
        GateRule("sufficiency_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
        GateRule("rescue_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
        GateRule("recognition_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
        GateRule("phenotype_design", DESIGN_EVIDENCE, identity_profile=MATERIAL_TARGET_PROFILE),
        GateRule(
            "authenticated_material",
            IDENTITY_EVIDENCE,
            identity_profile=EDIT_LOCUS_PROFILE,
        ),
        GateRule(
            "authenticated_pathogen_isolate",
            IDENTITY_EVIDENCE,
            identity_profile=MATERIAL_PATHOGEN_PROFILE,
        ),
        GateRule(
            "transformation_readiness",
            DESIGN_EVIDENCE,
            identity_profile=TRANSFORMATION_READINESS_PROFILE,
        ),
    ),
    StudyKind.ANNOTATION_ROBUSTNESS: (
        GateRule("assembly_set", IDENTITY_EVIDENCE),
        GateRule("annotation_comparability", COMPARATIVE_EVIDENCE),
        GateRule("denominator_definition", PROVENANCE_EVIDENCE),
        GateRule("null_preservation", PROVENANCE_EVIDENCE),
    ),
    StudyKind.PROVENANCE_AUDIT: (
        GateRule("artifact_manifest", PROVENANCE_EVIDENCE, require_checksum_receipt=True),
        GateRule("rights_and_licenses", PROVENANCE_EVIDENCE, require_license_receipt=True),
    ),
    StudyKind.COMPARATIVE_GENOMICS: (
        GateRule("assembly_set", IDENTITY_EVIDENCE),
        GateRule("orthology_strategy", COMPARATIVE_EVIDENCE),
        GateRule("synteny_or_phylogeny", COMPARATIVE_EVIDENCE),
        GateRule("denominator_definition", PROVENANCE_EVIDENCE),
        GateRule("null_preservation", PROVENANCE_EVIDENCE),
    ),
}


CLAIM_ORDER = {
    ClaimLevel.DESCRIPTIVE: 0,
    ClaimLevel.SIMILARITY: 1,
    ClaimLevel.ASSOCIATION: 2,
    ClaimLevel.FUNCTIONAL: 3,
    ClaimLevel.CAUSAL: 4,
}

EVIDENCE_CEILING = {
    EvidenceKind.IDENTITY: ClaimLevel.DESCRIPTIVE,
    EvidenceKind.SEQUENCE: ClaimLevel.DESCRIPTIVE,
    EvidenceKind.PROVENANCE: ClaimLevel.DESCRIPTIVE,
    EvidenceKind.METADATA: ClaimLevel.DESCRIPTIVE,
    EvidenceKind.SIMILARITY: ClaimLevel.SIMILARITY,
    EvidenceKind.LITERATURE: ClaimLevel.SIMILARITY,
    EvidenceKind.COMPARATIVE: ClaimLevel.ASSOCIATION,
    EvidenceKind.OBSERVATIONAL: ClaimLevel.ASSOCIATION,
    EvidenceKind.FUNCTIONAL: ClaimLevel.FUNCTIONAL,
    EvidenceKind.CAUSAL_EXPERIMENT: ClaimLevel.CAUSAL,
}


def required_gate_rules(study_kind: StudyKind) -> tuple[GateRule, ...]:
    """Return ordered gate rules for a study archetype."""

    identity_profile = {
        StudyKind.SUSCEPTIBILITY_KNOCKOUT: EDIT_LOCUS_PROFILE,
        StudyKind.DOMINANT_RESISTANCE: EDIT_LOCUS_PROFILE,
    }.get(study_kind)
    common_gates = (
        GateRule(
            "identity_lock",
            IDENTITY_EVIDENCE,
            require_identity_edge=True,
            identity_profile=identity_profile,
        ),
        *COMMON_GATES[1:],
    )
    return common_gates + STUDY_GATES[study_kind]


def preflight_project(spec_or_path: ProjectSpec | dict[str, Any] | str | Path) -> Decision:
    """Evaluate a project without executing biological analyses.

    Invalid input is returned as an explicit ``INVALID`` decision.  All other
    uncertainty fails closed to ``HOLD`` or, for editing-release gates,
    ``NO_RELEASE``.
    """

    try:
        project = coerce_project(spec_or_path)
    except ProjectLoadError as exc:
        return Decision(
            project_id="invalid",
            study_kind=None,
            disposition=Disposition.INVALID,
            claim_ceiling=ClaimLevel.DESCRIPTIVE,
            rationale=[str(exc)],
        )

    gate_results = _evaluate_gates(project)
    ceiling = _project_claim_ceiling(project, gate_results)
    claim_results = _evaluate_claims(project, ceiling, gate_results)
    unresolved = sorted(item.id for item in project.contradictions if not item.resolved)
    disposition, reasons = _decide(project, gate_results, claim_results)
    return Decision(
        project_id=project.project.id,
        study_kind=project.project.study_kind,
        disposition=disposition,
        claim_ceiling=ceiling,
        rationale=reasons,
        gates=gate_results,
        claims=claim_results,
        unresolved_contradictions=unresolved,
        input_sha256=canonical_project_sha256(project),
    )


def _evaluate_gates(project: ProjectSpec) -> list[GateResult]:
    declared = {gate.id: gate for gate in project.gates}
    evidence = {item.id: item for item in project.evidence}
    required_rules = required_gate_rules(project.project.study_kind)
    results: list[GateResult] = []

    for rule in required_rules:
        assessment = declared.get(rule.id)
        if assessment is None:
            results.append(
                GateResult(
                    id=rule.id,
                    disposition=(Disposition.NO_RELEASE if rule.release_gate else Disposition.HOLD),
                    rationale="Required gate was not assessed; fail-closed result.",
                    required=True,
                    release_gate=rule.release_gate,
                    declared=False,
                )
            )
            continue
        results.append(_ground_gate(project, assessment, rule, evidence, required=True))

    required_ids = {rule.id for rule in required_rules}
    for gate in sorted(project.gates, key=lambda item: item.id):
        if gate.id in required_ids:
            continue
        custom_rule = GateRule(gate.id, frozenset(EvidenceKind))
        results.append(_ground_gate(project, gate, custom_rule, evidence, required=False))
    return _enforce_cross_gate_identity_coherence(
        project,
        required_rules,
        results,
        declared,
        evidence,
    )


def _enforce_cross_gate_identity_coherence(
    project: ProjectSpec,
    required_rules: tuple[GateRule, ...],
    results: list[GateResult],
    declared: dict[str, GateAssessment],
    evidence: dict[str, Any],
) -> list[GateResult]:
    """Prevent individually valid edit gates from silently switching materials or targets."""

    result_by_id = {result.id: result for result in results}
    candidates: list[tuple[GateRule, GateResult, set[str], set[str] | None]] = []
    for rule in required_rules:
        profile = rule.identity_profile
        result = result_by_id[rule.id]
        if (
            profile is None
            or result.disposition is not Disposition.PASS
            or not any(role.name == "experimental material" for role in profile.roles)
        ):
            continue
        assessment = declared[rule.id]
        grounded = [
            evidence[evidence_id]
            for evidence_id in assessment.evidence_ids
            if evidence[evidence_id].kind in rule.evidence_kinds
            and not _gate_evidence_issues(project, rule.id, evidence[evidence_id], rule)
        ]
        assignments = [
            assignment
            for item in grounded
            for assignment in _anchored_identity_profile_assignments(
                project, item.identity_ids, profile
            )
        ]
        materials = {assignment["experimental material"].id for assignment in assignments}
        target_role = next(
            (role for role in profile.roles if role.name == "target locus"),
            None,
        )
        targets = (
            {assignment["target locus"].id for assignment in assignments} if target_role else None
        )
        candidates.append((rule, result, materials, targets))

    if len(candidates) < 2:
        return results

    common_materials = set.intersection(*(materials for _, _, materials, _ in candidates))
    target_candidates = [entry for entry in candidates if entry[3] is not None]
    common_targets = (
        set.intersection(
            *(targets for _, _, _, targets in target_candidates if targets is not None)
        )
        if len(target_candidates) >= 2
        else {"not-applicable"}
    )
    downgrade_ids: set[str] = set()
    defects: list[str] = []
    if not common_materials:
        downgrade_ids.update(rule.id for rule, _, _, _ in candidates)
        defects.append("no anchored experimental material is shared across required PASS gates")
    if not common_targets:
        downgrade_ids.update(rule.id for rule, _, _, _ in target_candidates)
        defects.append("no anchored target locus is shared across relevant required PASS gates")
    if not downgrade_ids:
        return results

    prefix = "Cross-gate identity coherence failed: " + "; ".join(defects) + ". "
    return [
        result.model_copy(
            update={
                "disposition": Disposition.HOLD,
                "rationale": prefix + result.rationale,
            }
        )
        if result.id in downgrade_ids
        else result
        for result in results
    ]


def _ground_gate(
    project: ProjectSpec,
    gate: GateAssessment,
    rule: GateRule,
    evidence: dict[str, Any],
    *,
    required: bool,
) -> GateResult:
    disposition = gate.disposition
    rationale = gate.rationale
    if disposition is Disposition.PASS:
        linked = [evidence[item_id] for item_id in gate.evidence_ids]
        if not linked:
            disposition = Disposition.HOLD
            rationale = "PASS was not evidence-linked; downgraded to HOLD. " + rationale
        elif not any(item.kind in rule.evidence_kinds for item in linked):
            accepted = ", ".join(sorted(item.value for item in rule.evidence_kinds))
            disposition = Disposition.HOLD
            rationale = (
                f"PASS lacked gate-appropriate evidence ({accepted}); downgraded to HOLD. "
                + rationale
            )
        else:
            candidates = [item for item in linked if item.kind in rule.evidence_kinds]
            grounded = [
                item
                for item in candidates
                if not _gate_evidence_issues(project, gate.id, item, rule)
            ]
            if not grounded:
                issues = sorted(
                    {
                        issue
                        for item in candidates
                        for issue in _gate_evidence_issues(project, gate.id, item, rule)
                    }
                )
                disposition = Disposition.HOLD
                rationale = (
                    "PASS evidence was not structurally verified; downgraded to HOLD "
                    f"({'; '.join(issues)}). " + rationale
                )
        if gate.id == "contradiction_review" and any(
            not item.resolved
            and item.severity in {ContradictionSeverity.MAJOR, ContradictionSeverity.FATAL}
            for item in project.contradictions
        ):
            disposition = Disposition.HOLD
            rationale = (
                "Unresolved major or fatal contradictions prevent contradiction_review PASS. "
                + rationale
            )
    return GateResult(
        id=gate.id,
        disposition=disposition,
        rationale=rationale,
        required=required,
        release_gate=rule.release_gate,
        evidence_ids=sorted(gate.evidence_ids),
        declared=True,
    )


def _gate_evidence_issues(
    project: ProjectSpec,
    gate_id: str,
    item: Any,
    rule: GateRule,
) -> list[str]:
    """Return structural defects that prevent an evidence item grounding a PASS."""

    issues: list[str] = []
    receipts = {receipt.id: receipt for receipt in project.source_receipts}
    identities = {identity.id: identity for identity in project.identities}
    if item.verification is not VerificationStatus.VERIFIED:
        issues.append("evidence is not verified")
    if not item.method:
        issues.append("evidence has no method")
    if gate_id not in item.gate_ids:
        issues.append("evidence lacks reciprocal gate link")
    if not item.identity_ids:
        issues.append("evidence has no identity links")

    linked_identities = [identities[item_id] for item_id in item.identity_ids]
    if linked_identities and not any(
        _identity_is_anchored(identity) for identity in linked_identities
    ):
        issues.append("linked identities have no accession, checksum, or URI anchor")

    linked_receipts = [receipts[receipt_id] for receipt_id in item.receipt_ids]
    qualifying_receipts = [
        receipt
        for receipt in linked_receipts
        if receipt.verified and set(receipt.identity_ids).intersection(item.identity_ids)
    ]
    if not linked_receipts:
        issues.append("evidence has no source receipt")
    elif not qualifying_receipts:
        issues.append("no verified receipt shares an evidence identity")

    if rule.require_identity_edge:
        identity_ids = set(item.identity_ids)
        if len(identity_ids) < 2 or not any(
            edge.source_id in identity_ids and edge.target_id in identity_ids
            for edge in project.identity_edges
        ):
            issues.append("gate requires an explicit identity edge")
        elif any(not _identity_is_anchored(identities[item_id]) for item_id in identity_ids):
            issues.append("identity-lock participants must each have a stable anchor")
    if rule.identity_profile is not None:
        issues.extend(_identity_profile_issues(project, item.identity_ids, rule.identity_profile))
    if rule.require_checksum_receipt and not (
        item.checksum_sha256 or any(receipt.checksum_sha256 for receipt in qualifying_receipts)
    ):
        issues.append("gate requires a checksum receipt")
    if rule.require_license_receipt and not any(receipt.license for receipt in qualifying_receipts):
        issues.append("gate requires a verified rights receipt with a license")
    return issues


def _identity_is_anchored(identity: Any) -> bool:
    return bool(identity.accession or identity.checksum_sha256 or identity.uri)


def _identity_profile_issues(
    project: ProjectSpec,
    evidence_identity_ids: list[str],
    profile: IdentityProfile,
) -> list[str]:
    """Require one anchored, semantically linked identity for every profile role."""

    identities = {identity.id: identity for identity in project.identities}
    linked = [identities[identity_id] for identity_id in evidence_identity_ids]
    candidates: dict[str, list[Any]] = {
        role.name: [identity for identity in linked if identity.kind in role.kinds]
        for role in profile.roles
    }
    missing = [name for name, values in candidates.items() if not values]
    if missing:
        return [f"gate requires {profile.label}; missing identity role(s): {', '.join(missing)}"]

    role_names = [role.name for role in profile.roles]
    has_unanchored_coherent_chain = False
    for selected in product(*(candidates[name] for name in role_names)):
        by_role = dict(zip(role_names, selected, strict=True))
        if not all(
            _has_semantic_identity_edge(
                project,
                by_role[link.left_role].id,
                by_role[link.right_role].id,
                link.relations,
            )
            for link in profile.links
        ):
            continue
        if all(_identity_is_anchored(identity) for identity in selected):
            return []
        has_unanchored_coherent_chain = True

    if has_unanchored_coherent_chain:
        return [f"gate requires stable anchors for every participant in {profile.label}"]
    return [f"gate requires {profile.label} using gate-appropriate identity relations"]


def _anchored_identity_profile_assignments(
    project: ProjectSpec,
    evidence_identity_ids: list[str],
    profile: IdentityProfile,
) -> list[dict[str, Any]]:
    """Return role assignments that form a fully anchored, semantically coherent chain."""

    identities = {identity.id: identity for identity in project.identities}
    linked = [identities[identity_id] for identity_id in evidence_identity_ids]
    candidates = {
        role.name: [identity for identity in linked if identity.kind in role.kinds]
        for role in profile.roles
    }
    if any(not values for values in candidates.values()):
        return []
    role_names = [role.name for role in profile.roles]
    assignments: list[dict[str, Any]] = []
    for selected in product(*(candidates[name] for name in role_names)):
        by_role = dict(zip(role_names, selected, strict=True))
        if all(_identity_is_anchored(identity) for identity in selected) and all(
            _has_semantic_identity_edge(
                project,
                by_role[link.left_role].id,
                by_role[link.right_role].id,
                link.relations,
            )
            for link in profile.links
        ):
            assignments.append(by_role)
    return assignments


def _has_semantic_identity_edge(
    project: ProjectSpec,
    left_id: str,
    right_id: str,
    allowed_relations: frozenset[str],
) -> bool:
    return any(
        {edge.source_id, edge.target_id} == {left_id, right_id}
        and edge.relation in allowed_relations
        for edge in project.identity_edges
    )


def _claim_evidence_is_grounded(project: ProjectSpec, claim_id: str, item: Any) -> bool:
    receipts = {receipt.id: receipt for receipt in project.source_receipts}
    identities = {identity.id: identity for identity in project.identities}
    if (
        item.verification is not VerificationStatus.VERIFIED
        or not item.method
        or claim_id not in item.claim_ids
        or not item.identity_ids
        or not any(_identity_is_anchored(identities[item_id]) for item_id in item.identity_ids)
    ):
        return False
    return any(
        receipts[receipt_id].verified
        and set(receipts[receipt_id].identity_ids).intersection(item.identity_ids)
        for receipt_id in item.receipt_ids
    )


def _project_claim_ceiling(project: ProjectSpec, gates: list[GateResult]) -> ClaimLevel:
    grounded_evidence = [
        item
        for item in project.evidence
        if any(_claim_evidence_is_grounded(project, claim.id, item) for claim in project.claims)
    ]
    evidence_ceiling = _max_level(
        [EVIDENCE_CEILING[item.kind] for item in grounded_evidence],
        default=ClaimLevel.DESCRIPTIVE,
    )
    if project.claim_ceiling is None:
        declared_ceiling = evidence_ceiling
    else:
        declared = project.claim_ceiling.level
        linked = [
            item for item in grounded_evidence if item.id in project.claim_ceiling.evidence_ids
        ]
        if linked:
            linked_ceiling = _max_level([EVIDENCE_CEILING[item.kind] for item in linked])
            evidence_ceiling = _min_level(evidence_ceiling, linked_ceiling)
        declared_ceiling = _min_level(declared, evidence_ceiling)

    if any(gate.required and gate.disposition is not Disposition.PASS for gate in gates):
        return _min_level(declared_ceiling, ClaimLevel.DESCRIPTIVE)
    return declared_ceiling


def _evaluate_claims(
    project: ProjectSpec,
    project_ceiling: ClaimLevel,
    gates: list[GateResult],
) -> list[ClaimResult]:
    evidence = {item.id: item for item in project.evidence}
    results: list[ClaimResult] = []
    required_gate_blockers = sorted(
        gate.id for gate in gates if gate.required and gate.disposition is not Disposition.PASS
    )
    for claim in sorted(project.claims, key=lambda item: item.id):
        linked_items = [
            evidence[item_id]
            for item_id in claim.evidence_ids
            if _claim_evidence_is_grounded(project, claim.id, evidence[item_id])
        ]
        linked_levels = [EVIDENCE_CEILING[item.kind] for item in linked_items]
        linked_ceiling = _max_level(linked_levels, default=ClaimLevel.DESCRIPTIVE)
        supported = _min_level(project_ceiling, linked_ceiling)
        if required_gate_blockers and claim.requested_level is not ClaimLevel.DESCRIPTIVE:
            disposition = Disposition.HOLD
            rationale = (
                "Required gates are unresolved or failed "
                f"({', '.join(required_gate_blockers)}); claim support is capped at descriptive."
            )
        elif CLAIM_ORDER[claim.requested_level] <= CLAIM_ORDER[supported]:
            disposition = Disposition.PASS
            rationale = (
                f"Requested {claim.requested_level.value} claim is within the evidence ceiling."
            )
        else:
            disposition = Disposition.HOLD
            rationale = (
                f"Requested {claim.requested_level.value} claim exceeds the "
                f"{supported.value} evidence ceiling. Similarity does not establish "
                "function or causality."
            )
        results.append(
            ClaimResult(
                id=claim.id,
                requested_level=claim.requested_level,
                supported_ceiling=supported,
                disposition=disposition,
                rationale=rationale,
                evidence_ids=sorted(claim.evidence_ids),
            )
        )
    return results


def _decide(
    project: ProjectSpec,
    gates: list[GateResult],
    claims: list[ClaimResult],
) -> tuple[Disposition, list[str]]:
    unresolved = [item for item in project.contradictions if not item.resolved]
    invalid_gates = [item.id for item in gates if item.disposition is Disposition.INVALID]
    stop_gates = [item.id for item in gates if item.disposition is Disposition.STOP]
    fatal = [item.id for item in unresolved if item.severity is ContradictionSeverity.FATAL]
    no_release_gates = [item.id for item in gates if item.disposition is Disposition.NO_RELEASE]
    release_blockers = [
        item.id for item in gates if item.release_gate and item.disposition is not Disposition.PASS
    ]
    hold_gates = [item.id for item in gates if item.disposition is Disposition.HOLD]
    held_claims = [item.id for item in claims if item.disposition is not Disposition.PASS]
    major = [item.id for item in unresolved if item.severity is ContradictionSeverity.MAJOR]

    if invalid_gates:
        return Disposition.INVALID, [_id_reason("Invalid gate assessments", invalid_gates)]
    if stop_gates or fatal:
        reasons = []
        if stop_gates:
            reasons.append(_id_reason("STOP gates", stop_gates))
        if fatal:
            reasons.append(_id_reason("Unresolved fatal contradictions", fatal))
        return Disposition.STOP, reasons
    if (
        project.public_release.data_classification != "public"
        or project.public_release.contains_unpublished_sequences
        or project.public_release.contains_personal_data
        or project.public_release.contains_secrets
        or any(not claim.public for claim in project.claims)
    ):
        return Disposition.NO_RELEASE, [
            "Project data and claims are non-public by default; explicit safe public-release "
            "assertions are required."
        ]
    if no_release_gates or release_blockers:
        blockers = sorted(set(no_release_gates + release_blockers))
        reasons = [_id_reason("Release is prohibited until these gates PASS", blockers)]
        if hold_gates:
            reasons.append(_id_reason("Additional HOLD gates", hold_gates))
        if held_claims:
            reasons.append(_id_reason("Claims above their evidence ceiling", held_claims))
        return Disposition.NO_RELEASE, reasons
    if hold_gates or held_claims or major:
        reasons = []
        if hold_gates:
            reasons.append(_id_reason("HOLD gates", hold_gates))
        if held_claims:
            reasons.append(_id_reason("Claims above their evidence ceiling", held_claims))
        if major:
            reasons.append(_id_reason("Unresolved major contradictions", major))
        return Disposition.HOLD, reasons
    return Disposition.PASS, [
        "All required and declared gates PASS; requested claims remain within ceiling."
    ]


def _id_reason(label: str, ids: list[str]) -> str:
    return f"{label}: {', '.join(sorted(ids))}."


def _max_level(
    levels: list[ClaimLevel],
    *,
    default: ClaimLevel = ClaimLevel.DESCRIPTIVE,
) -> ClaimLevel:
    return max(levels, key=CLAIM_ORDER.__getitem__) if levels else default


def _min_level(left: ClaimLevel, right: ClaimLevel) -> ClaimLevel:
    return left if CLAIM_ORDER[left] <= CLAIM_ORDER[right] else right
