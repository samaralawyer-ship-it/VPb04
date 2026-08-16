import tkinter as tk
from tkinter import ttk

from config.settings import STATUSES, STATUS_LABELS
from util.query import is_overdue
from gui.widgets import ScrollableFrame, priority_badge


class KanbanView(ttk.Frame):
    def __init__(self, parent, on_move, on_edit):
        super().__init__(parent)
        self.on_move = on_move
        self.on_edit = on_edit
        self.columns = {}

        for i, status in enumerate(STATUSES):
            self.columnconfigure(i, weight=1)
            col_frame = ttk.Frame(self, relief="groove", borderwidth=1)
            col_frame.grid(row=0, column=i, sticky="nsew", padx=4, pady=4)
            self.rowconfigure(0, weight=1)

            ttk.Label(
                col_frame, text=STATUS_LABELS[status], font=("Segoe UI", 10, "bold"),
                anchor="center",
            ).pack(fill="x", pady=(4, 6))

            scroll = ScrollableFrame(col_frame)
            scroll.pack(fill="both", expand=True)
            self.columns[status] = scroll.body

    def render(self, tasks_by_status: dict, projects_by_id: dict):
        for status, body in self.columns.items():
            for child in body.winfo_children():
                child.destroy()
            tasks = tasks_by_status.get(status, [])
            if not tasks:
                ttk.Label(body, text="Нет задач", foreground="#999999").pack(pady=8)
            for task in tasks:
                self._build_card(body, task, status, projects_by_id)

    def _build_card(self, parent, task, status, projects_by_id):
        card = tk.Frame(parent, relief="raised", borderwidth=1, bg="white")
        card.pack(fill="x", padx=6, pady=4)

        top = tk.Frame(card, bg="white")
        top.pack(fill="x", padx=6, pady=(6, 2))
        title_color = "#D9534F" if is_overdue(task) else "black"
        title_label = tk.Label(
            top, text=task.title, anchor="w", justify="left", wraplength=160,
            fg=title_color, bg="white", font=("Segoe UI", 9, "bold"),
        )
        title_label.pack(side="left", fill="x", expand=True)

        badge = priority_badge(card, task.priority)
        badge.pack(anchor="w", padx=6)

        info_bits = []
        if task.project_id in projects_by_id:
            info_bits.append(projects_by_id[task.project_id].name)
        if task.due_date:
            info_bits.append(task.due_date)
        if info_bits:
            tk.Label(
                card, text=" · ".join(info_bits), fg="#666666", bg="white",
                font=("Segoe UI", 8),
            ).pack(anchor="w", padx=6)

        nav = tk.Frame(card, bg="white")
        nav.pack(fill="x", padx=6, pady=(2, 6))
        idx = STATUSES.index(status)
        prev_btn = ttk.Button(
            nav, text="◀", width=3,
            command=lambda: self.on_move(task, STATUSES[idx - 1]),
            state="normal" if idx > 0 else "disabled",
        )
        prev_btn.pack(side="left")
        next_btn = ttk.Button(
            nav, text="▶", width=3,
            command=lambda: self.on_move(task, STATUSES[idx + 1]),
            state="normal" if idx < len(STATUSES) - 1 else "disabled",
        )
        next_btn.pack(side="left", padx=4)

        for widget in (card, top, title_label):
            widget.bind("<Double-Button-1>", lambda e, t=task: self.on_edit(t))
