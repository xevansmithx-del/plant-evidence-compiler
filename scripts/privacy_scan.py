#!/usr/bin/env python3
"""Fail a public release when repository files contain private-project residue."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", ".pytest_cache", ".ruff_cache", "build", "dist"}
FORBIDDEN_SUFFIXES = {
    ".bam",
    ".cram",
    ".fasta",
    ".fastq",
    ".fq",
    ".sam",
    ".sra",
    ".vcf",
}
TEXT_SCAN_EXEMPT = {Path("scripts/privacy_scan.py")}
TEXT_PATTERNS = {
    "absolute user path": re.compile(r"/(?:Users|home)/[^/\s]+/"),
    "private project root": re.compile(r"(?:Documents/Codex|Claude/Projects)"),
    "private key": re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "GitHub token": re.compile(r"\bgh[opusr]_[A-Za-z0-9_]{20,}\b"),
    "generic secret assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|password|passwd|secret|access[_-]?token)\s*[:=]\s*['\"][^'\"]+"
    ),
    "long nucleotide payload": re.compile(r"(?i)(?<![A-Za-z])[ACGTN]{80,}(?![A-Za-z])"),
}


def repository_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.is_file():
            files.append(path)
    return sorted(files)


def scan() -> list[str]:
    errors: list[str] = []
    for path in repository_files():
        relative = path.relative_to(ROOT)
        if path.suffix.casefold() in FORBIDDEN_SUFFIXES:
            errors.append(f"forbidden biological payload extension: {relative}")
        if path.stat().st_size > 2 * 1024 * 1024:
            errors.append(f"file exceeds public-repo 2 MiB limit: {relative}")
        if relative in TEXT_SCAN_EXEMPT:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in TEXT_PATTERNS.items():
            if pattern.search(text):
                errors.append(f"{label}: {relative}")
    return errors


def main() -> int:
    errors = scan()
    if errors:
        print("Public-repository privacy scan failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Privacy scan passed ({len(repository_files())} files checked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
