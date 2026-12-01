"""Safe identity checks for GitLab Issue and Work Item web URLs."""

from __future__ import annotations

from urllib.parse import urlsplit


def _origin(url: str) -> tuple[str, str, int] | None:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except (TypeError, ValueError):
        return None
    if not parsed.scheme or not parsed.hostname:
        return None
    scheme = parsed.scheme.lower()
    default_port = 443 if scheme == "https" else 80
    return scheme, parsed.hostname.lower(), port or default_port


def same_origin(left: str, right: str) -> bool:
    """Return whether both URLs have the same valid scheme, host, and port."""

    left_origin = _origin(left)
    return left_origin is not None and left_origin == _origin(right)


def is_safe_issue_web_url(
    url: str,
    *,
    project_web_url: str,
    issue_iid: int,
    expected_origin: str,
) -> bool:
    """Validate one exact project Issue/Work Item URL without following it."""

    if (
        isinstance(issue_iid, bool)
        or not isinstance(issue_iid, int)
        or issue_iid <= 0
    ):
        return False
    try:
        parsed = urlsplit(url)
        project = urlsplit(project_web_url)
        # Accessing ``port`` rejects malformed authorities such as ``host:bad``.
        parsed.port
        project.port
    except (TypeError, ValueError):
        return False

    if (
        not same_origin(url, expected_origin)
        or not same_origin(project_web_url, expected_origin)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or project.username is not None
        or project.password is not None
        or project.query
        or project.fragment
    ):
        return False

    project_path = project.path.rstrip("/")
    expected_paths = {
        f"{project_path}/-/issues/{issue_iid}",
        f"{project_path}/-/work_items/{issue_iid}",
    }
    return parsed.path.rstrip("/") in expected_paths
