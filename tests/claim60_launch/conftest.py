import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def require_archived_blob():
    """Keep archive-only tests runnable where the original Git history is present."""
    root = Path(__file__).resolve().parents[2]

    def require(revision: str, path: str) -> None:
        result = subprocess.run(
            ["git", "--no-lazy-fetch", "cat-file", "-e", f"{revision}:{path}"],
            cwd=root,
            capture_output=True,
            check=False,
            timeout=10,
        )
        if result.returncode != 0:
            pytest.skip("requires an original Claim60 archived Git object")

    return require
