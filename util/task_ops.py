import shutil
from pathlib import Path
from typing import List, Optional

from config.settings import ATTACHMENTS_DIR
from database.models import Attachment, Reminder, Task
from database.storage import Storage
from util.repeat import compute_next_due
from util.validators import ValidationError


class TaskService:
    """Пакет операций с задачами: создание, редактирование, завершение
    (с генерацией повторов), удаление, подзадачи, теги, вложения."""

    def __init__(self, storage: Storage):
        self.storage = storage

    def create_task(self, **kwargs) -> Task:
        tag_ids = kwargs.pop("tag_ids", []) or []
        task = Task(**kwargs)
        task.tag_ids = list(tag_ids)
        return self.storage.save_task(task)

    def update_task(self, task: Task, **changes) -> Task:
        if "priority" in changes:
            task.set_priority(changes.pop("priority"))
        if "status" in changes:
            task.update_status(changes.pop("status"))
        for field_name, value in changes.items():
            if not hasattr(task, field_name):
                raise ValidationError(f"Неизвестное поле задачи: {field_name}")
            setattr(task, field_name, value)
        task.__post_init__()
        return self.storage.save_task(task)

    def complete_task(self, task: Task) -> Optional[Task]:
        task.update_status("done")
        self.storage.save_task(task)
        if task.repeat_rule and task.due_date:
            next_due = compute_next_due(task.due_date, task.repeat_rule)
            if next_due:
                clone = Task(
                    title=task.title, description=task.description, due_date=next_due,
                    priority=task.priority, status="todo", parent_id=task.parent_id,
                    project_id=task.project_id, repeat_rule=task.repeat_rule,
                )
                clone.tag_ids = list(task.tag_ids)
                return self.storage.save_task(clone)
        return None

    def reopen_task(self, task: Task) -> Task:
        task.update_status("todo")
        return self.storage.save_task(task)

    def delete_task(self, task: Task, hard: bool = False) -> None:
        self.storage.delete_task(task.id, hard=hard)
        if hard:
            shutil.rmtree(ATTACHMENTS_DIR / str(task.id), ignore_errors=True)

    def restore_task(self, task: Task) -> None:
        self.storage.restore_task(task.id)

    def add_subtask(self, parent: Task, title: str, **kwargs) -> Task:
        subtask = Task(title=title, parent_id=parent.id, project_id=parent.project_id, **kwargs)
        subtask = self.storage.save_task(subtask)
        parent.add_subtask(subtask)
        return subtask

    def set_tags(self, task: Task, tag_ids: List[int]) -> None:
        task.tag_ids = list(tag_ids)
        self.storage.set_task_tags(task.id, task.tag_ids)

    def add_attachment(self, task: Task, kind: str, value: str, comment: str = "") -> Attachment:
        if kind == "file":
            value = self._store_file_copy(task.id, value)
        attachment = Attachment(task_id=task.id, kind=kind, value=value, comment=comment)
        return self.storage.add_attachment(attachment)

    def delete_attachment(self, attachment: Attachment) -> None:
        if attachment.kind == "file":
            Path(attachment.value).unlink(missing_ok=True)
        self.storage.delete_attachment(attachment.id)

    @staticmethod
    def _store_file_copy(task_id: int, source_path: str) -> str:
        source = Path(source_path)
        if not source.is_file():
            raise ValidationError(f"Файл не найден: {source_path}")
        dest_dir = ATTACHMENTS_DIR / str(task_id)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / source.name
        counter = 1
        while dest.exists():
            dest = dest_dir / f"{source.stem}_{counter}{source.suffix}"
            counter += 1
        shutil.copy2(source, dest)
        return str(dest)

    def set_reminder(self, task: Task, remind_at: str, message: str = "") -> Reminder:
        existing = [r for r in self.storage.list_reminders_for_task(task.id) if not r.is_cancelled]
        for r in existing:
            r.cancel()
            self.storage.save_reminder(r)
        message = message or f"Напоминание: {task.title}"
        reminder = Reminder(task_id=task.id, remind_at=remind_at, message=message)
        return self.storage.save_reminder(reminder)

    def cancel_reminder(self, reminder: Reminder) -> None:
        reminder.cancel()
        self.storage.save_reminder(reminder)
