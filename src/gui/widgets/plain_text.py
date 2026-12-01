"""Widgets for artifact fields whose data contract is plain text."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QTextEdit, QWidget


class PlainTextLabel(QLabel):
    """A label that never auto-detects HTML/Qt rich text."""

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setTextFormat(Qt.TextFormat.PlainText)


class PlainTextEdit(QTextEdit):
    """A text editor that accepts and loads artifact values as plain text."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAcceptRichText(False)

    def setText(self, text: str) -> None:
        """Keep inherited ``setText`` callers on the plain-text boundary."""

        self.setPlainText(text)
