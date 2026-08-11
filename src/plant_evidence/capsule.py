"""Deterministic research-capsule compilation and fixity validation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import yaml

from .engine import preflight_project
from .io import canonical_json_bytes, coerce_project
from .models import CapsuleValidation, Decision, Disposition, ProjectSpec

CAPSULE_FORMAT = "plant-evidence-capsule"
CAPSULE_VERSION = "1.0"
PACKAGE_NAME = "plant-evidence-compiler"
CAPSULE_MEMBERS = (
    "capsule.json",
    "claim_ladder.yaml",
    "contradiction_ledger.tsv",
    "decision.json",
    "decision_report.md",
    "evidence_ledger.tsv",
    "identity_lock.json",
    "project.json",
    "ro-crate-metadata.json",
    "source_receipts.tsv",
)
MANIFEST_NAME = "manifest.sha256"
_MANIFEST_LINE = re.compile(r"^([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9_.-]*)$")


def compile_project(
    spec_or_path: ProjectSpec | dict[str, Any] | str | Path,
    out_dir: str | Path,
) -> Decision:
    """Compile a validated project to a new deterministic capsule directory.

    The destination must be absent or empty. This prevents a library call from
    silently deleting unrelated work and prevents stale members from surviving
    a rebuild.
    """

    project = coerce_project(spec_or_path)
    decision = preflight_project(project)
    destination = Path(out_dir)
    _require_new_destination(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary = Path(
        tempfile.mkdtemp(prefix=f".{destination.name}.building-", dir=destination.parent)
    )
    try:
        payloads = _capsule_payloads(project, decision)
        if tuple(sorted(payloads)) != tuple(sorted(CAPSULE_MEMBERS)):
            raise RuntimeError("internal capsule member set does not match the public contract")
        for name in CAPSULE_MEMBERS:
            (temporary / name).write_bytes(payloads[name])
        manifest = "".join(
            f"{_sha256_file(temporary / name)}  {name}\n" for name in sorted(CAPSULE_MEMBERS)
        )
        (temporary / MANIFEST_NAME).write_text(manifest, encoding="utf-8", newline="")

        if destination.exists():
            destination.rmdir()  # it was required to be empty above
        os.replace(temporary, destination)
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return decision


def validate_capsule(path: str | Path) -> CapsuleValidation:
    """Validate member set, SHA-256 fixity, and decision structure."""

    capsule = Path(path)
    errors: list[str] = []
    verified: list[str] = []
    disposition = Disposition.INVALID

    if not capsule.is_dir():
        return CapsuleValidation(
            valid=False,
            disposition=Disposition.INVALID,
            errors=[f"capsule directory does not exist: {capsule}"],
        )

    entries = sorted(capsule.iterdir(), key=lambda item: item.name)
    actual = [item.name for item in entries]
    expected = sorted((*CAPSULE_MEMBERS, MANIFEST_NAME))
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    if missing:
        errors.append("missing capsule members: " + ", ".join(missing))
    if extra:
        errors.append("unexpected capsule members: " + ", ".join(extra))
    for item in entries:
        if item.is_symlink():
            errors.append(f"capsule member must not be a symlink: {item.name}")
        elif not item.is_file():
            errors.append(f"capsule member must be a regular file: {item.name}")

    manifest_path = capsule / MANIFEST_NAME
    manifest: dict[str, str] = {}
    if manifest_path.is_file() and not manifest_path.is_symlink():
        try:
            lines = manifest_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as exc:
            errors.append(f"cannot read manifest: {exc}")
            lines = []
        for index, line in enumerate(lines, start=1):
            match = _MANIFEST_LINE.fullmatch(line)
            if not match:
                errors.append(f"invalid manifest line {index}")
                continue
            digest, name = match.groups()
            if name in manifest:
                errors.append(f"duplicate manifest member: {name}")
                continue
            manifest[name] = digest
        manifest_missing = sorted(set(CAPSULE_MEMBERS) - set(manifest))
        manifest_extra = sorted(set(manifest) - set(CAPSULE_MEMBERS))
        if manifest_missing:
            errors.append("manifest omits members: " + ", ".join(manifest_missing))
        if manifest_extra:
            errors.append("manifest contains unexpected members: " + ", ".join(manifest_extra))
        for name in sorted(set(CAPSULE_MEMBERS) & set(manifest)):
            member = capsule / name
            if not member.is_file() or member.is_symlink():
                continue
            if _sha256_file(member) != manifest[name]:
                errors.append(f"digest mismatch: {name}")
            else:
                verified.append(name)
    elif MANIFEST_NAME not in missing:
        errors.append("manifest is not a regular file")

    decision_path = capsule / "decision.json"
    parsed_decision: Decision | None = None
    if decision_path.is_file() and not decision_path.is_symlink():
        try:
            parsed_decision = Decision.model_validate_json(
                decision_path.read_text(encoding="utf-8")
            )
            disposition = parsed_decision.disposition
        except Exception as exc:  # validation report must not raise on corrupt input
            errors.append(f"invalid decision.json: {type(exc).__name__}: {exc}")

    marker_path = capsule / "capsule.json"
    if marker_path.is_file() and not marker_path.is_symlink():
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            if marker.get("format") != CAPSULE_FORMAT:
                errors.append("capsule.json has an unknown format")
            if marker.get("version") != CAPSULE_VERSION:
                errors.append("capsule.json has an unsupported version")
            if marker.get("members") != list(CAPSULE_MEMBERS):
                errors.append("capsule.json member contract does not match")
        except Exception as exc:
            errors.append(f"invalid capsule.json: {type(exc).__name__}: {exc}")

    project_path = capsule / "project.json"
    if project_path.is_file() and not project_path.is_symlink():
        try:
            project = ProjectSpec.model_validate_json(project_path.read_text(encoding="utf-8"))
            recomputed = preflight_project(project)
            if parsed_decision is not None and parsed_decision != recomputed:
                errors.append("decision.json does not match deterministic project preflight")
            derived = _capsule_payloads(project, recomputed)
            for name in CAPSULE_MEMBERS:
                member = capsule / name
                if member.is_file() and not member.is_symlink():
                    try:
                        if member.read_bytes() != derived[name]:
                            errors.append(f"derived member does not match project.json: {name}")
                    except OSError as exc:
                        errors.append(f"cannot read derived member {name}: {exc}")
        except Exception as exc:
            errors.append(f"invalid project.json: {type(exc).__name__}: {exc}")

    return CapsuleValidation(
        valid=not errors,
        disposition=disposition if not errors else Disposition.INVALID,
        files_verified=verified,
        errors=errors,
    )


def _require_new_destination(destination: Path) -> None:
    if destination.exists() and not destination.is_dir():
        raise FileExistsError(f"capsule destination exists and is not a directory: {destination}")
    if destination.is_dir() and any(destination.iterdir()):
        raise FileExistsError(f"capsule destination is not empty: {destination}")


def _capsule_payloads(project: ProjectSpec, decision: Decision) -> dict[str, bytes]:
    identity_lock = {
        "identity_lock_schema_version": "1.0",
        "project_id": project.project.id,
        "identities": [
            item.model_dump(mode="json", exclude_none=True) for item in project.identities
        ],
        "edges": [
            item.model_dump(mode="json", exclude_none=True) for item in project.identity_edges
        ],
    }
    capsule_marker = {
        "format": CAPSULE_FORMAT,
        "version": CAPSULE_VERSION,
        "project_id": project.project.id,
        "input_sha256": decision.input_sha256,
        "disposition": decision.disposition.value,
        "members": list(CAPSULE_MEMBERS),
    }
    claim_ladder = {
        "schema_version": "1.0",
        "project_id": project.project.id,
        "supported_ceiling": decision.claim_ceiling.value,
        "claims": [item.model_dump(mode="json", exclude_none=True) for item in decision.claims],
    }
    ro_crate = {
        "@context": "https://w3id.org/ro/crate/1.1/context",
        "@graph": [
            {
                "@id": "ro-crate-metadata.json",
                "@type": "CreativeWork",
                "about": {"@id": "./"},
                "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"},
            },
            {
                "@id": "./",
                "@type": "Dataset",
                "name": f"Plant Evidence capsule: {project.project.id}",
                "hasPart": [
                    {"@id": name} for name in CAPSULE_MEMBERS if name != "ro-crate-metadata.json"
                ],
            },
            {
                "@id": "#plant-evidence-compiler",
                "@type": "SoftwareApplication",
                "name": "Plant Evidence Compiler",
                "softwareVersion": _software_version(),
            },
            {
                "@id": "#compile",
                "@type": "CreateAction",
                "instrument": {"@id": "#plant-evidence-compiler"},
                "object": {"@id": "project.json"},
                "result": [{"@id": name} for name in CAPSULE_MEMBERS if name != "project.json"],
            },
        ],
    }
    return {
        "capsule.json": canonical_json_bytes(capsule_marker),
        "claim_ladder.yaml": _canonical_yaml(claim_ladder),
        "contradiction_ledger.tsv": _contradiction_tsv(project),
        "decision.json": canonical_json_bytes(decision),
        "decision_report.md": _decision_report(project, decision),
        "evidence_ledger.tsv": _evidence_tsv(project),
        "identity_lock.json": canonical_json_bytes(identity_lock),
        "project.json": canonical_json_bytes(project),
        "ro-crate-metadata.json": canonical_json_bytes(ro_crate),
        "source_receipts.tsv": _source_receipts_tsv(project),
    }


def _canonical_yaml(value: Any) -> bytes:
    text = yaml.safe_dump(value, sort_keys=True, allow_unicode=True, default_flow_style=False)
    return text.encode("utf-8")


def _evidence_tsv(project: ProjectSpec) -> bytes:
    rows = [
        "evidence_id\tkind\ttitle\tmethod\tverification\treceipt_ids\tidentity_ids\tgate_ids\tclaim_ids\taccession\tsource_uri\tchecksum_sha256"
    ]
    for item in sorted(project.evidence, key=lambda value: value.id):
        rows.append(
            "\t".join(
                _cell(value)
                for value in (
                    item.id,
                    item.kind.value,
                    item.title,
                    item.method,
                    item.verification.value,
                    ";".join(sorted(item.receipt_ids)),
                    ";".join(sorted(item.identity_ids)),
                    ";".join(sorted(item.gate_ids)),
                    ";".join(sorted(item.claim_ids)),
                    item.accession,
                    item.source_uri,
                    item.checksum_sha256,
                )
            )
        )
    return ("\n".join(rows) + "\n").encode("utf-8")


def _source_receipts_tsv(project: ProjectSpec) -> bytes:
    rows = [
        "receipt_id\tkind\ttitle\tverified\tidentity_ids\taccession\tsource_uri\tchecksum_sha256\tlicense\tcitation"
    ]
    for item in sorted(project.source_receipts, key=lambda value: value.id):
        rows.append(
            "\t".join(
                _cell(value)
                for value in (
                    item.id,
                    item.kind.value,
                    item.title,
                    str(item.verified).lower(),
                    ";".join(sorted(item.identity_ids)),
                    item.accession,
                    item.source_uri,
                    item.checksum_sha256,
                    item.license,
                    item.citation,
                )
            )
        )
    return ("\n".join(rows) + "\n").encode("utf-8")


def _contradiction_tsv(project: ProjectSpec) -> bytes:
    rows = ["contradiction_id\tseverity\tresolved\tstatement\tclaim_ids\tevidence_ids\tresolution"]
    for item in sorted(project.contradictions, key=lambda value: value.id):
        rows.append(
            "\t".join(
                _cell(value)
                for value in (
                    item.id,
                    item.severity.value,
                    str(item.resolved).lower(),
                    item.statement,
                    ";".join(sorted(item.claim_ids)),
                    ";".join(sorted(item.evidence_ids)),
                    item.resolution,
                )
            )
        )
    return ("\n".join(rows) + "\n").encode("utf-8")


def _decision_report(project: ProjectSpec, decision: Decision) -> bytes:
    lines = [
        f"# Decision report: {project.project.title}",
        "",
        f"- Project: `{project.project.id}`",
        f"- Study kind: `{project.project.study_kind.value}`",
        f"- Disposition: **{decision.disposition.value}**",
        f"- Claim ceiling: `{decision.claim_ceiling.value}`",
        f"- Normalized input SHA-256: `{decision.input_sha256}`",
        "",
        "## Rationale",
        "",
    ]
    lines.extend(f"- {_cell(reason)}" for reason in decision.rationale)
    lines.extend(
        [
            "",
            "## Gates",
            "",
            "| Gate | Status | Required | Release gate | Rationale |",
            "|---|---|---:|---:|---|",
        ]
    )
    for gate in decision.gates:
        lines.append(
            f"| `{gate.id}` | **{gate.disposition.value}** | "
            f"{'yes' if gate.required else 'no'} | {'yes' if gate.release_gate else 'no'} | "
            f"{_markdown_cell(gate.rationale)} |"
        )
    lines.extend(
        [
            "",
            "## Claims",
            "",
            "| Claim | Requested | Supported ceiling | Status |",
            "|---|---|---|---|",
        ]
    )
    for claim in decision.claims:
        lines.append(
            f"| `{claim.id}` | `{claim.requested_level.value}` | "
            f"`{claim.supported_ceiling.value}` | **{claim.disposition.value}** |"
        )
    lines.extend(
        [
            "",
            "## Boundary",
            "",
            "This report evaluates declared evidence and capsule readiness. "
            "It does not establish biological function, causality, guide safety, "
            "novelty, rights clearance, or regulatory approval.",
            "",
        ]
    )
    return "\n".join(lines).encode("utf-8")


def _cell(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).replace("\t", " ").splitlines()).strip()


def _markdown_cell(value: str) -> str:
    return _cell(value).replace("|", "\\|")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _software_version() -> str:
    """Return installed distribution metadata without coupling capsule code to ``__init__``."""

    try:
        return version(PACKAGE_NAME)
    except PackageNotFoundError:
        return "0+unknown"
