#!/usr/bin/env python3
"""Repository path-policy and provider-format secret gate.

The scanner checks the raw bytes of non-ignored worktree files and every
reachable Git blob, including binary blobs. It also rejects forbidden tracked
paths and opaque content in the current tree. It never prints matching text or
secret values.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath


FORBIDDEN_DIRECTORIES = {"__pycache__", "attachments", "build", "data", "dist"}
SQLITE_PATH = re.compile(r"\.(?:db|sqlite|sqlite3)(?:$|[-.])", re.IGNORECASE)
VIM_SWAP_PATH = re.compile(r"\.sw[a-p]$", re.IGNORECASE)
NANO_SAVE_PATH = re.compile(r"\.save(?:\.\d+)?$", re.IGNORECASE)
OPAQUE_OR_EXECUTABLE_SUFFIXES = {
    ".7z",
    ".bz2",
    ".dll",
    ".docm",
    ".docx",
    ".dylib",
    ".exe",
    ".gz",
    ".jar",
    ".msi",
    ".odp",
    ".ods",
    ".odt",
    ".pdf",
    ".pptm",
    ".pptx",
    ".pyd",
    ".rar",
    ".so",
    ".tar",
    ".tbz",
    ".tbz2",
    ".tgz",
    ".txz",
    ".wasm",
    ".whl",
    ".xlsm",
    ".xlsx",
    ".xz",
    ".zip",
}
EDITOR_OR_OS_NAMES = {".ds_store", "desktop.ini", "thumbs.db"}
OPAQUE_SIGNATURES: tuple[tuple[str, bytes], ...] = (
    ("7z", b"7z\xbc\xaf'\x1c"),
    ("bzip2", b"BZh"),
    ("elf", b"\x7fELF"),
    ("gzip", b"\x1f\x8b"),
    ("ole-container", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
    ("pdf", b"%PDF-"),
    ("pe", b"MZ"),
    ("rar", b"Rar!\x1a\x07"),
    ("sqlite", b"SQLite format 3\x00"),
    ("xz", b"\xfd7zXZ\x00"),
    ("zip", b"PK\x03\x04"),
    ("zip-empty", b"PK\x05\x06"),
    ("zip-spanned", b"PK\x07\x08"),
)


PATTERNS: tuple[tuple[str, re.Pattern[bytes]], ...] = (
    (
        "private-key",
        re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----"),
    ),
    ("gitlab-pat", re.compile(rb"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    (
        "github-token",
        re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b"),
    ),
    ("aws-access-key-id", re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("google-api-key", re.compile(rb"\bAIza[A-Za-z0-9_-]{35}\b")),
    ("slack-token", re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("stripe-live-secret", re.compile(rb"\bsk_live_[A-Za-z0-9]{16,}\b")),
    (
        "jwt",
        re.compile(
            rb"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"
        ),
    ),
    (
        "assigned-credential",
        re.compile(
            rb"(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|"
            rb"private[_-]?token|secret)\b\s*[:=]\s*[\"']?([^\s\"'#,;]{8,})"
        ),
    ),
)

PLACEHOLDERS = {
    b"changeme",
    b"example",
    b"placeholder",
    b"redacted",
    b"replace_me",
    b"your_token",
}


def git_bytes(*args: str, input_data: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args],
        check=True,
        input=input_data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout


def violation_reason(path: str) -> str | None:
    normalized = PurePosixPath(path)
    lower_path = path.lower()
    lower_name = normalized.name.lower()

    forbidden_component = next(
        (part for part in normalized.parts if part.lower() in FORBIDDEN_DIRECTORIES),
        None,
    )
    if forbidden_component:
        return f"forbidden directory: {forbidden_component}"

    if (
        len(normalized.parts) == 2
        and normalized.parts[0].lower() == "context"
        and normalized.suffix.lower() == ".json"
    ):
        return "raw context JSON"

    if lower_name.endswith((".pyc", ".pyo", ".pyd")):
        return "Python bytecode"

    if SQLITE_PATH.search(lower_path):
        return "SQLite runtime/backup"

    if (
        VIM_SWAP_PATH.search(lower_name)
        or NANO_SAVE_PATH.search(lower_name)
        or lower_name.endswith(("~", ".tmp", ".temp", ".bak"))
        or lower_name.startswith(".#")
        or (lower_name.startswith("#") and lower_name.endswith("#"))
    ):
        return "editor transient/backup"

    if lower_name in EDITOR_OR_OS_NAMES:
        return "OS metadata"

    if normalized.suffix.lower() in OPAQUE_OR_EXECUTABLE_SUFFIXES:
        return "opaque archive/document or executable"

    return None


def opaque_content_type(data: bytes) -> str | None:
    for content_type, signature in OPAQUE_SIGNATURES:
        if data.startswith(signature):
            return content_type
    if len(data) >= 262 and data[257:262] == b"ustar":
        return "tar"
    return None


def matched_types(data: bytes) -> set[str]:
    matches: set[str] = set()
    for finding_type, pattern in PATTERNS:
        for match in pattern.finditer(data):
            if finding_type == "assigned-credential":
                candidate = match.group(1).strip().lower()
                if candidate in PLACEHOLDERS or candidate.startswith(
                    (b"<", b"${", b"{{")
                ):
                    continue
            matches.add(finding_type)
    return matches


def redacted_path(path: str) -> str:
    """Return a printable path without provider-format values or controls."""
    redacted = path.encode("utf-8", errors="surrogateescape")
    for _, pattern in PATTERNS:
        redacted = pattern.sub(b"[REDACTED]", redacted)
    decoded = redacted.decode("utf-8", errors="backslashreplace")
    return ascii(decoded)


def worktree_findings() -> set[tuple[str, str]]:
    findings: set[tuple[str, str]] = set()
    paths = git_bytes("ls-files", "-co", "--exclude-standard", "-z").split(b"\0")
    for raw_path in paths:
        if not raw_path:
            continue
        path = raw_path.decode("utf-8", errors="surrogateescape")
        if reason := violation_reason(path):
            finding_type = "path-policy/" + re.sub(
                r"[^a-z0-9]+", "-", reason.lower()
            ).strip("-")
            findings.add((finding_type, path))
        try:
            data = Path(path).read_bytes()
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            continue
        if content_type := opaque_content_type(data):
            findings.add((f"opaque-content/{content_type}", path))
        for finding_type in matched_types(data):
            findings.add((finding_type, path))
    return findings


def history_findings() -> set[tuple[str, str]]:
    findings: set[tuple[str, str]] = set()
    object_paths: dict[str, str] = {}
    for line in git_bytes("rev-list", "--objects", "--all").splitlines():
        object_id, separator, raw_path = line.partition(b" ")
        if separator and raw_path:
            object_paths.setdefault(
                object_id.decode("ascii"),
                raw_path.decode("utf-8", errors="surrogateescape"),
            )

    object_ids = "".join(f"{object_id}\n" for object_id in object_paths).encode("ascii")
    metadata = git_bytes(
        "cat-file",
        "--batch-check=%(objectname) %(objecttype)",
        input_data=object_ids,
    )
    blob_ids = {
        line.split(b" ", 1)[0].decode("ascii")
        for line in metadata.splitlines()
        if line.endswith(b" blob")
    }

    for object_id in blob_ids:
        data = git_bytes("cat-file", "blob", object_id)
        for finding_type in matched_types(data):
            findings.add((finding_type, object_paths[object_id]))
    return findings


def main() -> int:
    current = worktree_findings()
    history = history_findings()

    for scope, findings in (("worktree", current), ("history", history)):
        for finding_type, path in sorted(findings):
            print(
                f"FINDING type={scope}/{finding_type} path={redacted_path(path)}"
            )

    total = len(current) + len(history)
    print(
        "Repository security scan completed: "
        f"worktree_findings={len(current)} history_findings={len(history)}."
    )
    if total:
        print(
            "Only finding types and redacted paths are shown; "
            "values are never printed."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
