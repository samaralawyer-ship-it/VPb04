import tkinter as tk
from tkinter import ttk

from config.settings import PRIORITY_LABELS, STATUS_LABELS
from util.query import is_overdue, is_upcoming

SORT_COLUMNS = {"title": "title", "priority": "priority", "due": "due_date"}


class ListView(ttk.Frame):
    def __init__(self, parent, on_toggle_done, on_edit, on_sort_change):
        super().__init__(parent)
        self.on_toggle_done = on_toggle_done
        self.on_edit = on_edit
        self.on_sort_change = on_sort_change
        self._row_tasks = {}

        columns = ("done", "title", "project", "priority", "due", "tags")
        self.tree = ttk.Treeview(self, columns=columns, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="")
        self.tree.heading("done", text="✓")
        self.tree.heading("title", text="Название", command=lambda: on_sort_change("title"))
        self.tree.heading("project", text="Проект")
        self.tree.heading("priority", text="Приоритет", command=lambda: on_sort_change("priority"))
        self.tree.heading("due", text="Срок", command=lambda: on_sort_change("due"))
        self.tree.heading("tags", text="Теги")

        self.tree.column("#0", width=140, stretch=False)
        self.tree.column("done", width=28, anchor="center", stretch=False)
        self.tree.column("title", width=220)
        self.tree.column("project", width=110)
        self.tree.column("priority", width=80, anchor="center")
        self.tree.column("due", width=120, anchor="center")
        self.tree.column("tags", width=140)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.tag_configure("overdue", foreground="#D9534F")
        self.tree.tag_configure("upcoming", foreground="#B8860B")
        self.tree.tag_configure("done", foreground="#888888")
        self.tree.tag_configure("group", background="#EFEFEF", font=("Segoe UI", 9, "bold"))

        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-Button-1>", self._on_double_click)

    def render(self, groups: "dict[str, list]", tags_by_id: dict, projects_by_id: dict, group_by):
        self.tree.delete(*self.tree.get_children())
        self._row_tasks = {}
        show_headers = bool(group_by) and len(groups) > 1
        for label, tasks in groups.items():
            parent_iid = ""
            if show_headers:
                parent_iid = f"group:{label}"
                self.tree.insert(
                    "", "end", iid=parent_iid, text=label, values=("", "", "", "", ""),
                    open=True, tags=("group",),
                )
            for task in tasks:
                iid = f"task:{label}:{task.id}"
                self._row_tasks[iid] = task
                tag_names = ", ".join(
                    tags_by_id[tid].name for tid in task.tag_ids if tid in tags_by_id
                )
                project_name = projects_by_id.get(task.project_id).name if task.project_id in projects_by_id else ""
                row_tags = []
                if task.status == "done":
                    row_tags.append("done")
                elif is_overdue(task):
                    row_tags.append("overdue")
                elif is_upcoming(task):
                    row_tags.append("upcoming")
                self.tree.insert(
                    parent_iid, "end", iid=iid, text=STATUS_LABELS[task.status],
                    values=(
                        "✔" if task.status == "done" else "",
                        task.title,
                        project_name,
                        PRIORITY_LABELS[task.priority],
                        task.due_date or "",
                        tag_names,
                    ),
                    tags=tuple(row_tags),
                )

    def _on_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        column = self.tree.identify_column(event.x)
        row = self.tree.identify_row(event.y)
        if column == "#1" and row in self._row_tasks:
            self.on_toggle_done(self._row_tasks[row])

    def _on_double_click(self, event):
        row = self.tree.identify_row(event.y)
        if row in self._row_tasks:
            self.on_edit(self._row_tasks[row])
