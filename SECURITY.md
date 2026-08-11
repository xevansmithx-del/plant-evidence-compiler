# Security policy

## Supported versions

The latest tagged public-alpha release receives security and privacy fixes.
Older alpha releases may be asked to upgrade because schemas and safety gates
are still evolving.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting feature for the repository.
Do not open a public issue for a credential leak, private-data exposure, path
traversal, arbitrary file write, command execution, manifest-bypass, or false
release vulnerability.

Include the affected version or commit, operating system, minimal reproduction,
impact, and whether private data may already have been exposed. Use synthetic
inputs and redact local paths, tokens, sequences, and identities. Maintainers
will acknowledge a report when possible, assess severity, and coordinate a
fix and disclosure. Please allow a reasonable remediation period before public
discussion.

## Security and privacy scope

Security issues include:

- reading or writing outside caller-declared paths;
- executing content embedded in a project file;
- accepting a capsule with missing, extra, or modified controlled members;
- leaking credentials, private identifiers, sequences, or absolute user paths;
- dependency or build behavior that runs unexpected code; and
- a software defect that turns invalid input into a release-capable result.

Ordinary disagreements about a biological hypothesis are not software
vulnerabilities. However, a reproducible false `PASS` or false `NO_RELEASE`
escape caused by implementation logic is safety-relevant and should be
reported privately until assessed.

## Operational guidance

- Run the compiler in a least-privilege environment.
- Keep private project specifications and capsules outside public checkouts.
- Inspect generated artifacts before sharing them.
- Pin the release or commit used for a research record.
- Never store API keys in project specifications or fixtures.
- Treat third-party adapters and their outputs as untrusted.
- Verify the published package and dependency provenance appropriate to your
  environment.

The Apache-2.0 license provides the software without warranty. Capsule
validation establishes file integrity, not biological accuracy, legal rights,
or experimental safety.
