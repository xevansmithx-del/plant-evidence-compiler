"""Strict, public-safe data models for Plant Evidence Compiler.

The input document is deliberately small and declarative.  It records what is
known, which decision gates have actually been satisfied, and which claims are
requested.  It never treats a similarity result as functional or causal
evidence.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Identifier = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[a-z][a-z0-9_.-]{0,79}$"),
]
NonEmptyText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
JsonScalar = str | int | float | bool | None


_USER_HOME_PATH = re.compile(
    r"(?<![A-Za-z0-9])(?:/"
    + "Users"
    + r"/[A-Za-z0-9._-]+|/"
    + "home"
    + r"/[A-Za-z0-9._-]+|[A-Za-z]:[\\/]"
    + "Users"
    + r"[\\/][^\\/\s\"'<>]+|~[\\/])(?:[\\/][^\s\"'<>]*)?",
    re.IGNORECASE,
)
_CREDENTIAL_ASSIGNMENT = re.compile(
    r"\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|secret|"
    r"client[_-]?secret|private[_-]?key)\s*[:=]\s*"
    r"(?:[\"'](?P<quoted>[^\"']{8,})[\"']|(?P<bare>[^\s,;}{]{8,}))",
    re.IGNORECASE,
)
_NUCLEOTIDE_PAYLOAD = re.compile(
    r"(?<![A-Za-z])(?:[ACGTUN][ \t\r\n]*){80,}(?![A-Za-z])", re.IGNORECASE
)
_RAW_SECRET_SIGNATURES = (
    (
        "GitHub token",
        re.compile(r"\b" + "gh" + r"[pousr]_[A-Za-z0-9_]{20,}\b"),
    ),
    (
        "API token",
        re.compile(r"\b" + "sk" + r"-[A-Za-z0-9_-]{20,}\b"),
    ),
    (
        "Slack token",
        re.compile(r"\b" + "xox" + r"[baprs]-[A-Za-z0-9-]{20,}\b"),
    ),
    (
        "private-key header",
        re.compile("-----BE" + "GIN " + r"(?:RSA |EC |OPENSSH )?" + "PRIVATE" + " KEY-----"),
    ),
)
_SAFE_CREDENTIAL_PLACEHOLDERS = {
    "<redacted>",
    "[redacted]",
    "redacted",
    "<placeholder>",
    "[placeholder]",
    "placeholder",
    "<your-key>",
    "${api_key}",
}


class StrictModel(BaseModel):
    """Base class used by every public model."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, use_enum_values=False)


def _validate_public_text(value: str, context: str) -> None:
    """Reject high-risk payloads wherever a project string can be serialized."""

    if _USER_HOME_PATH.search(value):
        raise ValueError(f"{context} contains a user-home path")
    for label, pattern in _RAW_SECRET_SIGNATURES:
        if pattern.search(value):
            raise ValueError(f"{context} contains a raw {label} signature")
    for match in _CREDENTIAL_ASSIGNMENT.finditer(value):
        assigned = (match.group("quoted") or match.group("bare") or "").strip().casefold()
        if assigned not in _SAFE_CREDENTIAL_PLACEHOLDERS:
            raise ValueError(f"{context} contains a credential assignment")
    if _NUCLEOTIDE_PAYLOAD.search(value):
        raise ValueError(f"{context} contains a long nucleotide-like sequence")


def _scan_public_strings(value: Any, context: str = "project") -> None:
    if isinstance(value, str):
        _validate_public_text(value, context)
    elif isinstance(value, dict):
        for key, item in value.items():
            _scan_public_strings(key, f"{context} key")
            _scan_public_strings(item, f"{context}.{key}")
    elif isinstance(value, (list, tuple, set)):
        for index, item in enumerate(value):
            _scan_public_strings(item, f"{context}[{index}]")


class Disposition(str, Enum):
    """The five explicit outcomes emitted by the fail-closed engine."""

    PASS = "PASS"
    HOLD = "HOLD"
    STOP = "STOP"
    INVALID = "INVALID"
    NO_RELEASE = "NO_RELEASE"


class StudyKind(str, Enum):
    SUSCEPTIBILITY_KNOCKOUT = "susceptibility_knockout"
    DOMINANT_RESISTANCE = "dominant_resistance"
    ANNOTATION_ROBUSTNESS = "annotation_robustness"
    PROVENANCE_AUDIT = "provenance_audit"
    COMPARATIVE_GENOMICS = "comparative_genomics"


