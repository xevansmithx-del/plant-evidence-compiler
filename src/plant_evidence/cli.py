"""Command-line interface for Plant Evidence Compiler."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from . import __version__
from .capsule import compile_project, validate_capsule
from .engine import preflight_project
from .models import Disposition, public_json_schema

app = typer.Typer(
    name="plant-evidence",
    help="Fail-closed evidence and experiment compiler for plant genomics.",
    no_args_is_help=True,
    add_completion=False,
)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"plant-evidence {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version, is_eager=True, help="Show version."),
    ] = False,
) -> None:
    """Compile declared evidence; do not infer missing biological facts."""


@app.command("preflight")
def preflight_command(
    project: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    require_pass: Annotated[
        bool,
        typer.Option(
            "--require-pass",
            help="Exit 3 unless the scientific disposition is PASS.",
        ),
    ] = False,
) -> None:
    """Evaluate a project and print its decision without writing a capsule.

    By default, exit status reports whether evaluation completed. Use
    ``--require-pass`` when a workflow must also require scientific PASS.
    """

    decision = preflight_project(project)
    typer.echo(json.dumps(decision.model_dump(mode="json"), indent=2, sort_keys=True))
    if require_pass and decision.disposition is not Disposition.PASS:
        raise typer.Exit(code=3)


@app.command("compile")
def compile_command(
    project: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    out: Annotated[Path, typer.Option("--out", "-o", help="New or empty capsule directory.")],
    require_pass: Annotated[
        bool,
        typer.Option(
            "--require-pass",
            help="Exit 3 after compilation unless the scientific disposition is PASS.",
        ),
    ] = False,
) -> None:
    """Compile a deterministic evidence capsule.

    By default, exit status reports whether compilation completed. Use
    ``--require-pass`` when a workflow must also require scientific PASS.
    The capsule is still written so blockers remain auditable.
    """

    try:
        decision = compile_project(project, out)
    except (ValueError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        json.dumps(
            {
                "capsule": str(out),
                "claim_ceiling": decision.claim_ceiling.value,
                "disposition": decision.disposition.value,
                "project_id": decision.project_id,
            },
            indent=2,
            sort_keys=True,
        )
    )
    if require_pass and decision.disposition is not Disposition.PASS:
        raise typer.Exit(code=3)


@app.command("validate")
def validate_command(
    capsule: Annotated[Path, typer.Argument(file_okay=False)],
) -> None:
    """Validate capsule structure and SHA-256 fixity."""

    result = validate_capsule(capsule)
    typer.echo(json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True))
    if not result.valid:
        raise typer.Exit(code=1)


@app.command("schema")
def schema_command(
    out: Annotated[
        Path | None,
        typer.Option("--out", "-o", help="Write JSON Schema to this file instead of stdout."),
    ] = None,
) -> None:
    """Print or write the strict public project JSON Schema."""

    text = json.dumps(public_json_schema(), indent=2, sort_keys=True) + "\n"
    if out is None:
        typer.echo(text, nl=False)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="")
    typer.echo(str(out))


if __name__ == "__main__":
    app()
