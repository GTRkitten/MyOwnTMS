import base64
import importlib
import logging
from pathlib import Path

import pytest
from docx import Document

from src.export import docx_exporter, pdf_exporter


PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8A"
    "AQUBAScY42YAAAAASUVORK5CYII="
)


def _bug_report(attachment):
    return {
        "id": "BUG-011226-001",
        "title": "Содержимое клиента не должно попасть в журнал",
        "status": "Открыт",
        "priority": "Высокий",
        "severity": "Major",
        "created_at": "2026-12-01",
        "updated_at": "2026-12-01",
        "description": "Описание",
        "reproduction_steps": "1. Открыть",
        "expected_result": "Ожидаемый",
        "actual_result": "Фактический",
        "environment": "Windows 11",
        "attachments": [attachment],
    }


def _exporter_cases(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf_exporter, "FONT_NAME", "Helvetica")
    return [
        (
            "src.export.pdf_exporter",
            pdf_exporter.PDFExporter,
            tmp_path / "result.pdf",
        ),
        (
            "src.export.docx_exporter",
            docx_exporter.DOCXExporter,
            tmp_path / "result.docx",
        ),
    ]


def _messages(caplog, logger_name):
    return "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name == logger_name
    )


def test_exporter_imports_do_not_configure_root_logging(monkeypatch):
    calls = []
    root_logger = logging.getLogger()
    original_level = root_logger.level
    original_handlers = tuple(root_logger.handlers)

    monkeypatch.setattr(
        logging,
        "basicConfig",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    importlib.reload(pdf_exporter)
    importlib.reload(docx_exporter)

    assert calls == []
    assert root_logger.level == original_level
    assert tuple(root_logger.handlers) == original_handlers


@pytest.mark.parametrize("combined", [False, True])
def test_success_logs_do_not_disclose_attachment_data(
    tmp_path, monkeypatch, caplog, combined
):
    sensitive_name = "customer-contract-Acme.png"
    sensitive_path = tmp_path / "Users" / "Alice" / sensitive_name
    sensitive_path.parent.mkdir(parents=True)
    sensitive_path.write_bytes(PNG_BYTES)
    attachment = {
        "file_type": "image/png",
        "file_path": str(sensitive_path),
        "file_name": sensitive_name,
    }

    for logger_name, exporter_type, output_path in _exporter_cases(
        tmp_path, monkeypatch
    ):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger=logger_name):
            exporter = exporter_type(str(output_path))
            if combined:
                exporter.export_multiple([_bug_report(attachment)], single_document=True)
            else:
                exporter.export_bug_report(_bug_report(attachment))

        messages = _messages(caplog, logger_name)
        assert "вложения 1" in messages
        assert str(sensitive_path) not in messages
        assert sensitive_name not in messages
        assert "Содержимое клиента" not in messages


@pytest.mark.parametrize("combined", [False, True])
def test_file_errors_log_only_safe_stage_and_error_type(
    tmp_path, monkeypatch, caplog, combined
):
    sensitive_name = "customer-secret-screenshot.png"
    sensitive_path = tmp_path / "Users" / "Alice" / sensitive_name
    attachment = {
        "file_type": "image/png",
        "file_path": str(sensitive_path),
        "file_name": sensitive_name,
    }

    for logger_name, exporter_type, output_path in _exporter_cases(
        tmp_path, monkeypatch
    ):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger=logger_name):
            exporter = exporter_type(str(output_path))
            if combined:
                exporter.export_multiple([_bug_report(attachment)], single_document=True)
            else:
                exporter.export_bug_report(_bug_report(attachment))

        messages = _messages(caplog, logger_name)
        assert "Не удалось загрузить изображение вложения 1" in messages
        assert "тип ошибки:" in messages
        assert str(sensitive_path) not in messages
        assert sensitive_name not in messages
        assert "Содержимое клиента" not in messages

        if output_path.suffix == ".docx":
            visible_text = "\n".join(
                paragraph.text for paragraph in Document(output_path).paragraphs
            )
            assert "Не удалось загрузить изображение вложения 1." in visible_text
            assert str(sensitive_path) not in visible_text
            assert sensitive_name not in visible_text
