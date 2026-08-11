# Scientific boundaries

Plant Evidence Compiler is research-planning and reproducibility software. It
organizes declared evidence, enforces conservative gates, and packages an
audit trail. It is not a biological oracle, a wet-lab protocol authority, or a
regulatory decision system.

## Claim ladder

The compiler treats claims as an ordered ladder. Evidence may support a lower
level without supporting the levels above it.

| Level | Example | Evidence that is not sufficient by itself |
|---|---|---|
| `descriptive` | A declared record contains a label | Homology, model confidence, or a database label |
| `similarity` | Two sequences meet a frozen comparison rule | Functional equivalence or phenotype |
| `association` | A prespecified unit-level pattern is observed | Convenience samples or unresolved denominators |
| `functional` | A prespecified assay supports a bounded molecular or cellular function | Similarity, expression, or an unvalidated proxy assay |
| `causal` | An allele or intervention changes a phenotype | Mapping, expression, structure, or association alone |

These five lowercase values are the complete `ClaimLevel` enum accepted by the
alpha schema. Experimental handoff is governed separately by release gates and
the `NO_RELEASE` disposition; `release` is not a claim-level value.

The requested claim is capped at the lowest unresolved prerequisite. The
compiler never promotes a result because a narrative sounds plausible.

## Dispositions

- `PASS` means every declared gate passes for the bounded claim in the current
  specification.
- `HOLD` means a required fact or review may still be supplied.
- `STOP` means the proposed route or claim has a fatal condition under the
  declared design.
- `INVALID` means the input or evidence graph cannot be evaluated safely.
- `NO_RELEASE` means analysis or planning may continue, but release-grade
  material such as final guides must not be emitted.

A disposition is not permission to retrieve restricted data, contact a third
party, spend money, conduct an experiment, release a cultivar, make an
agronomic recommendation, submit a manuscript, or publish a capsule.

## Biological invariants

### Identity precedes comparison

A shared cultivar name, sample label, accession stem, title, or phenotype does
not prove that records describe the same biological individual or material.
Material, sample, assembly, annotation, locus, transcript, protein, treatment,
and publication identities remain separate until an auditable edge connects
them.

### Similarity is not function

Reciprocal hits, orthogroups, domains, clades, synteny, and structure models
can support bounded similarity or orthology arguments. They do not alone
establish susceptibility, resistance, receptor activity, benignity, efficacy,
or causal function.

### Missing evidence is not biological absence

No hit, no annotation, no public record, or no search result may reflect
incomplete assemblies, filters, version drift, paralogy, indexing, retrieval
failure, corpus design, or permissions. Absence claims require a design that
can distinguish those alternatives.

### The denominator must match the claim

A convenience corpus, selectively retained search ledger, candidate universe,
or set of assembly representations is not automatically a prevalence sample.
Deduplication, eligibility, publication-family identity, biological units,
missingness, and pseudoreplication must be fixed before population statements.

### Independent evidence must be operationally independent

Two callers applied to the same reads are sensitivity analyses, not necessarily
orthogonal confirmation. Likewise, two tools that share a reference, training
set, annotation, or algorithmic assumption may share the same failure mode.

## Editing and wet-lab boundary

The alpha does not certify guide efficiency, target specificity, off-target
safety, transformation feasibility, event identity, containment, efficacy, or
regulatory compliance. A final edit release requires evidence tied to the
actual experimental material, including resolved target copies and haplotypes,
an appropriate reference, independently validated scoring, and qualified
biological and biosafety review.

Gate-specific evidence must resolve to a coherent material-to-reference-to-target
identity chain. Required edit gates must share the same anchored experimental
material and target locus; individually plausible evidence from different stocks
or loci cannot be combined into a project-level `PASS`.

For dominant-resistance work, candidates and mapped intervals do not establish
causality. Necessity, sufficiency or rescue, authenticated donor and pathogen
materials, and a prespecified blinded phenotype remain experimental questions.

## Literature, novelty, and rights

A search is bounded by its frozen query, sources, dates, retained responses,
deduplication, and exclusion decisions. A zero in an incomplete search is not
proof of novelty or absence. Novelty remains a qualified human judgment.

Public availability does not establish permission to copy, analyze,
redistribute, quote, or deposit an object. Each file or record needs its own
rights and fixity assessment. The Apache-2.0 license applies to this software,
not to user data, retrieved records, or third-party tools.

## AI and review

AI systems may help draft schemas, identify contradictions, or propose tests.
Their agreement, confidence, or favorable review does not close a scientific
gate. Self-validation and a valid manifest also do not replace an independent
hostile audit or qualified human review appropriate to the claim.

## Responsible reporting

When reporting compiler output:

1. Name the exact software version or commit and project-specification digest.
2. State the requested claim and the resulting claim ceiling.
3. Preserve `HOLD`, `STOP`, `INVALID`, and `NO_RELEASE` reasons.
4. Separate software execution, capsule integrity, and scientific disposition.
5. Report unresolved alternatives and adverse or null evidence.
6. Do not describe synthetic fixtures as biological results.
7. Obtain data-owner and qualified domain review before public release.

Please report a boundary failure—especially a false `PASS`, false release, or
silent identity promotion—as described in [Security](../SECURITY.md).
