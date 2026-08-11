# Plant Evidence Compiler

[![CI](https://github.com/xevansmithx-del/plant-evidence-compiler/actions/workflows/ci.yml/badge.svg)](https://github.com/xevansmithx-del/plant-evidence-compiler/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/pyproject.toml)
[![Status](https://img.shields.io/badge/status-public%20alpha-orange.svg)](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/CHANGELOG.md)

**A fail-closed evidence and experiment compiler for plant genomics.**

Plant Evidence Compiler determines whether a proposed plant-genomics analysis is identifiable, reproducible, and capable of supporting its intended claim. It finds missing biological links before expensive computation or wet-lab work, records why a project may proceed or stop, and emits an auditable research capsule.

It is built around one rule:

> Run the smallest analysis capable of changing the decision, and never turn missing evidence into a positive biological claim.

## Why this exists

Plant projects often fail upstream of alignment, variant calling, or guide scoring:

- the transformed cultivar is not the sequenced reference;
- a paralog, homeolog, isoform, or accession is misidentified;
- public labels do not prove that two records describe the same biological individual;
- a convenience corpus is used to make prevalence or absence claims;
- a guide is released before the actual material's haplotypes are known;
- a newer analysis silently supersedes the draft being prepared for release;
- a successful computational run is mistaken for functional or causal evidence.

Plant Evidence Compiler makes those states explicit and testable.

## What it does

Given a YAML project specification, the compiler:

1. validates the question, biological unit, study type, and claim ceiling;
2. checks material, sample, assembly, annotation, locus, transcript, and protein identity links;
3. evaluates project-specific evidence gates;
4. returns one deterministic disposition;
5. compiles an evidence capsule with machine-readable and human-readable outputs;
6. validates the capsule and its SHA-256 manifest.

| Disposition | Meaning |
|---|---|
| `PASS` | All declared release gates pass for the bounded claim. |
| `HOLD` | The project may become runnable, but required evidence is missing or unresolved. |
| `STOP` | A fatal condition makes the proposed route or claim non-viable. |
| `INVALID` | The project specification or evidence graph is internally invalid. |
| `NO_RELEASE` | Analysis may continue, but release-grade downstream material—such as final guides—must not be emitted. |

## Quick start

```bash
git clone https://github.com/xevansmithx-del/plant-evidence-compiler.git
cd plant-evidence-compiler
uv sync --extra dev

uv run plant-evidence preflight examples/projects/susceptibility_knockout.yaml
uv run plant-evidence compile examples/projects/susceptibility_knockout.yaml \
  --out results/susceptibility-knockout
uv run plant-evidence validate results/susceptibility-knockout
```

With `pip`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
plant-evidence --help
```

## Research capsule

A compiled project produces a deterministic directory containing files such as:

```text
decision.json
decision_report.md
identity_lock.json
evidence_ledger.tsv
source_receipts.tsv
contradiction_ledger.tsv
claim_ladder.yaml
ro-crate-metadata.json
manifest.sha256
```

The capsule records inputs and unresolved evidence; it does not manufacture conclusions. Identical inputs produce byte-identical scientific outputs.

### Exit status for automation

`preflight` and `compile` normally exit zero when the software operation
completes, even when the scientific disposition is `HOLD`, `STOP`, `INVALID`,
or `NO_RELEASE`. Add `--require-pass` when an automated workflow must require a
scientific `PASS`; any other disposition exits with status 3. `compile` still
writes the capsule so its blockers remain auditable.

## Applied project fixtures

The repository includes five public-safe, synthetic research archetypes. They
contain no private sequences or restricted project payloads.

| Fixture | Study pattern | Expected alpha disposition |
|---|---|---|
| Susceptibility knockout | Edit-release readiness | `NO_RELEASE` until exact transformation-stock sequence and reference completeness are resolved |
| Dominant resistance | Causal-study readiness | `HOLD` pending donor haplotypes, authenticated material/isolate, and transformation readiness |
| Annotation robustness | Bounded sequence-call comparison | `HOLD` with a bounded sequence-call claim ceiling |
| Provenance audit | Legacy-label evidence tracing | `HOLD` with provenance-only interpretation |
| Comparative identity | Cross-publication feasibility | `HOLD` pending identity, deduplication, and qualified adjudication |

See [Project archetypes](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/docs/APPLIED_PROJECTS.md) for the boundaries of each fixture.

## ToolUniverse

An optional ToolUniverse plugin exposes a compact public API:

- `PlantEvidence_preflight`
- `PlantEvidence_compile`
- `PlantEvidence_validate`

```bash
uv sync
# Install the optional host separately; see the compatibility note in the docs.
uv pip install 'tooluniverse==1.4.0'
uv run tu info PlantEvidence_preflight
```

See [ToolUniverse integration](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/docs/TOOLUNIVERSE.md).

## Scientific boundaries

Plant Evidence Compiler does **not**:

- infer function, phenotype, resistance, susceptibility, causality, or editing safety from similarity alone;
- certify guide efficiency or off-target safety;
- equate shared labels with shared biological identity;
- treat missing hits as gene absence without adequate assembly and annotation evidence;
- turn selective or convenience samples into prevalence, novelty, completeness, or absence claims;
- replace qualified biological, statistical, biosafety, or regulatory review.

This is research-planning and reproducibility software, not a clinical,
agronomic, biosafety, or regulatory decision system. Read the full
[scientific boundaries](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/docs/SCIENTIFIC_BOUNDARIES.md).

## Development

```bash
uv sync --extra dev
uv run ruff check .
uv run pytest
uv build
```

The test suite includes invalid specifications, unresolved identities, false guide-release prevention, project fixtures, manifest tampering, and byte-determinism checks.

## Roadmap

The public alpha focuses on evidence preflight, gating, and research capsules. Planned adapters include:

- sequence-family and orthology tools;
- haplotype-, homeolog-, and pangenome-aware target locks;
- independently validated guide/off-target engines;
- archive and transfer-integrity inspection;
- project supersession indexing;
- fruit-tree workflows for rootstock/scion identity, chimerism, juvenility, and multi-season phenotyping.

See the [roadmap](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/docs/ROADMAP.md).

## Contributing and citation

Contributions are welcome, especially truth-known fixtures, crop-specific
adapters, adversarial tests, and evidence-model improvements. Start with the
[contributor guide](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/CONTRIBUTING.md).

If you use this alpha in research, cite the repository metadata in
[CITATION.cff](https://github.com/xevansmithx-del/plant-evidence-compiler/blob/main/CITATION.cff)
and record the exact release or commit.

## License

Apache-2.0. Third-party tools invoked by future adapters retain their own licenses and may require separate installation.
