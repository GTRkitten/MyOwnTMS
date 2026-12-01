from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config import ATTACHMENTS_DIR
from src.database.models import Attachment, Base, UnsafeAttachmentPathError
from src.services.attachment_service import AttachmentService


def _attachment(file_path: str) -> Attachment:
    return Attachment(
        artifact_id="BUG-011226-001",
        artifact_type="bug_report",
        file_path=file_path,
        file_name="evidence.png",
        file_type="image/png",
    )


def test_attachment_path_accepts_relative_and_safe_legacy_absolute_paths(tmp_path):
    attachment_dir = ATTACHMENTS_DIR / tmp_path.name
    attachment_dir.mkdir(parents=True, exist_ok=True)
    relative_path = Path(tmp_path.name) / "relative.png"
    absolute_path = attachment_dir / "legacy.png"

    assert _attachment(str(relative_path)).get_absolute_path() == (
        ATTACHMENTS_DIR / relative_path
    ).resolve()
    assert (
        _attachment(str(absolute_path)).get_absolute_path()
        == absolute_path.resolve()
    )


@pytest.mark.parametrize("stored_kind", ["absolute", "traversal"])
def test_attachment_path_rejects_paths_outside_managed_directory(
    tmp_path, stored_kind
):
    outside_path = tmp_path / "outside.png"
    outside_path.write_bytes(b"outside")
    stored_path = (
        str(outside_path)
        if stored_kind == "absolute"
        else str(Path("..") / outside_path.name)
    )

    with pytest.raises(UnsafeAttachmentPathError, match="outside"):
        _attachment(stored_path).get_absolute_path()


def test_delete_rejects_unsafe_path_without_removing_file_or_database_row(tmp_path):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    outside_path = tmp_path / "outside.png"
    outside_path.write_bytes(b"outside")
    attachment = _attachment(str(outside_path))
    session.add(attachment)
    session.commit()
    attachment_id = attachment.id

    try:
        with pytest.raises(UnsafeAttachmentPathError, match="outside"):
            AttachmentService.delete_attachment(session, attachment_id)

        assert outside_path.read_bytes() == b"outside"
        assert session.get(Attachment, attachment_id) is not None
    finally:
        session.close()
        engine.dispose()
