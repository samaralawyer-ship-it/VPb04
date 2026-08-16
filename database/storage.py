import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from config.settings import BACKUP_DIR, DB_PATH
from database.models import Task, Project, Tag, User, Reminder, Attachment


class Storage:
    """Единая точка доступа к SQLite. Отвечает за сохранение, загрузку и
    удаление всех сущностей приложения."""

    def __init__(self, conn: sqlite3.Connection, db_path=DB_PATH):
        self.conn = conn
        self.db_path = Path(db_path)

    # ------------------------------------------------------------------ #
    # Users
    # ------------------------------------------------------------------ #
    def get_or_create_default_user(self) -> User:
        row = self.conn.execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()
        if row:
            return self._load_user_from_row(row)
        user = User(username="Пользователь", email="")
        return self.save_user(user)

    def save_user(self, user: User) -> User:
        if user.id is None:
            cur = self.conn.execute(
                "INSERT INTO users (username, email, created_at) VALUES (?, ?, ?)",
                (user.username, user.email, user.created_at),
            )
            user.id = cur.lastrowid
        else:
            self.conn.execute(
                "UPDATE users SET username = ?, email = ? WHERE id = ?",
                (user.username, user.email, user.id),
            )
        self.conn.commit()
        return user

    def load_user(self, user_id: int) -> Optional[User]:
        row = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return None
        return self._load_user_from_row(row)

    def _load_user_from_row(self, row) -> User:
        user = User(
            id=row["id"], username=row["username"], email=row["email"] or "",
            created_at=row["created_at"],
        )
        user.projects = self.list_projects(user_id=user.id)
        return user

    # ------------------------------------------------------------------ #
    # Projects
    # ------------------------------------------------------------------ #
    def save_project(self, project: Project) -> Project:
        if project.id is None:
            cur = self.conn.execute(
                "INSERT INTO projects (user_id, name, description, created_at) "
                "VALUES (?, ?, ?, ?)",
                (project.user_id, project.name, project.description, project.created_at),
            )
            project.id = cur.lastrowid
        else:
            self.conn.execute(
                "UPDATE projects SET user_id = ?, name = ?, description = ? WHERE id = ?",
                (project.user_id, project.name, project.description, project.id),
            )
        self.conn.commit()
        return project

    def list_projects(self, user_id: Optional[int] = None) -> List[Project]:
        if user_id is None:
            rows = self.conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM projects WHERE user_id = ? ORDER BY name", (user_id,)
            ).fetchall()
        return [self._row_to_project(row) for row in rows]

    def load_project(self, project_id: int) -> Optional[Project]:
        row = self.conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            return None
        project = self._row_to_project(row)
        project.tasks = self.list_tasks(project_id=project.id, include_archived=True)
        return project

    def delete_project(self, project_id: int) -> None:
        self.conn.execute("UPDATE tasks SET project_id = NULL WHERE project_id = ?", (project_id,))
        self.conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        self.conn.commit()

    @staticmethod
    def _row_to_project(row) -> Project:
        return Project(
            id=row["id"], user_id=row["user_id"], name=row["name"],
            description=row["description"] or "", created_at=row["created_at"],
        )

    # ------------------------------------------------------------------ #
    # Tags
    # ------------------------------------------------------------------ #
    def save_tag(self, tag: Tag) -> Tag:
        if tag.id is None:
            cur = self.conn.execute(
                "INSERT INTO tags (name, color) VALUES (?, ?)", (tag.name, tag.color)
            )
            tag.id = cur.lastrowid
        else:
            self.conn.execute(
                "UPDATE tags SET name = ?, color = ? WHERE id = ?",
                (tag.name, tag.color, tag.id),
            )
        self.conn.commit()
        return tag

    def list_tags(self) -> List[Tag]:
        rows = self.conn.execute("SELECT * FROM tags ORDER BY name").fetchall()
        return [Tag(id=r["id"], name=r["name"], color=r["color"]) for r in rows]

    def delete_tag(self, tag_id: int) -> None:
        self.conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
        self.conn.commit()

    def set_task_tags(self, task_id: int, tag_ids: List[int]) -> None:
        self.conn.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
        self.conn.executemany(
            "INSERT INTO task_tags (task_id, tag_id) VALUES (?, ?)",
            [(task_id, tid) for tid in tag_ids],
        )
        self.conn.commit()

    def _tag_ids_for_task(self, task_id: int) -> List[int]:
        rows = self.conn.execute(
            "SELECT tag_id FROM task_tags WHERE task_id = ?", (task_id,)
        ).fetchall()
        return [r["tag_id"] for r in rows]

    # ------------------------------------------------------------------ #
    # Tasks
    # ------------------------------------------------------------------ #
    def save_task(self, task: Task) -> Task:
        data = task.to_dict()
        if task.id is None:
            cur = self.conn.execute(
                "INSERT INTO tasks (title, description, created_at, due_date, priority, "
                "status, parent_id, project_id, repeat_rule, is_archived) "
                "VALUES (:title, :description, :created_at, :due_date, :priority, :status, "
                ":parent_id, :project_id, :repeat_rule, :is_archived)",
                data,
            )
            task.id = cur.lastrowid
        else:
            self.conn.execute(
                "UPDATE tasks SET title=:title, description=:description, due_date=:due_date, "
                "priority=:priority, status=:status, parent_id=:parent_id, "
                "project_id=:project_id, repeat_rule=:repeat_rule, is_archived=:is_archived "
                "WHERE id=:id",
                data,
            )
        self.conn.commit()
        self.set_task_tags(task.id, task.tag_ids)
        return task

    def load_task(self, task_id: int, with_subtasks: bool = True) -> Optional[Task]:
        row = self.conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return None
        task = self._row_to_task(row)
        if with_subtasks:
            task.subtasks = self.list_tasks(parent_id=task.id, include_archived=True)
        return task

    def list_tasks(
        self,
        project_id: Optional[int] = None,
        parent_id=Ellipsis,
        include_archived: bool = False,
        tag_id: Optional[int] = None,
    ) -> List[Task]:
        query = "SELECT DISTINCT tasks.* FROM tasks"
        conditions = []
        params: list = []
        if tag_id is not None:
            query += " JOIN task_tags ON task_tags.task_id = tasks.id"
            conditions.append("task_tags.tag_id = ?")
            params.append(tag_id)
        if project_id is not None:
            conditions.append("tasks.project_id = ?")
            params.append(project_id)
        if parent_id is None:
            conditions.append("tasks.parent_id IS NULL")
        elif parent_id is not Ellipsis:
            conditions.append("tasks.parent_id = ?")
            params.append(parent_id)
        if not include_archived:
            conditions.append("tasks.is_archived = 0")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY tasks.created_at"
        rows = self.conn.execute(query, params).fetchall()
        tasks = [self._row_to_task(row) for row in rows]
        for t in tasks:
            t.subtasks = self.list_tasks(parent_id=t.id, include_archived=include_archived)
        return tasks

    def delete_task(self, task_id: int, hard: bool = False) -> None:
        if hard:
            self.conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        else:
            self.conn.execute("UPDATE tasks SET is_archived = 1 WHERE id = ?", (task_id,))
        self.conn.commit()

    def restore_task(self, task_id: int) -> None:
        self.conn.execute("UPDATE tasks SET is_archived = 0 WHERE id = ?", (task_id,))
        self.conn.commit()

    def list_archived_tasks(self) -> List[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE is_archived = 1 ORDER BY created_at DESC"
        ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def _row_to_task(self, row) -> Task:
        task = Task(
            id=row["id"], title=row["title"], description=row["description"] or "",
            created_at=row["created_at"], due_date=row["due_date"], priority=row["priority"],
            status=row["status"], parent_id=row["parent_id"], project_id=row["project_id"],
            repeat_rule=row["repeat_rule"], is_archived=bool(row["is_archived"]),
        )
        task.tag_ids = self._tag_ids_for_task(task.id)
        return task

    # ------------------------------------------------------------------ #
    # Attachments
    # ------------------------------------------------------------------ #
    def add_attachment(self, attachment: Attachment) -> Attachment:
        cur = self.conn.execute(
            "INSERT INTO attachments (task_id, kind, value, comment, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (attachment.task_id, attachment.kind, attachment.value,
             attachment.comment, attachment.created_at),
        )
        attachment.id = cur.lastrowid
        self.conn.commit()
        return attachment

    def list_attachments(self, task_id: int) -> List[Attachment]:
        rows = self.conn.execute(
            "SELECT * FROM attachments WHERE task_id = ? ORDER BY created_at", (task_id,)
        ).fetchall()
        return [
            Attachment(id=r["id"], task_id=r["task_id"], kind=r["kind"], value=r["value"],
                       comment=r["comment"] or "", created_at=r["created_at"])
            for r in rows
        ]

    def delete_attachment(self, attachment_id: int) -> None:
        self.conn.execute("DELETE FROM attachments WHERE id = ?", (attachment_id,))
        self.conn.commit()

    # ------------------------------------------------------------------ #
    # Reminders
    # ------------------------------------------------------------------ #
    def save_reminder(self, reminder: Reminder) -> Reminder:
        if reminder.id is None:
            cur = self.conn.execute(
                "INSERT INTO reminders (task_id, remind_at, message, is_sent, is_cancelled) "
                "VALUES (?, ?, ?, ?, ?)",
                (reminder.task_id, reminder.remind_at, reminder.message,
                 int(reminder.is_sent), int(reminder.is_cancelled)),
            )
            reminder.id = cur.lastrowid
        else:
            self.conn.execute(
                "UPDATE reminders SET remind_at=?, message=?, is_sent=?, is_cancelled=? "
                "WHERE id=?",
                (reminder.remind_at, reminder.message, int(reminder.is_sent),
                 int(reminder.is_cancelled), reminder.id),
            )
        self.conn.commit()
        return reminder

    def list_reminders_for_task(self, task_id: int) -> List[Reminder]:
        rows = self.conn.execute(
            "SELECT * FROM reminders WHERE task_id = ? ORDER BY remind_at", (task_id,)
        ).fetchall()
        return [self._row_to_reminder(r) for r in rows]

    def list_due_reminders(self, now: Optional[datetime] = None) -> List[Reminder]:
        now = now or datetime.now()
        now_str = now.strftime("%Y-%m-%d %H:%M")
        rows = self.conn.execute(
            "SELECT * FROM reminders WHERE is_sent = 0 AND is_cancelled = 0 "
            "AND remind_at <= ?",
            (now_str,),
        ).fetchall()
        return [self._row_to_reminder(r) for r in rows]

    def delete_reminder(self, reminder_id: int) -> None:
        self.conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        self.conn.commit()

    @staticmethod
    def _row_to_reminder(row) -> Reminder:
        return Reminder(
            id=row["id"], task_id=row["task_id"], remind_at=row["remind_at"],
            message=row["message"] or "", is_sent=bool(row["is_sent"]),
            is_cancelled=bool(row["is_cancelled"]),
        )

    # ------------------------------------------------------------------ #
    # Backup
    # ------------------------------------------------------------------ #
    def backup(self, dest_dir: Optional[str] = None) -> str:
        dest_dir_path = Path(dest_dir) if dest_dir else BACKUP_DIR
        dest_dir_path.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = dest_dir_path / f"todo_backup_{timestamp}.db"
        self.conn.commit()
        shutil.copy2(str(self.db_path), str(dest))
        return str(dest)
