import tkinter as tk
from tkinter import messagebox, ttk

from database.storage import Storage
from util.task_ops import TaskService
from gui.widgets import center_window


class ArchiveWindow(tk.Toplevel):
    def __init__(self, parent, storage: Storage, task_service: TaskService, on_change=None):
        super().__init__(parent)
        self.storage = storage
        self.task_service = task_service
        self.on_change = on_change

        self.title("Архив")
        self.transient(parent)

        columns = ("title", "due_date", "project")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=14)
        self.tree.heading("title", text="Название")
        self.tree.heading("due_date", text="Срок")
        self.tree.heading("project", text="Проект")
        self.tree.column("title", width=260)
        self.tree.column("due_date", width=120)
        self.tree.column("project", width=140)
        self.tree.pack(padx=10, pady=10, fill="both", expand=True)

        button_bar = ttk.Frame(self, padding=(10, 0, 10, 10))
        button_bar.pack(fill="x")
        ttk.Button(button_bar, text="Восстановить", command=self._restore).pack(side="left")
        ttk.Button(button_bar, text="Удалить навсегда", command=self._delete_forever).pack(
            side="left", padx=6
        )
        ttk.Button(button_bar, text="Закрыть", command=self.destroy).pack(side="right")

        self._refresh()
        center_window(self, parent, 560, 420)

    def _refresh(self):
        self.tree.delete(*self.tree.get_children())
        self._tasks = self.storage.list_archived_tasks()
        projects = {p.id: p.name for p in self.storage.list_projects()}
        for t in self._tasks:
            self.tree.insert(
                "", "end", iid=str(t.id),
                values=(t.title, t.due_date or "—", projects.get(t.project_id, "—")),
            )

    def _selected_task(self):
        sel = self.tree.selection()
        if not sel:
            return None
        task_id = int(sel[0])
        return next((t for t in self._tasks if t.id == task_id), None)

    def _restore(self):
        task = self._selected_task()
        if not task:
            return
        self.task_service.restore_task(task)
        self._refresh()
        if self.on_change:
            self.on_change()

    def _delete_forever(self):
        task = self._selected_task()
        if not task:
            return
        if messagebox.askyesno(
            "Подтверждение", f"Безвозвратно удалить задачу «{task.title}»?", parent=self
        ):
            self.task_service.delete_task(task, hard=True)
            self._refresh()
            if self.on_change:
                self.on_change()
