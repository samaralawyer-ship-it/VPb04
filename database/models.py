from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from util.validators import (
    ValidationError,
    validate_title,
    validate_priority,
    validate_status,
    validate_due_date,
    validate_repeat_rule,
    validate_name,
    validate_color,
    validate_email,
    validate_attachment_kind,
)


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


@dataclass
class Task:
    title: str
    id: Optional[int] = None
    description: str = ""
    created_at: str = field(default_factory=_now)
    due_date: Optional[str] = None
    priority: str = "medium"
    status: str = "todo"
    parent_id: Optional[int] = None
    project_id: Optional[int] = None
    repeat_rule: Optional[str] = None
    is_archived: bool = False
    tag_ids: List[int] = field(default_factory=list)
    subtasks: List["Task"] = field(default_factory=list)

    def __post_init__(self):
        self.title = validate_title(self.title)
        self.priority = validate_priority(self.priority)
        self.status = validate_status(self.status)
        self.due_date = validate_due_date(self.due_date)
        self.repeat_rule = validate_repeat_rule(self.repeat_rule)

    def update_status(self, new_status: str) -> None:
        self.status = validate_status(new_status)

    def set_priority(self, new_priority: str) -> None:
        self.priority = validate_priority(new_priority)

    def add_subtask(self, subtask: "Task") -> "Task":
        subtask.parent_id = self.id
        subtask.project_id = self.project_id
        self.subtasks.append(subtask)
        return subtask

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "created_at": self.created_at,
            "due_date": self.due_date,
            "priority": self.priority,
            "status": self.status,
            "parent_id": self.parent_id,
            "project_id": self.project_id,
            "repeat_rule": self.repeat_rule,
            "is_archived": int(self.is_archived),
        }


@dataclass
class Project:
    name: str
    id: Optional[int] = None
    description: str = ""
    created_at: str = field(default_factory=_now)
    user_id: Optional[int] = None
    tasks: List[Task] = field(default_factory=list)

    def __post_init__(self):
        self.name = validate_name(self.name, "Название проекта")

    def add_task(self, task: Task) -> Task:
        task.project_id = self.id
        self.tasks.append(task)
        return task

    def remove_task(self, task: Task) -> None:
        task.project_id = None
        self.tasks = [t for t in self.tasks if t.id != task.id]

    def get_all_tasks(self) -> List[Task]:
        return self.tasks


@dataclass
class Tag:
    name: str
    id: Optional[int] = None
    color: str = "#999999"

    def __post_init__(self):
        self.name = validate_name(self.name, "Название тега")
        self.color = validate_color(self.color)

    def apply_to_task(self, task: Task) -> None:
        if self.id is not None and self.id not in task.tag_ids:
            task.tag_ids.append(self.id)

    def remove_from_task(self, task: Task) -> None:
        task.tag_ids = [tid for tid in task.tag_ids if tid != self.id]


@dataclass
class User:
    username: str
    id: Optional[int] = None
    email: str = ""
    created_at: str = field(default_factory=_now)
    projects: List[Project] = field(default_factory=list)

    def __post_init__(self):
        self.username = validate_name(self.username, "Имя пользователя")
        self.email = validate_email(self.email)

    def create_project(self, project: Project) -> Project:
        project.user_id = self.id
        self.projects.append(project)
        return project

    def get_projects(self) -> List[Project]:
        return self.projects

    def delete_project(self, project: Project) -> None:
        self.projects = [p for p in self.projects if p.id != project.id]


@dataclass
class Reminder:
    task_id: int
    id: Optional[int] = None
    remind_at: str = ""
    message: str = ""
    is_sent: bool = False
    is_cancelled: bool = False

    def __post_init__(self):
        self.remind_at = validate_due_date(self.remind_at)

    def send(self) -> str:
        self.is_sent = True
        return self.message

    def cancel(self) -> None:
        self.is_cancelled = True


@dataclass
class Attachment:
    task_id: int
    kind: str
    value: str
    id: Optional[int] = None
    comment: str = ""
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.kind = validate_attachment_kind(self.kind)
        if not self.value or not self.value.strip():
            raise ValidationError("Значение вложения не может быть пустым.")
