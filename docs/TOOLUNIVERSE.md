# ToolUniverse integration

Plant Evidence Compiler ships an optional plugin for ToolUniverse 1.4.0. The
plugin is an interface to the same core functions used by the CLI; it contains
no separate decision logic.

## Install

```bash
pip install plant-evidence-compiler
pip install 'tooluniverse==1.4.0'
```

For a source checkout:

```bash
uv sync --extra dev
uv pip install 'tooluniverse==1.4.0'
uv run tu info PlantEvidence_preflight
```

### ToolUniverse 1.4.0 dependency note

ToolUniverse 1.4.0 declares a dependency on the historical `fitz` prerelease.
Some package indexes no longer resolve that artifact, so installation of the
host may fail even though Plant Evidence Compiler itself installs normally.
The published metadata deliberately does not depend on ToolUniverse, embed a
direct artifact URL, or override ToolUniverse's dependency declaration. Install
the host separately only when you need this integration.

The CI workflow demonstrates the compatibility path used for plugin testing:
it installs the archived dependency from its HTTPS artifact URL with a pinned
SHA-256 digest before installing the host. Review that workflow and your
organization's dependency policy before reproducing the workaround. The core
package never installs that artifact. On an index where the historical
dependency cannot be resolved, the reviewed compatibility sequence is:

```bash
python -m pip install --no-deps \
  'https://files.pythonhosted.org/packages/7e/28/27f27d66eb82f24e6595deb26c0a875e62431878c416e38eac515023abb2/fitz-0.0.1.dev2-py2.py3-none-any.whl#sha256=3b75083d58068d9bd51695eb2f78c9c92094cd6c8dada839e93edcddf18c0c5c'
python -m pip install 'tooluniverse==1.4.0'
```

The package registers the `plant_evidence_tu` entry point in the
`tooluniverse.plugins` group. ToolUniverse discovers the class and JSON
configuration automatically. No edit to ToolUniverse's `default_config.py` is
required.

Importing `plant_evidence_tu` without ToolUniverse remains safe. The
ToolUniverse-dependent module is loaded only during plugin discovery.

## Public tools

| Tool | Required inputs | Writes files | Result inside `data` |
|---|---|---:|---|
| `PlantEvidence_preflight` | `project`: YAML/JSON path or inline object | No | `decision` |
| `PlantEvidence_compile` | `project`, `out_dir`; optional `reuse_if_identical` | Yes, the requested capsule directory | `decision`, `capsule_path` |
| `PlantEvidence_validate` | `capsule`: capsule directory | No | `validation` |

All names are shorter than 55 characters. Each wrapper has an explicit
`oneOf` success/error return schema and public `test_examples` in
`src/plant_evidence_tu/data/plant_evidence_tools.json`.

The fixed `operation` field is inferred from the selected wrapper and normally
should not be supplied by callers.

## CLI examples

From the repository root:

```bash
tu run PlantEvidence_preflight \
  '{"project":"examples/projects/susceptibility_knockout.yaml"}'

tu run PlantEvidence_compile \
  '{"project":"examples/projects/susceptibility_knockout.yaml","out_dir":"results/susceptibility-knockout","reuse_if_identical":true}'

tu run PlantEvidence_validate \
  '{"capsule":"results/susceptibility-knockout"}'
```

The compile operation writes only to `out_dir`; it does not publish or transfer
the capsule. By default an existing destination is rejected. With
`reuse_if_identical: true`, the wrapper reuses it only when the capsule validates
and its normalized input digest is identical. It never overwrites a different,
invalid, or tampered capsule.

## Python example

```python
from tooluniverse import ToolUniverse

tu = ToolUniverse()
tu.load_tools(
    include_tools=[
        "PlantEvidence_preflight",
        "PlantEvidence_compile",
        "PlantEvidence_validate",
    ]
)

result = tu.tools.PlantEvidence_preflight(project="examples/projects/dominant_resistance.yaml")
print(result)
```

An inline project object may be passed instead of a path. It must conform to
the same project schema returned by `plant-evidence schema`.

## Response contract

A completed wrapper has this envelope:

```json
{
  "status": "success",
  "operation": "preflight",
  "data": {
    "decision": {
      "disposition": "HOLD"
    }
  }
}
```

`status: success` means that the software operation completed. It does not
override a nested `HOLD`, `STOP`, `INVALID`, or `NO_RELEASE` disposition.

Invalid input or a runtime failure returns a dictionary rather than raising
through ToolUniverse:

```json
{
  "status": "error",
  "operation": "compile",
  "error": "Missing required parameter: out_dir",
  "error_type": "ValueError"
}
```

Treat exception text as local diagnostic data; review it before copying logs
into a public issue.

## Development validation

```bash
uv run --extra dev pytest tests/test_tooluniverse_plugin.py
```

The tests verify class registration, JSON configuration, the direct class
contract, error dictionaries, name limits, public examples, and the installed
entry-point wrapper. When ToolUniverse is absent, this focused integration
module is skipped while the base test suite remains runnable.

## Scientific boundary

The plugin does not add retrieval, sequence execution, guide design, novelty
assessment, or release authority. Tool selection is not evidence. Read
[Scientific boundaries](SCIENTIFIC_BOUNDARIES.md) before using an output in a
research or experimental decision.
