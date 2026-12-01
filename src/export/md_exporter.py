"""Экспорт plain-text полей артефактов в переносимый Markdown."""

from __future__ import annotations

import shutil
import string
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import quote


_IMAGE_SUFFIXES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
}

# Keeping these characters literal inside a line makes generated Markdown
# readable even in viewers that do not decode numeric HTML entities. At the
# start of a line they remain encoded because some Markdown dialects assign
# structural meaning to them.
_READABLE_INLINE_PUNCTUATION = frozenset({":", "-"})


def _literal_markdown_text(value: Any) -> str:
    """Encode a plain-text field so Markdown renders it literally.

    HTML entities are resolved after Markdown parsing, so encoding
    Markdown-sensitive ASCII punctuation prevents artifact text from becoming
    Markdown or raw HTML while retaining the original visible characters.
    Colons and hyphens inside a line stay readable in the source. Newlines are
    normalized and represented only by exporter-controlled ``<br>`` elements.
    """

    text = "" if value is None else str(value)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    encoded = "".join(
        character
        if character in _READABLE_INLINE_PUNCTUATION
        and index > 0
        and normalized[index - 1] != "\n"
        else f"&#{ord(character)};"
        if character in string.punctuation
        else character
        for index, character in enumerate(normalized)
    )
    return encoded.replace("\n", "<br>")


class MDExporter:
    """Экспортер plain-text артефактов в Markdown формат."""

    def __init__(self, output_path: str):
        self.output_path = output_path
        self._attachment_counter = 0

    def export_test_case(self, test_case: Dict[str, Any]) -> str:
        """Экспортирует один тест-кейс."""

        self._start_document()
        self._write(self._render_test_case(test_case))
        return self.output_path

    def export_bug_report(self, bug_report: Dict[str, Any]) -> str:
        """Экспортирует один баг-репорт."""

        self._start_document()
        self._write(self._render_bug_report(bug_report))
        return self.output_path

    def export_multiple(
        self,
        artifacts: List[Dict[str, Any]],
        single_document: bool = True,
    ) -> List[str]:
        """Экспортирует артефакты в один или несколько документов."""

        if single_document:
            return [self._export_combined(artifacts)]

        paths = []
        base_path = Path(self.output_path)
        output_dir = base_path if base_path.is_dir() else base_path.parent

        for artifact in artifacts:
            if "steps" in artifact:
                output = str(output_dir / f"{artifact['id']}_test_case.md")
                MDExporter(output).export_test_case(artifact)
            else:
                output = str(output_dir / f"{artifact['id']}_bug_report.md")
                MDExporter(output).export_bug_report(artifact)
            paths.append(output)

        return paths

    def _export_combined(self, artifacts: List[Dict[str, Any]]) -> str:
        """Экспортирует все артефакты в один документ."""

        self._start_document()
        rendered = ["# Отчет о дефектах\n"]
        for artifact in artifacts:
            rendered.append(
                self._render_test_case(artifact)
                if "steps" in artifact
                else self._render_bug_report(artifact)
            )
        self._write("\n---\n\n".join(rendered))
        return self.output_path

    def _start_document(self) -> None:
        self._attachment_counter = 0

    def _write(self, content: str) -> None:
        with open(self.output_path, "w", encoding="utf-8") as output_file:
            output_file.write(content)

    @staticmethod
    def _metadata(fields: tuple[tuple[str, Any], ...]) -> str:
        return "".join(
            f"**{label}:** {_literal_markdown_text(value)}  \n"
            for label, value in fields
        )

    def _render_test_case(self, test_case: Dict[str, Any]) -> str:
        literal = _literal_markdown_text
        parts = [
            f"# Тест-кейс: {literal(test_case['title'])}\n\n",
            self._metadata(
                (
                    ("ID", test_case["id"]),
                    ("Статус", test_case["status"]),
                    ("Приоритет", test_case["priority"]),
                    ("Создан", test_case["created_at"]),
                    ("Обновлен", test_case["updated_at"]),
                )
            ),
            "\n---\n\n",
        ]
        self._append_optional_section(parts, "Предусловия", test_case.get("preconditions"))
        self._append_section(parts, "Шаги", test_case["steps"])
        self._append_section(parts, "Ожидаемый результат", test_case["expected_result"])
        self._append_optional_section(parts, "Постусловия", test_case.get("postconditions"))
        self._append_optional_section(parts, "Окружение", test_case.get("environment"))
        parts.append(self._render_attachments(test_case.get("attachments", [])))
        return "".join(parts).rstrip() + "\n"

    def _render_bug_report(self, bug_report: Dict[str, Any]) -> str:
        literal = _literal_markdown_text
        parts = [
            f"# {literal(bug_report['id'])}\n\n",
            self._metadata(
                (
                    ("Заголовок", bug_report["title"]),
                    ("Статус", bug_report["status"]),
                    ("Приоритет", bug_report["priority"]),
                    ("Серьезность", bug_report["severity"]),
                    ("Создан", bug_report["created_at"]),
                    ("Обновлен", bug_report["updated_at"]),
                )
            ),
            "\n---\n\n",
        ]
        self._append_optional_section(parts, "Описание", bug_report.get("description"))
        self._append_section(parts, "Шаги воспроизведения", bug_report["reproduction_steps"])
        self._append_section(parts, "Ожидаемый результат", bug_report["expected_result"])
        self._append_section(parts, "Фактический результат", bug_report["actual_result"])
        self._append_optional_section(parts, "Окружение", bug_report.get("environment"))
        parts.append(self._render_attachments(bug_report.get("attachments", [])))
        return "".join(parts).rstrip() + "\n"

    @staticmethod
    def _append_section(parts: List[str], heading: str, value: Any) -> None:
        parts.append(
            f"## {heading}\n\n{_literal_markdown_text(value)}\n\n---\n\n"
        )

    @classmethod
    def _append_optional_section(
        cls,
        parts: List[str],
        heading: str,
        value: Any,
    ) -> None:
        if value:
            cls._append_section(parts, heading, value)

    def _render_attachments(self, attachments: List[Dict[str, Any]]) -> str:
        images = [
            attachment
            for attachment in attachments
            if attachment.get("file_type") in _IMAGE_SUFFIXES
        ]
        if not images:
            return ""

        parts = ["## Вложения\n\n"]
        for figure_number, attachment in enumerate(images, 1):
            reference = self._copy_attachment(attachment)
            if reference is None:
                parts.append(f"Вложение {figure_number} недоступно.\n\n")
                continue
            parts.append(
                "<center>\n\n"
                f"![Рис. {figure_number}]({reference})\n\n"
                f"Рис. {figure_number}\n\n"
                "</center>\n\n"
            )
        return "".join(parts)

    def _copy_attachment(self, attachment: Dict[str, Any]) -> str | None:
        source = Path(str(attachment.get("file_path", "")))
        if not source.is_file():
            return None

        suffix = _IMAGE_SUFFIXES[attachment["file_type"]]
        self._attachment_counter += 1
        output_path = Path(self.output_path)
        assets_dir = output_path.with_name(f"{output_path.stem}_attachments")
        destination = assets_dir / f"attachment_{self._attachment_counter:03d}{suffix}"
        try:
            assets_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        except OSError:
            return None

        relative = destination.relative_to(output_path.parent)
        return quote(relative.as_posix(), safe="/")
