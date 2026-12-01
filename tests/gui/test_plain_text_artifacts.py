from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database.models import Base, BugReport, TestCase
from src.gui.widgets.artifact_detail_dialog import ArtifactDetailDialog
from src.gui.widgets.bug_report_dialog import BugReportDialog
from src.gui.widgets.test_case_dialog import TestCaseDialog


PLAIN_TEXT = "<b>HTML</b> [ссылка](https://example.test) ```\nвторая строка"


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    database_session = sessionmaker(bind=engine)()
    try:
        yield database_session
    finally:
        database_session.close()
        engine.dispose()


def test_bug_report_plain_text_survives_edit_and_detail_cycle(qtbot, session):
    artifact = BugReport(
        id="BUG-011226-001",
        title="<b>Заголовок</b> [ссылка](https://example.test) ```",
        description=PLAIN_TEXT,
        reproduction_steps=PLAIN_TEXT,
        expected_result=PLAIN_TEXT,
        actual_result=PLAIN_TEXT,
        environment=PLAIN_TEXT,
        priority="Высокий",
        severity="Мажорный",
        status="Новый",
    )
    session.add(artifact)
    session.commit()

    editor = BugReportDialog(session, artifact.id)
    qtbot.addWidget(editor)
    for widget in (
        editor.description_input,
        editor.reproduction_steps_input,
        editor.expected_result_input,
        editor.actual_result_input,
        editor.environment_input,
    ):
        assert not widget.acceptRichText()
        assert widget.toPlainText() == PLAIN_TEXT
        assert "&lt;b&gt;HTML&lt;/b&gt;" in widget.toHtml()
    assert editor._save_local()

    session.expire_all()
    stored = session.get(BugReport, artifact.id)
    assert stored.description == PLAIN_TEXT
    assert stored.reproduction_steps == PLAIN_TEXT
    assert stored.expected_result == PLAIN_TEXT
    assert stored.actual_result == PLAIN_TEXT
    assert stored.environment == PLAIN_TEXT

    detail = ArtifactDetailDialog(session, artifact.id, "bug_report")
    qtbot.addWidget(detail)
    assert detail.title_label.text() == artifact.title
    assert detail.title_label.textFormat() == Qt.TextFormat.PlainText
    assert detail.description_label.text() == PLAIN_TEXT
    assert detail.description_label.textFormat() == Qt.TextFormat.PlainText
    assert detail.reproduction_steps_label.toPlainText() == PLAIN_TEXT


def test_test_case_plain_text_survives_edit_and_detail_cycle(qtbot, session):
    artifact = TestCase(
        id="TC-011226-001",
        title="<b>Заголовок</b> [ссылка](https://example.test) ```",
        preconditions=PLAIN_TEXT,
        steps=PLAIN_TEXT,
        expected_result=PLAIN_TEXT,
        postconditions=PLAIN_TEXT,
        environment=PLAIN_TEXT,
        priority="Средний",
        status="Готов",
    )
    session.add(artifact)
    session.commit()

    editor = TestCaseDialog(session, artifact.id)
    qtbot.addWidget(editor)
    for widget in (
        editor.preconditions_input,
        editor.steps_input,
        editor.expected_result_input,
        editor.postconditions_input,
        editor.environment_input,
    ):
        assert not widget.acceptRichText()
        assert widget.toPlainText() == PLAIN_TEXT
    editor.save_artifact()

    session.expire_all()
    stored = session.get(TestCase, artifact.id)
    assert stored.preconditions == PLAIN_TEXT
    assert stored.steps == PLAIN_TEXT
    assert stored.expected_result == PLAIN_TEXT
    assert stored.postconditions == PLAIN_TEXT
    assert stored.environment == PLAIN_TEXT

    detail = ArtifactDetailDialog(session, artifact.id, "test_case")
    qtbot.addWidget(detail)
    assert detail.title_label.text() == artifact.title
    assert detail.title_label.textFormat() == Qt.TextFormat.PlainText
    assert detail.preconditions_label.text() == PLAIN_TEXT
    assert detail.preconditions_label.textFormat() == Qt.TextFormat.PlainText
    assert detail.steps_label.toPlainText() == PLAIN_TEXT
