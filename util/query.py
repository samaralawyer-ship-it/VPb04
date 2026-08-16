from datetime import datetime, timedelta
from typing import Iterable, List, Optional

from config.settings import PRIORITIES, STATUS_LABELS
from database.models import Task

_PRIORITY_ORDER = {p: i for i, p in enumerate(PRIORITIES)}


def _parse(due_date: Optional[str]) -> Optional[datetime]:
    if not due_date:
        return None
    fmt = "%Y-%m-%d %H:%M" if len(due_date) > 10 else "%Y-%m-%d"
    return datetime.strptime(due_date, fmt)


def is_overdue(task: Task, now: Optional[datetime] = None) -> bool:
    now = now or datetime.now()
    due = _parse(task.due_date)
    return bool(due and due < now and task.status != "done")


def is_upcoming(task: Task, within_hours: int = 24, now: Optional[datetime] = None) -> bool:
    now = now or datetime.now()
    due = _parse(task.due_date)
    if not due or task.status == "done":
        return False
    return now <= due <= now + timedelta(hours=within_hours)


def filter_tasks(
    tasks: Iterable[Task],
    text: str = "",
    project_id=Ellipsis,
    tag_id: Optional[int] = None,
    status: Optional[str] = None,
    due_date: Optional[str] = None,
) -> List[Task]:
    text = (text or "").strip().lower()
    result = []
    for task in tasks:
        if text and text not in task.title.lower() and text not in (task.description or "").lower():
            continue
        if project_id is not Ellipsis and task.project_id != project_id:
            continue
        if tag_id is not None and tag_id not in task.tag_ids:
            continue
        if status and task.status != status:
            continue
        if due_date and (task.due_date or "")[:10] != due_date:
            continue
        result.append(task)
    return result


def sort_tasks(tasks: Iterable[Task], key: str = "due_date", reverse: bool = False) -> List[Task]:
    tasks = list(tasks)
    if key == "priority":
        tasks.sort(key=lambda t: _PRIORITY_ORDER.get(t.priority, 99), reverse=not reverse)
    elif key == "title":
        tasks.sort(key=lambda t: t.title.lower(), reverse=reverse)
    elif key == "due_date":
        tasks.sort(key=lambda t: (t.due_date is None, t.due_date or ""), reverse=reverse)
    else:
        tasks.sort(key=lambda t: t.created_at, reverse=reverse)
    return tasks


def group_tasks(
    tasks: Iterable[Task],
    by: Optional[str] = None,
    projects_by_id: Optional[dict] = None,
    tags_by_id: Optional[dict] = None,
) -> "dict[str, List[Task]]":
    tasks = list(tasks)
    if not by:
        return {"Все задачи": tasks}

    groups: dict = {}
    if by == "project":
        projects_by_id = projects_by_id or {}
        for task in tasks:
            label = projects_by_id.get(task.project_id).name if task.project_id in projects_by_id else "Без проекта"
            groups.setdefault(label, []).append(task)
    elif by == "tag":
        tags_by_id = tags_by_id or {}
        for task in tasks:
            if not task.tag_ids:
                groups.setdefault("Без тега", []).append(task)
            for tid in task.tag_ids:
                label = tags_by_id[tid].name if tid in tags_by_id else "Без тега"
                groups.setdefault(label, []).append(task)
    elif by == "status":
        for task in tasks:
            groups.setdefault(STATUS_LABELS.get(task.status, task.status), []).append(task)
    elif by == "priority":
        for task in tasks:
            groups.setdefault(task.priority, []).append(task)
    else:
        return {"Все задачи": tasks}
    return groups
