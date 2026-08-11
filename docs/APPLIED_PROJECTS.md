# Applied project patterns

Plant Evidence Compiler represents recurring gate failures across plant
gene-family, disease-resistance, annotation, and provenance workflows as
synthetic archetypes. The fixtures are not exports of underlying projects.

## Public-data boundary

The five files in `examples/projects/` are hand-authored test scenarios. They
contain no private sequence, unpublished accession, donor or cultivar identity,
absolute local path, chat transcript, restricted byte, personal information, or
novel project result. Their decisions test software behavior; they are not
scientific findings. Fixture accessions, digests, and source receipts are
truth-known synthetic anchors created only to exercise the verification graph.

Real-project specifications are compiled locally outside the repository. Only a
deliberately reviewed aggregate decision may be shared. Source receipts,
material identities, sequence objects, rights records, and detailed blocker
evidence remain private unless the data owner separately approves their release.

## What each fixture teaches

### Susceptibility knockout: release only against the material that will be edited

The susceptibility-knockout archetype asks whether a gene knockout design is ready
for downstream guide release. It declares useful family and hypothesis context
but withholds an exact, complete sequence lock for the editing stock. The
compiler must return `NO_RELEASE` and name the missing identity, reference, and
haplotype gates.

This protects against designing against a convenient reference, confusing a
paralog with the intended target, or treating an incompletely resolved locus as
release grade. `NO_RELEASE` does not mean that exploratory analysis must stop;
it means that final guides, constructs, or safety claims must not be emitted.

### Dominant resistance: mapping and candidate registries are not causality

The dominant-resistance archetype represents paired loci with a declared
candidate registry. It intentionally lacks authenticated resistant-material
haplotypes, matched experimental material, an authenticated pathogen isolate,
and a validated transformation route. The compiler must return `HOLD`.

The allowed ceiling is planning and candidate-evidence organization. Causal
language requires prospective tests of necessity, sufficiency or rescue, and a
blinded disease phenotype in the correct biological unit. A reference candidate
or mapped interval is not silently promoted to a causal allele.

### Annotation robustness: bounded comparison is not prevalence or absence

The annotation-robustness archetype provides enough declared evidence for a bounded
sequence-call-robustness question but requests a broader prevalence claim. Its
corpus is not declared complete, the sampling frame is not eligible for
prevalence inference, and the exact reproducible executor is unresolved. The
compiler must return `HOLD` and preserve the narrower claim ceiling.

This separates "the call was stable under the tested sequence methods" from
"the pattern is common, complete, novel, or absent across the species."

### Provenance audit: observations do not establish biological function

The provenance-audit archetype is a post-exposure protocol for studying how a legacy label
appears across public records and literature. The target census has not been
executed, the prospective corpus is not sealed, and explicit record-to-paper
identity bridges are missing. The compiler must return `HOLD`.

Even after execution, its ceiling remains protocol/provenance description. A
database label alone cannot establish receptor orthology, biological function,
misannotation, causal influence on a publication, or experimental harm.

### Comparative identity: identity and denominators precede biological comparison

The comparative-identity archetype represents a cross-publication feasibility study.
Candidate records exist, but publication-family identity, duplicate handling,
eligibility denominators, and qualified blinded adjudication are unresolved.
No biological analysis run is declared. The compiler must return `HOLD`.

The intended lesson is transactional: a large candidate universe is not an
eligible denominator, and successful metadata retrieval is not a biological
result. Identity resolution and deduplication must close before comparative
claims or sequence workflows begin.

## Claim ceilings represented by the fixtures

| Fixture | Safe alpha ceiling | Explicitly outside the ceiling |
|---|---|---|
| Susceptibility knockout | Target-resolution planning | Released guides, efficacy, resistance, off-target safety |
| Dominant resistance | Candidate and causal-experiment planning | Causal allele, resistance breadth, effector recognition |
| Annotation robustness | Bounded sequence-call robustness | Prevalence, absence, completeness, novelty |
| Provenance audit | Protocol and provenance design | Function, orthology, misannotation, database-to-paper causation |
| Comparative identity | Metadata identity-feasibility planning | Eligible prevalence denominator, biological variation, causality |

## Applying the compiler to a private project

1. Keep the real YAML and every source receipt outside the public repository.
2. Use opaque local object identifiers when a public accession is not approved
   for release; never paste sequence into the project specification.
3. Declare uncertainty as unresolved. Do not convert label agreement into an
   identity edge or missing retrieval into biological absence.
4. Compile and validate the capsule locally.
5. Review the decision report with the relevant biological, statistical,
   biosafety, and data-rights experts.
6. Export only fields the data owner has approved. A disposition by itself is
   not permission to expose the evidence behind it.

These boundaries are intentional product behavior. A defensible `HOLD` or
`NO_RELEASE` is a useful result when it prevents an unsupported analysis or
experimental handoff.
