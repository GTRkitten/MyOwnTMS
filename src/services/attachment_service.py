"""
Сервис для работы с вложениями (файлами)
"""
import json
import shutil
from pathlib import Path
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from src.database.models import Attachment
from src.config import ATTACHMENTS_DIR, ALLOWED_FILE_TYPES


class AttachmentService:
    """Сервис для работы с вложениями"""
    
    @staticmethod
    def add_attachment(session: Session, 
                       artifact_id: str,
                       artifact_type: str,
                       file_path: str,
                       file_name: str) -> Optional[Attachment]:
        """
        Добавляет вложение к артефакту
        
        Args:
            session: Сессия БД
            artifact_id: ID артефакта
            artifact_type: Тип ('test_case' или 'bug_report')
            file_path: Путь к исходному файлу
            file_name: Имя файла
            
        Returns:
            Объект Attachment или None при ошибке
        """
        # Проверяем тип файла
        file_ext = Path(file_name).suffix.lower()
        if file_ext not in ALLOWED_FILE_TYPES:
            raise ValueError(f"Тип файла {file_ext} не поддерживается")
        
        # Создаем уникальное имя файла
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_name = f"{timestamp}_{file_name}"
        dest_path = ATTACHMENTS_DIR / unique_name
        
        # Копируем файл
        try:
            shutil.copy2(file_path, dest_path)
        except Exception as e:
            raise IOError(f"Ошибка копирования файла: {e}")
        
        # Создаем запись в БД с относительным путем
        attachment = Attachment(
            artifact_id=artifact_id,
            artifact_type=artifact_type,
            file_path=unique_name,  # Относительный путь
            file_name=file_name,
            file_type=ALLOWED_FILE_TYPES[file_ext],
            test_case_id=artifact_id if artifact_type == 'test_case' else None,
            bug_report_id=artifact_id if artifact_type == 'bug_report' else None
        )
        
        session.add(attachment)
        session.commit()
        session.refresh(attachment)
        
        return attachment
    
    @staticmethod
    def get_attachments(session: Session, artifact_id: str, artifact_type: str) -> List[Attachment]:
        """Получает список вложений для артефакта"""
        return session.query(Attachment).filter(
            Attachment.artifact_id == artifact_id,
            Attachment.artifact_type == artifact_type
        ).order_by(Attachment.created_at).all()
    
    @staticmethod
    def get_attachments_for_export(session: Session, artifact_id: str, artifact_type: str) -> List[dict]:
        """
        Получает вложения с внутренними source paths для чтения экспортёрами.

        ``file_path`` нужен экспортёрам только для чтения изображения (Markdown
        копирует его рядом с отчётом). Абсолютный путь нельзя сериализовать в
        переносимый документ.
        
        Returns:
            Список словарей с метаданными и source path вложения.
        """
        attachments = session.query(Attachment).filter(
            Attachment.artifact_id == artifact_id,
            Attachment.artifact_type == artifact_type
        ).order_by(Attachment.created_at).all()
        
        result = []
        for att in attachments:
            result.append({
                'id': att.id,
                'file_path': str(att.get_absolute_path()),
                'file_name': att.file_name,
                'file_type': att.file_type
            })
        
        return result
    
    @staticmethod
    def delete_attachment(session: Session, attachment_id: int) -> bool:
        """Удаляет вложение"""
        attachment = session.query(Attachment).filter(Attachment.id == attachment_id).first()
        if not attachment:
            return False

        # Fail before changing the binding or DB row when a persisted path is
        # outside the managed directory. Revalidate again immediately before
        # unlinking to avoid trusting a path resolved earlier in the workflow.
        file_path = attachment.get_absolute_path()
        if file_path.exists():
            try:
                attachment.get_absolute_path().unlink()
            except OSError:
                pass  # Игнорируем ошибки удаления файла

        # Preserve an exact, durable removal intent before ON DELETE CASCADE
        # removes the upload binding. Sync can then remove only this Markdown
        # entry while retaining unrelated remote attachment edits.
        for upload_binding in tuple(attachment.gitlab_bindings):
            binding = upload_binding.gitlab_binding
            markdown = upload_binding.remote_markdown
            if (
                binding is None
                or not markdown
                or upload_binding.uploaded_at is None
                or not binding.base_snapshot
            ):
                continue
            try:
                snapshot = json.loads(binding.base_snapshot)
            except (TypeError, ValueError):
                continue
            if not isinstance(snapshot, dict):
                continue
            attachments = snapshot.get("attachments")
            if not isinstance(attachments, list):
                continue
            if markdown not in attachments:
                continue
            pending = snapshot.setdefault("pending_attachment_removals", [])
            if not isinstance(pending, list):
                continue
            if markdown not in pending:
                pending.append(markdown)
            binding.base_snapshot = json.dumps(
                snapshot,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            binding.sync_state = "local_changed"
        
        # Удаляем запись из БД
        session.delete(attachment)
        session.commit()
        
        return True
    
    @staticmethod
    def get_attachment_by_id(session: Session, attachment_id: int) -> Optional[Attachment]:
        """Получает вложение по ID"""
        return session.query(Attachment).filter(Attachment.id == attachment_id).first()
