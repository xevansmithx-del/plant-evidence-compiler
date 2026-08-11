#!/usr/bin/env python3
"""Fail CI when public source files contain likely secrets or user paths."""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

SKIP_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "build",
    "dist",
    "results",
}
SKIP_SUFFIXES = {
    ".7z",
    ".bam",
    ".bcf",
    ".bin",
    ".bz2",
    ".gz",
    ".ico",
    ".jpg",
    ".jpeg",
    ".pdf",
    ".png",
    ".pyc",
    ".tar",
    ".tif",
    ".tiff",
    ".vcf",
    ".whl",
    ".xz",
    ".zip",
}
MAX_BYTES = 2_000_000
ALLOW_MARKER = "privacy-scan: allow"

# The scanner source is excluded below so its detection expressions do not
# detect themselves. Findings print only labels and locations, never secrets.
PATTERNS = {
    "macOS user-home path": re.compile("/" + "Users" + r"/[A-Za-z0-9._-]+/"),
    "Linux user-home path": re.compile("/" + "home" + r"/[A-Za-z0-9._-]+/"),
    "Windows user-home path": re.compile(r"[A-Za-z]:\\\\Users\\\\[^\\\\\s]+\\\\"),
    "private-key header": re.compile(
        "-----BE" + "GIN " + r"(?:RSA |EC |OPENSSH )?" + "PRIVATE" + " KEY-----"
    ),
    "AWS access-key identifier": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "OpenAI-style secret": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
    "credential assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|client[_-]?secret|password|access[_-]?token)\b"
        r"\s*[:=]\s*['\"][^'\"\s$<{][^'\"]{7,}['\"]"
    ),
}


def _tracked_files(root: Path) -> Iterable[Path]:
    try:
        output = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        yield from (path for path in root.rglob("*") if path.is_file())
        return

    for item in output.split(b"\0"):
        if item:
            yield root / item.decode("utf-8", errors="surrogateescape")


def _eligible(path: Path, root: Path) -> bool:
    relative = path.relative_to(root)
    if relative.as_posix() == ".github/scripts/privacy_scan.py":
        return False
    if any(part in SKIP_PARTS or part.endswith(".egg-info") for part in relative.parts):
        return False
    if path.suffix.lower() in SKIP_SUFFIXES:
        return False
    try:
        return path.stat().st_size <= MAX_BYTES
    except OSError:
        return False


def scan(root: Path) -> list[tuple[str, int, str]]:
    findings: list[tuple[str, int, str]] = []
    for path in _tracked_files(root):
        if not _eligible(path, root):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            if ALLOW_MARKER in line:
                continue
            for label, pattern in PATTERNS.items():
                if pattern.search(line):
                    findings.append((path.relative_to(root).as_posix(), line_number, label))
    return findings


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    findings = scan(root)
    if findings:
        print("Privacy scan failed. Potential public-data leaks:")
        for path, line_number, label in findings:
            print(f"- {path}:{line_number}: {label}")
        print(f"Add '{ALLOW_MARKER}' only for a reviewed false positive.")
        return 1
    print("Privacy scan passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
