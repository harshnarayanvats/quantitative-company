"""Security hygiene tests for repository configuration and secret prevention."""

import re
import subprocess
from pathlib import Path

import pytest

SECRET_PATTERNS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"BEGIN (?:RSA|OPENSSH|EC|DSA|PRIVATE) KEY"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
)


@pytest.mark.security
def test_gitignore_blocks_sensitive_and_local_artifacts(repo_root: Path) -> None:
    """Ensure .gitignore includes core secret, key, local data, and document exclusions."""
    lines = {
        line.strip()
        for line in (repo_root / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    required = {".env", ".env.*", "*.pem", "*.key", "secrets/", ".venv/", "*.pages", "*.docx"}
    missing = required - lines
    assert not missing, f"Missing required .gitignore entries: {sorted(missing)}"


@pytest.mark.security
def test_env_example_uses_safe_local_placeholders(repo_root: Path) -> None:
    """Verify .env.example binds locally, defaults to development, and holds no secrets."""
    content = (repo_root / ".env.example").read_text(encoding="utf-8")
    for pattern in SECRET_PATTERNS:
        assert pattern.search(content) is None, f"Secret-like pattern found: {pattern.pattern}"

    kv = {}
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        kv[key.strip()] = value.strip()

    assert kv.get("APP_ENV") == "development"
    assert kv.get("HOST") == "127.0.0.1"


@pytest.mark.security
def test_no_env_files_tracked_in_git(repo_root: Path) -> None:
    """Fail if any .env file other than .env.example is tracked by Git."""
    result = subprocess.run(
        ["/usr/bin/git", "ls-files"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    tracked_env_files = [
        path
        for path in result.stdout.splitlines()
        if Path(path).name.startswith(".env") and Path(path).name != ".env.example"
    ]
    assert not tracked_env_files, f"Tracked secret env files detected: {tracked_env_files}"


@pytest.mark.security
def test_tracked_files_contain_no_common_secret_patterns(repo_root: Path) -> None:
    """Baseline scan ensuring tracked text files contain no obvious credential markers."""
    result = subprocess.run(
        ["/usr/bin/git", "ls-files"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    for rel_path in result.stdout.splitlines():
        file_path = repo_root / rel_path
        if not file_path.is_file() or rel_path == "uv.lock":
            continue
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        for pattern in SECRET_PATTERNS:
            assert pattern.search(text) is None, (
                f"Potential secret pattern ({pattern.pattern}) in {rel_path}"
            )
