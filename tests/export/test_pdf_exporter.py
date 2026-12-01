import base64
from pathlib import Path

import pytest
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph

from src.export import pdf_exporter
from src.export.pdf_exporter import PDFExporter, _literal_paragraph_text


HOSTILE_TEXT = (
    'Кириллица &amp; <b>жирный</b>\r\n'
    '<a href="https://example.invalid/secret">ссылка</a> '
    '<img src="/outside/temporary-directory.png"/> &unknown; <broken'
)


@pytest.fixture(autouse=True)
def use_builtin_pdf_font(monkeypatch):
    # Linux CI does not have the Windows fonts selected by the legacy exporter.
    monkeypatch.setattr(pdf_exporter, "FONT_NAME", "Helvetica")


def _test_case(**changes):
    artifact = {
        "id": "TC-301126-001",
        "title": "Обычный тест-кейс",
        "status": "Активный",
        "priority": "Высокий",
        "created_at": "2026-11-30",
        "updated_at": "2026-11-30",
        "preconditions": "Первая строка\nВторая строка",
        "steps": "1. Открыть\n2. Проверить",
        "expected_result": "Успех",
        "postconditions": "Нет",
        "environment": "Windows 11",
    }
    artifact.update(changes)
    return artifact


def _bug_report(**changes):
    artifact = {
        "id": "BUG-301126-001",
        "title": "Обычный дефект",
        "status": "Открыт",
        "priority": "Высокий",
        "severity": "Major",
        "created_at": "2026-11-30",
        "updated_at": "2026-11-30",
        "description": "Описание",
        "reproduction_steps": "1. Открыть\n2. Повторить",
        "expected_result": "Ожидаемый",
        "actual_result": "Фактический",
        "environment": "Windows 11",
        "attachments": [],
    }
    artifact.update(changes)
    return artifact


def test_literal_boundary_preserves_text_and_line_breaks():
    encoded = _literal_paragraph_text(HOSTILE_TEXT)
    paragraph = Paragraph(encoded, getSampleStyleSheet()["BodyText"])

    assert encoded == (
        'Кириллица &amp;amp; &lt;b&gt;жирный&lt;/b&gt;<br/>'
        '&lt;a href="https://example.invalid/secret"&gt;ссылка&lt;/a&gt; '
        '&lt;img src="/outside/temporary-directory.png"/&gt; '
        '&amp;unknown; &lt;broken'
    )
    # ReportLab's text-only accessor omits visual line-break markers; the
    # trusted <br/> above is what preserves them in the rendered document.
    assert paragraph.getPlainText() == HOSTILE_TEXT.replace("\r\n", "")


def test_single_exports_render_hostile_fields_without_resource_access(
    tmp_path, monkeypatch
):
    resource_reads = []

    def reject_resource_read(name, *args, **kwargs):
        resource_reads.append(name)
        raise AssertionError(f"unexpected external resource read: {name}")

    monkeypatch.setattr("reportlab.lib.utils.open_for_read", reject_resource_read)
    test_case_path = tmp_path / "test-case.pdf"
    bug_path = tmp_path / "bug.pdf"

    PDFExporter(str(test_case_path)).export_test_case(
        _test_case(
            title=HOSTILE_TEXT,
            preconditions=HOSTILE_TEXT,
            steps=HOSTILE_TEXT,
            expected_result=HOSTILE_TEXT,
            postconditions=HOSTILE_TEXT,
            environment=HOSTILE_TEXT,
        )
    )
    PDFExporter(str(bug_path)).export_bug_report(
        _bug_report(
            id=HOSTILE_TEXT,
            description=HOSTILE_TEXT,
            reproduction_steps=HOSTILE_TEXT,
            expected_result=HOSTILE_TEXT,
            actual_result=HOSTILE_TEXT,
            environment=HOSTILE_TEXT,
        )
    )

    assert resource_reads == []
    assert test_case_path.read_bytes().startswith(b"%PDF-")
    assert bug_path.read_bytes().startswith(b"%PDF-")


def test_combined_export_is_literal_safe_and_keeps_normal_multiline_content(
    tmp_path, monkeypatch
):
    resource_reads = []

    def reject_resource_read(name, *args, **kwargs):
        resource_reads.append(name)
        raise AssertionError(f"unexpected external resource read: {name}")

    monkeypatch.setattr("reportlab.lib.utils.open_for_read", reject_resource_read)
    output = tmp_path / "combined.pdf"
    artifacts = [
        _test_case(id=HOSTILE_TEXT, steps=f"Обычный шаг\n{HOSTILE_TEXT}"),
        _bug_report(description=HOSTILE_TEXT, reproduction_steps=HOSTILE_TEXT),
    ]

    result = PDFExporter(str(output)).export_multiple(
        artifacts, single_document=True
    )

    assert result == [str(output)]
    assert resource_reads == []
    assert output.read_bytes().startswith(b"%PDF-")


def test_attachment_image_still_uses_explicit_temporary_path(tmp_path):
    image_path = tmp_path / "pixel.png"
    image_path.write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
    )
    output = tmp_path / "attachment.pdf"
    attachment = {
        "file_type": "image/png",
        "file_path": str(image_path),
        "file_name": "pixel.png",
    }

    PDFExporter(str(output)).export_bug_report(
        _bug_report(attachments=[attachment])
    )

    assert output.read_bytes().startswith(b"%PDF-")
    assert Path(attachment["file_path"]).parent == tmp_path
