import subprocess
import sys
from pathlib import Path


def test_public_repository_has_no_private_project_residue() -> None:
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/privacy_scan.py"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "Privacy scan passed" in result.stdout
