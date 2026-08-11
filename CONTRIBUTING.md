# Contributing

Thank you for helping make plant research more reproducible and conservative
about unsupported claims.

Start with the full [contributor guide](docs/CONTRIBUTING.md). In brief:

1. Use Python 3.10–3.12 and install `.[dev]`. Follow the isolated host setup in
   [ToolUniverse integration](docs/TOOLUNIVERSE.md) when testing that optional adapter.
2. Keep public fixtures synthetic and free of private identifiers or payloads.
3. Add adversarial tests for missing evidence, ambiguous identity, claim
   ceilings, and false release.
4. Run Ruff, pytest, package build, and the privacy scanner.
5. Document any public schema, capsule, disposition, or scientific-boundary
   change.

By contributing, you agree that your contribution is provided under the
Apache License 2.0 and that you will follow the
[Code of Conduct](CODE_OF_CONDUCT.md).