class ClaimLevel(str, Enum):
    DESCRIPTIVE = "descriptive"
    SIMILARITY = "similarity"
    ASSOCIATION = "association"
    FUNCTIONAL = "functional"
    CAUSAL = "causal"


class EvidenceKind(str, Enum):
    IDENTITY = "identity"
    SEQUENCE = "sequence"
    SIMILARITY = "similarity"
    COMPARATIVE = "comparative"
    OBSERVATIONAL = "observational"
    FUNCTIONAL = "functional"
    CAUSAL_EXPERIMENT = "causal_experiment"
    PROVENANCE = "provenance"
    METADATA = "metadata"
    LITERATURE = "literature"


class VerificationStatus(str, Enum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    REJECTED = "rejected"


class ReceiptKind(str, Enum):
    SOURCE_RECORD = "source_record"
    FILE_DIGEST = "file_digest"
    EXECUTION = "execution"
    LITERATURE = "literature"
    RIGHTS = "rights"
    REVIEW = "review"
    SYNTHETIC_FIXTURE = "synthetic_fixture"


class IdentityKind(str, Enum):
    SPECIES = "species"
    GERMPLASM = "germplasm"
    CULTIVAR = "cultivar"
    SAMPLE = "sample"
    ASSEMBLY = "assembly"
    ANNOTATION = "annotation"
    GENE_FAMILY = "gene_family"
    GENE = "gene"
    TRANSCRIPT = "transcript"
    PROTEIN = "protein"
    HAPLOTYPE = "haplotype"
    PATHOGEN = "pathogen"
    ISOLATE = "isolate"
    CONSTRUCT = "construct"
    GUIDE = "guide"
    EVENT = "event"
    ASSAY = "assay"
    DATASET = "dataset"
    REFERENCE = "reference"


class ContradictionSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    MAJOR = "major"
    FATAL = "fatal"


class ProjectMetadata(StrictModel):
    id: Identifier
    title: ShortText
    species: ShortText
    study_kind: StudyKind
    summary: NonEmptyText | None = None
    trait: ShortText | None = None
    target: ShortText | None = None
    keywords: list[ShortText] = Field(default_factory=list, max_length=20)

    @field_validator("keywords")
    @classmethod
    def keywords_are_unique(cls, values: list[str]) -> list[str]:
        if len({value.casefold() for value in values}) != len(values):
            raise ValueError("project keywords must be unique")
        return values


_SENSITIVE_KEY = re.compile(
    r"(^|[_-])(secret|password|passwd|token|api[_-]?key|private[_-]?key|credential)([_-]|$)",
    re.IGNORECASE,
)


def _public_locator(value: str | None) -> str | None:
    if value is None:
        return value
    normalized = value.strip()
    if normalized.startswith(("/", "~/", "file://")):
        raise ValueError("public project files cannot contain absolute or file:// locators")
    if re.match(r"^[A-Za-z]:[\\/]", normalized):
        raise ValueError("public project files cannot contain absolute local paths")
    return normalized


class Identity(StrictModel):
    id: Identifier
    kind: IdentityKind
    label: ShortText
    accession: ShortText | None = None
    checksum_sha256: Sha256 | None = None
    uri: Annotated[str, StringConstraints(max_length=2000)] | None = None
    attributes: dict[str, JsonScalar] = Field(default_factory=dict, max_length=50)

    _validate_uri = field_validator("uri")(_public_locator)

    @field_validator("attributes")
    @classmethod
    def attributes_are_public(cls, values: dict[str, JsonScalar]) -> dict[str, JsonScalar]:
        for key, value in values.items():
            if _SENSITIVE_KEY.search(key):
                raise ValueError(f"sensitive attribute key is not allowed: {key}")
            if isinstance(value, str):
                _public_locator(value)
        return values


class IdentityEdge(StrictModel):
    source_id: Identifier
    target_id: Identifier
    relation: Annotated[
        str,
        StringConstraints(strip_whitespace=True, pattern=r"^[a-z][a-z0-9_]{0,79}$"),
    ]

    @model_validator(mode="after")
    def cannot_reference_itself(self) -> IdentityEdge:
        if self.source_id == self.target_id:
            raise ValueError("identity edge source_id and target_id must differ")
        return self


class EvidenceItem(StrictModel):
    id: Identifier
    kind: EvidenceKind
    title: ShortText
    description: NonEmptyText | None = None
    source_uri: Annotated[str, StringConstraints(max_length=2000)] | None = None
    accession: ShortText | None = None
    checksum_sha256: Sha256 | None = None
    method: ShortText | None = None
    verification: VerificationStatus = VerificationStatus.UNVERIFIED
    receipt_ids: list[Identifier] = Field(default_factory=list)
    identity_ids: list[Identifier] = Field(default_factory=list)
    gate_ids: list[Identifier] = Field(default_factory=list)
    claim_ids: list[Identifier] = Field(default_factory=list)

    _validate_source_uri = field_validator("source_uri")(_public_locator)

    @model_validator(mode="after")
    def verified_evidence_has_receipts(self) -> EvidenceItem:
        if self.verification is VerificationStatus.VERIFIED and not self.receipt_ids:
            raise ValueError("verified evidence requires at least one source receipt")
        return self


class SourceReceipt(StrictModel):
    """A reviewable source or execution receipt supporting evidence assertions."""

    id: Identifier
    kind: ReceiptKind
    title: ShortText
    source_uri: Annotated[str, StringConstraints(max_length=2000)] | None = None
    accession: ShortText | None = None
    citation: NonEmptyText | None = None
    checksum_sha256: Sha256 | None = None
    license: ShortText | None = None
    verified: bool = False
    identity_ids: list[Identifier] = Field(default_factory=list)

    _validate_source_uri = field_validator("source_uri")(_public_locator)

    @model_validator(mode="after")
    def has_source_anchor(self) -> SourceReceipt:
        if not any((self.source_uri, self.accession, self.citation, self.checksum_sha256)):
            raise ValueError(
                "source receipt requires a URI, accession, citation, or checksum anchor"
            )
        return self


class GateAssessment(StrictModel):
    id: Identifier
    disposition: Disposition
    rationale: NonEmptyText
    evidence_ids: list[Identifier] = Field(default_factory=list)


class Claim(StrictModel):
    id: Identifier
    statement: NonEmptyText
    requested_level: ClaimLevel
    evidence_ids: list[Identifier] = Field(default_factory=list)
    public: bool = False


class ClaimCeiling(StrictModel):
    level: ClaimLevel
    rationale: NonEmptyText
    evidence_ids: list[Identifier] = Field(default_factory=list)


class Contradiction(StrictModel):
    id: Identifier
    statement: NonEmptyText
    severity: ContradictionSeverity
    claim_ids: list[Identifier] = Field(default_factory=list)
    evidence_ids: list[Identifier] = Field(default_factory=list)
    resolved: bool = False
    resolution: NonEmptyText | None = None

    @model_validator(mode="after")
    def resolution_matches_state(self) -> Contradiction:
        if self.resolved and not self.resolution:
            raise ValueError("resolved contradictions require a resolution")
        if not self.resolved and self.resolution:
            raise ValueError("unresolved contradictions cannot declare a resolution")
        return self


class PublicRelease(StrictModel):
    """Assertions required before a project document may enter a public repository."""

    data_classification: Literal["non_public", "public"] = "non_public"
    contains_unpublished_sequences: bool = True
    contains_personal_data: bool = True
    contains_secrets: bool = True
    license: ShortText | None = None

    @model_validator(mode="after")
    def public_release_is_explicit_and_safe(self) -> PublicRelease:
        if self.data_classification == "public":
            required = {
                "data_classification",
                "contains_unpublished_sequences",
                "contains_personal_data",
                "contains_secrets",
                "license",
            }
            missing = sorted(required - self.model_fields_set)
            if missing:
                raise ValueError(
                    "public classification requires explicit release fields: " + ", ".join(missing)
                )
            if not self.license:
                raise ValueError("public classification requires a nonempty license")
            if (
                self.contains_unpublished_sequences
                or self.contains_personal_data
                or self.contains_secrets
            ):
                raise ValueError("public classification requires all sensitive-content flags false")
        return self


class ProjectSpec(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    project: ProjectMetadata
    identities: list[Identity] = Field(min_length=1)
    identity_edges: list[IdentityEdge] = Field(default_factory=list)
    source_receipts: list[SourceReceipt] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    gates: list[GateAssessment] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    claim_ceiling: ClaimCeiling | None = None
    contradictions: list[Contradiction] = Field(default_factory=list)
    public_release: PublicRelease = Field(default_factory=PublicRelease)

    @model_validator(mode="before")
    @classmethod
    def every_serialized_string_is_public_safe(cls, value: Any) -> Any:
        _scan_public_strings(value)
        return value

    @model_validator(mode="after")
    def references_are_closed(self) -> ProjectSpec:
        identity_ids = _unique_ids("identities", self.identities)
        receipt_ids = _unique_ids("source_receipts", self.source_receipts)
        evidence_ids = _unique_ids("evidence", self.evidence)
        gate_ids = _unique_ids("gates", self.gates)
        claim_ids = _unique_ids("claims", self.claims)
        _unique_ids("contradictions", self.contradictions)

        for edge in self.identity_edges:
            _require_ref(edge.source_id, identity_ids, "identity edge source_id")
            _require_ref(edge.target_id, identity_ids, "identity edge target_id")

        for receipt in self.source_receipts:
            for ref in receipt.identity_ids:
                _require_ref(ref, identity_ids, f"source receipt {receipt.id} identity_ids")

        for item in self.evidence:
            for ref in item.receipt_ids:
                _require_ref(ref, receipt_ids, f"evidence {item.id} receipt_ids")
            for ref in item.identity_ids:
                _require_ref(ref, identity_ids, f"evidence {item.id} identity_ids")
            for ref in item.gate_ids:
                _require_ref(ref, gate_ids, f"evidence {item.id} gate_ids")
            for ref in item.claim_ids:
                _require_ref(ref, claim_ids, f"evidence {item.id} claim_ids")

        for gate in self.gates:
            for ref in gate.evidence_ids:
                _require_ref(ref, evidence_ids, f"gate {gate.id} evidence_ids")
        for claim in self.claims:
            for ref in claim.evidence_ids:
                _require_ref(ref, evidence_ids, f"claim {claim.id} evidence_ids")
        if self.claim_ceiling:
            for ref in self.claim_ceiling.evidence_ids:
                _require_ref(ref, evidence_ids, "claim_ceiling evidence_ids")
        for contradiction in self.contradictions:
            for ref in contradiction.claim_ids:
                _require_ref(ref, claim_ids, f"contradiction {contradiction.id} claim_ids")
            for ref in contradiction.evidence_ids:
                _require_ref(ref, evidence_ids, f"contradiction {contradiction.id} evidence_ids")
        return self


def _unique_ids(label: str, values: list[Any]) -> set[str]:
    ids = [value.id for value in values]
    if len(ids) != len(set(ids)):
        duplicates = sorted({item for item in ids if ids.count(item) > 1})
        raise ValueError(f"duplicate {label} ids: {', '.join(duplicates)}")
    return set(ids)


def _require_ref(reference: str, allowed: set[str], context: str) -> None:
    if reference not in allowed:
        raise ValueError(f"{context} references unknown id: {reference}")


class GateResult(StrictModel):
    id: Identifier
    disposition: Disposition
    rationale: NonEmptyText
    required: bool
    release_gate: bool = False
    evidence_ids: list[Identifier] = Field(default_factory=list)
    declared: bool = True


class ClaimResult(StrictModel):
    id: Identifier
    requested_level: ClaimLevel
    supported_ceiling: ClaimLevel
    disposition: Disposition
    rationale: NonEmptyText
    evidence_ids: list[Identifier] = Field(default_factory=list)


class Decision(StrictModel):
    decision_schema_version: Literal["1.0"] = "1.0"
    project_id: str
    study_kind: StudyKind | None
    disposition: Disposition
    claim_ceiling: ClaimLevel
    rationale: list[NonEmptyText]
    gates: list[GateResult] = Field(default_factory=list)
    claims: list[ClaimResult] = Field(default_factory=list)
    unresolved_contradictions: list[Identifier] = Field(default_factory=list)
    input_sha256: Sha256 | None = None


class CapsuleValidation(StrictModel):
    validation_schema_version: Literal["1.0"] = "1.0"
    valid: bool
    disposition: Disposition
    files_verified: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


def public_json_schema() -> dict[str, Any]:
    """Return the strict JSON Schema used by the ``schema`` CLI command."""

    return ProjectSpec.model_json_schema()
