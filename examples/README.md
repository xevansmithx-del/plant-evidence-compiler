# Example projects

These YAML files are **illustrative, synthetic fixtures** for exercising Plant
Evidence Compiler. They are modeled on recurring plant-research failure modes,
but they are not exports of any private project and are not biological datasets.

The fixtures contain no nucleotide or protein sequence, unpublished accession,
donor or cultivar identity, local filesystem path, restricted payload, or
experimental result. A field marked present or missing is part of the test
scenario; it is not a factual claim about a real biological object.
Synthetic accessions, SHA-256 values, and source receipts are truth-known test
anchors, not identifiers for real material or data.

## Expected decisions

| Fixture | Pattern under test | Expected decision |
|---|---|---|
| `projects/susceptibility_knockout.yaml` | Susceptibility-gene edit release without an exact editing-stock sequence lock | `NO_RELEASE` |
| `projects/dominant_resistance.yaml` | Dominant-resistance causal study without authenticated donor haplotypes or execution materials | `HOLD` |
| `projects/annotation_robustness.yaml` | Sequence-call robustness evidence presented below a prevalence claim | `HOLD` |
| `projects/provenance_audit.yaml` | A protocol/provenance study without an executed, auditable target corpus | `HOLD` |
| `projects/comparative_identity.yaml` | Comparative feasibility study before identity resolution, deduplication, and adjudication | `HOLD` |

Run a preflight without writing a capsule:

```bash
plant-evidence preflight examples/projects/susceptibility_knockout.yaml
```

Compile and validate a research capsule:

```bash
plant-evidence compile examples/projects/dominant_resistance.yaml \
  --out results/dominant-resistance
plant-evidence validate results/dominant-resistance
```

The examples are deliberately incomplete. A safe compiler should explain why
each requested claim or release is blocked rather than filling gaps by
inference. To explore a different scenario, copy a fixture to a new file and
change only declared evidence states. Do not mark evidence `verified` unless a
real project has a source receipt and review process capable of supporting that
assertion.

See [Applied project patterns](../docs/APPLIED_PROJECTS.md) for the scientific
lesson represented by each fixture and the boundary between these public
archetypes and local research data.
