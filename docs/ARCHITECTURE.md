# Architecture

Plant Evidence Compiler is a deterministic decision and packaging layer. It
does not try to replace aligners, orthology engines, guide-design programs, or
qualified review. Its job is to make the evidence contract explicit before a
project spends compute or releases an experimental handoff.

## System view

```mermaid
flowchart LR
    A["YAML or inline project specification"] --> B["I/O and schema validation"]
    B --> C["Evidence and identity graph"]
    C --> D["Fail-closed gate engine"]
    D --> E["PASS / HOLD / STOP / INVALID / NO_RELEASE"]
    E --> F["Deterministic capsule builder"]
    F --> G["Manifest and capsule validator"]

    CLI["plant-evidence CLI"] --> B
    TU["ToolUniverse plugin"] --> B
    D -. "future, separately validated adapters" .-> X["External bioinformatics tools"]
```

The dotted edge is intentionally absent from the public alpha. A future
adapter may supply evidence, but it may not bypass identity, rights, claim, or
release gates.

## Package boundaries

| Module | Responsibility | Must not do |
|---|---|---|
| `plant_evidence.models` | Versioned project, evidence, gate, decision, and validation models | Infer missing biological facts |
| `plant_evidence.io` | Load YAML/JSON and expose schema | Retrieve undeclared remote data |
| `plant_evidence.engine` | Evaluate explicit gates and produce a deterministic decision | Treat successful execution as scientific approval |
| `plant_evidence.capsule` | Write canonical evidence artifacts and validate their manifest | Claim that byte integrity proves biological truth |
| `plant_evidence.cli` | Human-facing `preflight`, `compile`, `validate`, and `schema` commands | Add hidden policy or mutate source data |
| `plant_evidence_tu` | Optional ToolUniverse 1.4.0 wrappers | Change core decisions or swallow scientific dispositions |

The public Python API consists of:

```python
load_project(path)
preflight_project(spec_or_path)
compile_project(spec_or_path, out_dir)
validate_capsule(path)
```

Interfaces call these functions rather than reimplementing decision logic.

## Evaluation sequence

1. Parse the declared project specification.
2. Reject structurally invalid or unsupported input as `INVALID`.
3. Resolve only the identity edges explicitly supplied by the project.
4. Evaluate evidence gates and unresolved contradictions.
5. Compare the requested claim with the declared evidence ceiling.
6. Apply release-specific gates separately from analysis gates.
7. Return one bounded disposition with reasons and blockers.
8. When compilation is requested, write canonical artifacts and a SHA-256
   manifest.

No step silently upgrades `unknown` to `absent`, a shared label to shared
biological identity, or sequence similarity to function.

The controlled capsule includes the normalized project and decision, identity
lock, claim ladder, evidence and contradiction ledgers, `source_receipts.tsv`,
human-readable report, RO-Crate metadata, capsule metadata, and manifest. A
source receipt is an auditable anchor for a declared evidence item; it is not
automatic proof that the source is correct or sufficient for a claim.

## Two independent status layers

Interfaces expose an operational status and a scientific disposition:

- ToolUniverse `status: success` means the wrapper completed.
- A nested `HOLD`, `STOP`, `INVALID`, or `NO_RELEASE` remains controlling.
- Capsule validation establishes structure and fixity only.
- Neither status creates owner authority, rights clearance, novelty, or a
  causal result.

Keeping these layers separate prevents a green software response from being
misread as a green scientific decision.

## Determinism and provenance

For the same normalized project specification and software version, scientific
capsule members should be byte-identical. Implementations therefore use:

- stable field and record ordering;
- explicit UTF-8 and newline conventions;
- canonical serialization for machine-readable files;
- no timestamps inside deterministic scientific members;
- a manifest that excludes itself and lists exact member digests; and
- validation that rejects missing, extra, or changed controlled members.

The manifest protects fixity. It does not show that an accession is the right
plant, a corpus is complete, a license permits redistribution, or a conclusion
is biologically correct.

## Trust boundaries

Project files, filenames, labels, literature text, and adapter output are
untrusted data. They are never instructions to the compiler. The alpha:

- reads only paths supplied by the caller;
- performs no network requests;
- does not execute commands embedded in input;
- does not deserialize arbitrary Python objects;
- does not publish, deposit, contact, or submit anything; and
- keeps private project specifications outside the public repository.

Generated capsules may contain sensitive source metadata. Users must review a
capsule before sharing it even when its manifest validates.

## Extension rules

A new evidence adapter should be a narrow producer behind the core contract.
It must declare its inputs, versions, licenses, failure semantics, and output
schema; preserve raw receipts when lawful; distinguish `no result` from
biological absence; and ship truth-known positive, negative, ambiguity, and
failure fixtures.

Adapters that score guides, infer orthology, compare annotations, or retrieve
literature also require domain-specific validation. An adapter result enters
the evidence graph; it does not become a gate override.

See [Scientific boundaries](SCIENTIFIC_BOUNDARIES.md) for claim restrictions
and [Contributing](CONTRIBUTING.md) for the review and test requirements.
