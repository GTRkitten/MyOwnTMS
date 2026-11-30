import pytest

from src.services.gitlab_issue_url import is_safe_issue_web_url


PROJECT_URL = "https://gitlab.internal/customers/project-a"
ORIGIN = "https://gitlab.internal"


@pytest.mark.parametrize("route", ["issues", "work_items"])
def test_accepts_exact_issue_and_work_item_routes(route):
    assert is_safe_issue_web_url(
        f"{PROJECT_URL}/-/{route}/7",
        project_web_url=PROJECT_URL,
        issue_iid=7,
        expected_origin=ORIGIN,
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://external.example/customers/project-a/-/work_items/7",
        "https://gitlab.internal/customers/project-b/-/work_items/7",
        "https://gitlab.internal/customers/project-a/-/work_items/8",
        "https://gitlab.internal/customers/project-a/-/work_items/7/extra",
        "https://user@gitlab.internal/customers/project-a/-/work_items/7",
        "https://gitlab.internal/customers/project-a/-/work_items/7?token=x",
        "https://gitlab.internal/customers/project-a/-/work_items/7#fragment",
    ],
)
def test_rejects_url_outside_exact_issue_identity(url):
    assert not is_safe_issue_web_url(
        url,
        project_web_url=PROJECT_URL,
        issue_iid=7,
        expected_origin=ORIGIN,
    )
