from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.scan_secrets import (
    matched_types,
    opaque_content_type,
    redacted_path,
    violation_reason,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SECRET_SCRIPT = REPOSITORY_ROOT / "scripts" / "scan_secrets.py"
SYNTHETIC_GITLAB_TOKEN = "glpat-" + "SYNTHETICX0123456789"


def _git(repository: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repository,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _run(script: Path, repository: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script)],
        cwd=repository,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@pytest.fixture
def synthetic_repository(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.name", "Synthetic Test")
    _git(tmp_path, "config", "user.email", "synthetic@example.invalid")
    return tmp_path


@pytest.mark.parametrize(
    "path",
    [
        "docs/.brief.md.swp",
        "docs/brief.md.swo",
        "docs/brief.md.save",
        "docs/brief.md.save.1",
        "docs/brief.md~",
        "docs/.#brief.md",
        "docs/#brief.md#",
        "docs/brief.md.tmp",
        ".DS_Store",
    ],
)
def test_hygiene_classifies_editor_and_os_artifacts(path: str):
    assert violation_reason(path) is not None


@pytest.mark.parametrize(
    "path",
    [
        "docs/.brief.md.swp",
        "docs/brief.md.save.1",
        "docs/brief.md~",
        "docs/.#brief.md",
        "docs/#brief.md#",
        "docs/brief.md.tmp",
        ".DS_Store",
    ],
)
def test_gitignore_covers_editor_and_os_artifacts(path: str):
    result = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", "--", path],
        cwd=REPOSITORY_ROOT,
        check=False,
    )

    assert result.returncode == 0


@pytest.mark.parametrize("path", ["release.zip", "docs/report.pdf", "bin/tool.exe"])
def test_hygiene_rejects_opaque_or_executable_tracked_types(path: str):
    assert violation_reason(path) == "opaque archive/document or executable"


def test_hygiene_cli_rejects_tracked_vim_swap(synthetic_repository: Path):
    swap = synthetic_repository / ".notes.md.swp"
    swap.write_bytes(b"synthetic swap fixture")
    _git(synthetic_repository, "add", swap.name)

    result = _run(SECRET_SCRIPT, synthetic_repository)

    assert result.returncode == 1
    assert "path-policy/editor-transient-backup" in result.stdout
    assert swap.name in result.stdout


def test_unified_gate_redacts_credential_like_forbidden_filename(
    synthetic_repository: Path,
):
    fixture_name = f"{SYNTHETIC_GITLAB_TOKEN}.tmp"
    (synthetic_repository / fixture_name).write_text("synthetic", encoding="utf-8")
    _git(synthetic_repository, "add", fixture_name)

    result = _run(SECRET_SCRIPT, synthetic_repository)
    combined_output = result.stdout + result.stderr

    assert result.returncode == 1
    assert "path-policy/editor-transient-backup" in result.stdout
    assert "[REDACTED]" in result.stdout
    assert SYNTHETIC_GITLAB_TOKEN not in combined_output


def test_secret_scan_finds_binary_fixture_and_never_prints_value(
    synthetic_repository: Path,
):
    fixture = synthetic_repository / "fixture.bin"
    fixture.write_bytes(b"\x00binary-prefix\xff" + SYNTHETIC_GITLAB_TOKEN.encode())
    _git(synthetic_repository, "add", fixture.name)
    _git(synthetic_repository, "commit", "-qm", "synthetic fixture")

    result = _run(SECRET_SCRIPT, synthetic_repository)
    combined_output = result.stdout + result.stderr

    assert result.returncode == 1
    assert "worktree/gitlab-pat" in result.stdout
    assert "history/gitlab-pat" in result.stdout
    assert "fixture.bin" in result.stdout
    assert SYNTHETIC_GITLAB_TOKEN not in combined_output


def test_path_redaction_cannot_echo_a_credential_from_a_filename():
    sensitive_path = f"fixtures/{SYNTHETIC_GITLAB_TOKEN}.txt"

    rendered = redacted_path(sensitive_path)

    assert SYNTHETIC_GITLAB_TOKEN not in rendered
    assert "[REDACTED]" in rendered


def test_binary_bytes_are_not_skipped():
    data = b"\x00\xff" + SYNTHETIC_GITLAB_TOKEN.encode()

    assert matched_types(data) == {"gitlab-pat"}


def test_renamed_opaque_container_is_detected_by_content():
    assert opaque_content_type(b"PK\x03\x04synthetic zip") == "zip"


def test_ci_runs_unified_repository_security_gate():
    ci_config = (REPOSITORY_ROOT / ".gitlab-ci.yml").read_text(encoding="utf-8")

    assert "repository-security:" in ci_config
    assert "python3 scripts/scan_secrets.py" in ci_config
