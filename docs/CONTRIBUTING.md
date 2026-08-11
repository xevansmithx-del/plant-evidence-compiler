# Contributor guide

Contributions are welcome when they make plant research more explicit,
reproducible, and resistant to unsupported claims. This guide is the technical
and scientific review contract for the project.

## Development setup

Python 3.10, 3.11, and 3.12 are supported.

```bash
git clone https://github.com/xevansmithx-del/plant-evidence-compiler.git
cd plant-evidence-compiler
uv sync --extra dev
uv run ruff check .
uv run pytest
uv build
```

With `pip`, create a virtual environment and install `-e '.[dev]'`. Install
ToolUniverse separately only when changing its wrapper; see
[ToolUniverse integration](TOOLUNIVERSE.md) for the pinned CI workaround.

## Before opening a pull request

1. Open or reference an issue for behavior that changes the public schema,
   dispositions, evidence model, or capsule members.
2. Keep the change narrow. Refactors must preserve deterministic output unless
   the pull request explicitly documents a format change.
3. Add tests at the lowest useful layer and at the public interface affected.
4. Run lint, tests, package build, and the privacy scanner.
5. Update architecture, scientific-boundary, ToolUniverse, and changelog
   documentation when their contracts change.

```bash
uv run ruff check .
uv run pytest
uv build
uv run python .github/scripts/privacy_scan.py .
```

## Public-data rule

Never commit private sequences, unpublished accessions, donor or cultivar
identities, chat transcripts, credentials, absolute workstation paths,
restricted article text, or copied project capsules. Public fixtures must be
hand-authored, synthetic, truth-known, and clearly labeled as non-biological
examples.

If a fixture is inspired by a real failure mode, remove every real identifier
and outcome. The fixture should test software logic, not disclose the project.
Run the privacy scanner and inspect the diff manually; automation is not a
substitute for data-owner review.

## Tests for decision changes

A gate or disposition change needs fixtures covering:

- the intended passing case;
- a missing-evidence case;
- a contradictory or ambiguous identity case;
- malformed input and an `INVALID` result;
- a false-release regression when the change affects experimental handoff;
- deterministic output and manifest tampering when capsule content changes;
- the maximum supported claim and at least one claim above the ceiling.

Do not weaken a conservative decision only to make an example pass. Explain
which new evidence closes which gate.

## Evidence adapters

An adapter proposal must state:

- the biological question and unit of analysis;
- exact inputs, versions, rights assumptions, and source receipts;
- success, no-result, partial, timeout, and invalid states;
- independence from other evidence methods;
- truth-known and adversarial validation fixtures;
- how uncertainty enters the evidence graph; and
- which claims the adapter cannot support.

Network and external-tool adapters should be optional dependencies. They must
use timeouts, preserve actionable errors, avoid embedded credentials, and
never transform retrieval failure into biological absence.

## ToolUniverse changes

The plugin supports ToolUniverse 1.4.0. Keep tool names at or below 55
characters, return standard success/error dictionaries, provide `oneOf` return
schemas and real public examples, and test both the registered class and the
loaded entry-point wrapper. Do not import ToolUniverse from the plugin package's
top-level `__init__`; the base install must remain usable without the extra.

## Review expectations

Code review checks correctness, determinism, privacy, and compatibility.
Scientific review checks identity assumptions, units, denominators, claim
ceilings, negative controls, and false-release risks. A reviewer may request an
independent hostile test for a material gate change.

AI-generated contributions are welcome only when a contributor reviews,
tests, and takes responsibility for every line. AI confidence is not evidence
and should not appear as a gate input.

## Communication and conduct

Use the issue tracker for reproducible bugs and design proposals. Report
security or privacy vulnerabilities privately as described in
[SECURITY.md](../SECURITY.md). Participation is governed by the
[Code of Conduct](../CODE_OF_CONDUCT.md).
