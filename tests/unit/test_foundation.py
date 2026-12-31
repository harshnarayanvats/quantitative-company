"""Baseline foundation tests ensuring packaging and runtime consistency."""

import re
import sys
import tomllib
from pathlib import Path

import qc_platform

SEMVER_PATTERN = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")


def test_package_version_is_valid_semver() -> None:
    """Verify the package exposes a valid SemVer version string."""
    assert SEMVER_PATTERN.match(qc_platform.__version__)


def test_package_version_matches_pyproject(repo_root: Path) -> None:
    """Prevent version drift between pyproject.toml and qc_platform.__version__."""
    pyproject_data = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    declared_version = pyproject_data["project"]["version"]
    assert qc_platform.__version__ == declared_version


def test_runtime_python_matches_supported_range(repo_root: Path) -> None:
    """Confirm tests run under the pinned Python 3.12 minor version."""
    assert sys.version_info[:2] == (3, 12)
    pinned = (repo_root / ".python-version").read_text(encoding="utf-8").strip()
    assert pinned == "3.12"
