from __future__ import annotations

from html import unescape

from src.export.md_exporter import MDExporter, _literal_markdown_text


HOSTILE_TEXT = "<b>HTML</b> [ссылка](https://example.test) ```\r\nвторая строка"


def _test_case(**overrides):
    artifact = {
        "id": "TC-011226-001",
        "title": HOSTILE_TEXT,
        "status": HOSTILE_TEXT,
        "priority": HOSTILE_TEXT,
        "created_at": HOSTILE_TEXT,
        "updated_at": HOSTILE_TEXT,
        "preconditions": HOSTILE_TEXT,
        "steps": HOSTILE_TEXT,
        "expected_result": HOSTILE_TEXT,
        "postconditions": HOSTILE_TEXT,
        "environment": HOSTILE_TEXT,
    }
    artifact.update(overrides)
    return artifact


def _bug_report(**overrides):
    artifact = {
        "id": "BUG-011226-001",
        "title": HOSTILE_TEXT,
        "status": HOSTILE_TEXT,
        "priority": HOSTILE_TEXT,
        "severity": HOSTILE_TEXT,
        "created_at": HOSTILE_TEXT,
        "updated_at": HOSTILE_TEXT,
        "description": HOSTILE_TEXT,
        "reproduction_steps": HOSTILE_TEXT,
        "expected_result": HOSTILE_TEXT,
        "actual_result": HOSTILE_TEXT,
        "environment": HOSTILE_TEXT,
    }
    artifact.update(overrides)
    return artifact


def test_literal_markdown_text_preserves_visible_plain_text():
    encoded = _literal_markdown_text(HOSTILE_TEXT)

    assert "<b>" not in encoded
    assert "[ссылка](" not in encoded
    assert "```" not in encoded
    assert "\r" not in encoded
    assert unescape(encoded.replace("<br>", "\n")) == HOSTILE_TEXT.replace(
        "\r\n", "\n"
    )


def test_literal_markdown_text_keeps_colons_and_hyphens_readable():
    encoded = _literal_markdown_text("URL: https://example.test — BUG-011226-001")

    assert "URL:" in encoded
    assert "https&#58;" not in encoded
    assert "BUG-011226-001" in encoded
    assert "&#45;" not in encoded
    assert _literal_markdown_text("- list\n: definition").startswith("&#45; list")
    assert "<br>&#58; definition" in _literal_markdown_text("- list\n: definition")


def test_single_and_combined_exports_literalize_every_artifact_field(tmp_path):
    test_case_path = tmp_path / "test_case.md"
    bug_path = tmp_path / "bug.md"
    combined_path = tmp_path / "combined.md"

    MDExporter(str(test_case_path)).export_test_case(_test_case())
    MDExporter(str(bug_path)).export_bug_report(_bug_report())
    MDExporter(str(combined_path)).export_multiple(
        [_test_case(), _bug_report()], single_document=True
    )

    for path in (test_case_path, bug_path, combined_path):
        content = path.read_text(encoding="utf-8")
        assert HOSTILE_TEXT not in content
        assert "<b>HTML</b>" not in content
        assert "[ссылка](https://example.test)" not in content
        assert "```" not in content
        assert "&#60;b&#62;HTML&#60;&#47;b&#62;" in content
        assert "&#96;&#96;&#96;<br>вторая строка" in content


def test_markdown_export_copies_images_and_uses_only_relative_references(tmp_path):
    source_dir = tmp_path / "Users" / "alice"
    source_dir.mkdir(parents=True)
    source = source_dir / "customer-secret.png"
    source.write_bytes(b"synthetic-image")
    output = tmp_path / "portable report.md"
    attachment = {
        "file_path": str(source.resolve()),
        "file_name": source.name,
        "file_type": "image/png",
    }

    MDExporter(str(output)).export_bug_report(
        _bug_report(attachments=[attachment])
    )

    content = output.read_text(encoding="utf-8")
    copied = tmp_path / "portable report_attachments" / "attachment_001.png"
    assert str(source.resolve()) not in content
    assert source.name not in content
    assert "portable%20report_attachments/attachment_001.png" in content
    assert copied.read_bytes() == source.read_bytes()


def test_missing_attachment_does_not_leak_source_path(tmp_path):
    missing = tmp_path / "Users" / "alice" / "missing-secret.png"
    output = tmp_path / "report.md"

    MDExporter(str(output)).export_bug_report(
        _bug_report(
            attachments=[
                {
                    "file_path": str(missing.resolve()),
                    "file_name": missing.name,
                    "file_type": "image/png",
                }
            ]
        )
    )

    content = output.read_text(encoding="utf-8")
    assert str(missing.resolve()) not in content
    assert missing.name not in content
    assert "Вложение 1 недоступно." in content
