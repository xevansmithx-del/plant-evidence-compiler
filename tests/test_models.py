from __future__ import annotations

from copy import deepcopy

import pytest
from pydantic import ValidationError

from plant_evidence import ProjectLoadError, ProjectSpec, load_project


def minimal_payload() -> dict:
    return {
        "schema_version": "1.0",
        "project": {
            "id": "public-demo",
            "title": "Public synthetic demo",
            "species": "Example plant",
            "study_kind": "provenance_audit",
        },
        "identities": [{"id": "dataset", "kind": "dataset", "label": "Synthetic dataset"}],
        "public_release": {
            "data_classification": "public",
            "contains_unpublished_sequences": False,
            "contains_personal_data": False,
            "contains_secrets": False,
            "license": "Apache-2.0",
        },
    }


def test_minimal_public_document_is_valid() -> None:
    project = ProjectSpec.model_validate(minimal_payload())
    assert project.project.id == "public-demo"
    assert project.public_release.data_classification == "public"


def test_release_classification_is_non_public_and_conservative_by_default() -> None:
    payload = minimal_payload()
    del payload["public_release"]
    project = ProjectSpec.model_validate(payload)
    assert project.public_release.data_classification == "non_public"
    assert project.public_release.contains_unpublished_sequences is True
    assert project.public_release.contains_personal_data is True
    assert project.public_release.contains_secrets is True


def test_public_classification_requires_explicit_safe_assertions() -> None:
    payload = minimal_payload()
    del payload["public_release"]["contains_secrets"]
    with pytest.raises(ValidationError, match="explicit release fields.*contains_secrets"):
        ProjectSpec.model_validate(payload)


def test_public_classification_rejects_null_license() -> None:
    payload = minimal_payload()
    payload["public_release"]["license"] = None
    with pytest.raises(ValidationError, match="nonempty license"):
        ProjectSpec.model_validate(payload)


def test_duplicate_yaml_keys_are_rejected(tmp_path) -> None:
    project = tmp_path / "duplicate.yaml"
    project.write_text(
        """
schema_version: "1.0"
project:
  id: first
  id: second
  title: Duplicate key
  species: Example plant
  study_kind: provenance_audit
identities:
  - id: dataset
    kind: dataset
    label: Synthetic dataset
""".lstrip(),
        encoding="utf-8",
    )
    with pytest.raises(ProjectLoadError, match="duplicate key"):
        load_project(project)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("uri", "/private/reference.fa"),
        ("uri", "file:///tmp/private.fa"),
        ("uri", r"C:\\private\\reference.fa"),
    ],
)
def test_identity_local_paths_are_rejected(field, value) -> None:
    payload = minimal_payload()
    payload["identities"][0][field] = value
    with pytest.raises(ValidationError, match="absolute|file://"):
        ProjectSpec.model_validate(payload)


def test_evidence_local_path_is_rejected() -> None:
    payload = minimal_payload()
    payload["evidence"] = [
        {
            "id": "private-source",
            "kind": "provenance",
            "title": "Private source",
            "source_uri": "~/unreleased/manifest.tsv",
        }
    ]
    with pytest.raises(ValidationError, match="absolute or file://|user-home path"):
        ProjectSpec.model_validate(payload)


@pytest.mark.parametrize("secret_key", ["api_key", "password", "access_token", "private-key"])
def test_secret_like_attribute_keys_are_rejected(secret_key) -> None:
    payload = minimal_payload()
    payload["identities"][0]["attributes"] = {secret_key: "redacted"}
    with pytest.raises(ValidationError, match="sensitive attribute key"):
        ProjectSpec.model_validate(payload)


def test_local_path_in_attribute_value_is_rejected() -> None:
    payload = minimal_payload()
    payload["identities"][0]["attributes"] = {"input": "/private/data.fa"}
    with pytest.raises(ValidationError, match="absolute"):
        ProjectSpec.model_validate(payload)


@pytest.mark.parametrize(
    ("field", "unsafe_value", "message"),
    [
        (
            "summary",
            "Input was /" + "Users" + "/example/private/file",
            "user-home path",
        ),
        (
            "summary",
            "configuration api_" + 'key="abcdefgh123456"',
            "credential assignment",
        ),
        ("summary", "ACGT" * 30, "long nucleotide-like sequence"),
        (
            "summary",
            "\n".join(["ACGT" * 15] * 4),
            "long nucleotide-like sequence",
        ),
        (
            "summary",
            "raw token " + "gh" + "p_" + "a" * 32,
            "raw GitHub token signature",
        ),
        (
            "summary",
            "-----BE" + "GIN " + "PRIVATE" + " KEY-----",
            "raw private-key header signature",
        ),
    ],
)
def test_arbitrary_text_fields_reject_audit_privacy_attacks(
    field: str, unsafe_value: str, message: str
) -> None:
    payload = minimal_payload()
    payload["project"][field] = unsafe_value
    with pytest.raises(ValidationError, match=message):
        ProjectSpec.model_validate(payload)


def test_gate_rationale_and_nested_attribute_are_scanned() -> None:
    payload = minimal_payload()
    payload["gates"] = [
        {
            "id": "review",
            "disposition": "HOLD",
            "rationale": ("Receipt lives under /" + "home" + "/researcher/private/receipt.json"),
        }
    ]
    with pytest.raises(ValidationError, match="user-home path"):
        ProjectSpec.model_validate(payload)

    payload = minimal_payload()
    payload["identities"][0]["attributes"] = {
        "configuration_note": "client_" + "secret: abcdefgh123456"
    }
    with pytest.raises(ValidationError, match="credential assignment"):
        ProjectSpec.model_validate(payload)


def test_benign_security_prose_and_short_motif_are_allowed() -> None:
    payload = minimal_payload()
    payload["project"]["summary"] = (
        "API key values must never be committed. The ACGTACGT motif is illustrative. "
        "A short gh" + "p_ prefix and the words BE" + "GIN PRIVATE KEY are documentation prose."
    )
    assert ProjectSpec.model_validate(payload).project.summary is not None


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value.update(
            {
                "identity_edges": [
                    {"source_id": "dataset", "target_id": "missing", "relation": "uses"}
                ]
            }
        ),
        lambda value: value.update(
            {
                "evidence": [
                    {
                        "id": "ev",
                        "kind": "metadata",
                        "title": "Bad receipt reference",
                        "receipt_ids": ["missing"],
                    }
                ]
            }
        ),
        lambda value: value.update(
            {
                "evidence": [
                    {
                        "id": "ev",
                        "kind": "metadata",
                        "title": "Bad identity reference",
                        "identity_ids": ["missing"],
                    }
                ]
            }
        ),
        lambda value: value.update(
            {
                "gates": [
                    {
                        "id": "identity_lock",
                        "disposition": "PASS",
                        "rationale": "Synthetic assessment.",
                        "evidence_ids": ["missing"],
                    }
                ]
            }
        ),
        lambda value: value.update(
            {
                "claims": [
                    {
                        "id": "claim",
                        "statement": "A synthetic descriptive claim.",
                        "requested_level": "descriptive",
                        "evidence_ids": ["missing"],
                    }
                ]
            }
        ),
    ],
)
def test_all_cross_references_are_closed(mutation) -> None:
    payload = deepcopy(minimal_payload())
    mutation(payload)
    with pytest.raises(ValidationError, match="unknown id"):
        ProjectSpec.model_validate(payload)


def test_unknown_fields_are_rejected() -> None:
    payload = minimal_payload()
    payload["private_notes"] = "not part of the public contract"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ProjectSpec.model_validate(payload)
