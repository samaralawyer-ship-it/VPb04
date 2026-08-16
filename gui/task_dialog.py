import os
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from config.settings import (
    ATTACHMENT_KIND_LABELS,
    PRIORITIES,
    PRIORITY_LABELS,
    STATUSES,
    STATUS_LABELS,
)
from database.models import Task
from database.storage import Storage
from util.repeat import WEEKDAY_LABELS
from util.task_ops import TaskService
from util.validators import ValidationError
from gui.widgets import center_window

REPEAT_OPTIONS = ["Нет", "Каждый день", "Каждую неделю", "Каждый месяц"]


class TaskDialog(tk.Toplevel):
    def __init__(self, parent, storage: Storage, task_service: TaskService,
                 task: Task = None, default_project_id=None, on_saved=None):
        super().__init__(parent)
        self.storage = storage
        self.task_service = task_service
        self.task = task
        self.default_project_id = default_project_id
        self.on_saved = on_saved

        self.title("Новая задача" if task is None else "Редактирование задачи")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.projects = storage.list_projects()
        self.tags = storage.list_tags()
        self.project_map = {"Без проекта": None}
        self.project_map.update({p.name: p.id for p in self.projects})
        self.project_id_to_name = {v: k for k, v in self.project_map.items()}

        self._build_widgets()
        self._load_task_data()
        center_window(self, parent, 480, 520)

    # ------------------------------------------------------------------ #
    def _build_widgets(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        self.tab_main = ttk.Frame(notebook, padding=10)
        self.tab_repeat = ttk.Frame(notebook, padding=10)
        self.tab_tags = ttk.Frame(notebook, padding=10)
        self.tab_subtasks = ttk.Frame(notebook, padding=10)
        self.tab_attachments = ttk.Frame(notebook, padding=10)

        notebook.add(self.tab_main, text="Основное")
        notebook.add(self.tab_repeat, text="Повтор и напоминание")
        notebook.add(self.tab_tags, text="Теги")
        notebook.add(self.tab_subtasks, text="Подзадачи")
        notebook.add(self.tab_attachments, text="Вложения")

        self._build_main_tab()
        self._build_repeat_tab()
        self._build_tags_tab()
        self._build_subtasks_tab()
        self._build_attachments_tab()

        button_bar = ttk.Frame(self, padding=10)
        button_bar.pack(fill="x")
        if self.task is not None:
            ttk.Button(button_bar, text="Удалить (в архив)", command=self._on_archive).pack(
                side="left"
            )
        ttk.Button(button_bar, text="Отмена", command=self.destroy).pack(side="right")
        ttk.Button(button_bar, text="Сохранить", command=self._on_save).pack(
            side="right", padx=(0, 8)
        )

    def _build_main_tab(self):
        f = self.tab_main
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="Название*").grid(row=0, column=0, sticky="w", pady=4)
        self.title_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.title_var).grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Описание").grid(row=1, column=0, sticky="nw", pady=4)
        self.desc_text = tk.Text(f, height=5, width=30)
        self.desc_text.grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Проект").grid(row=2, column=0, sticky="w", pady=4)
        self.project_var = tk.StringVar()
        ttk.Combobox(
            f, textvariable=self.project_var, values=list(self.project_map.keys()),
            state="readonly",
        ).grid(row=2, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Приоритет").grid(row=3, column=0, sticky="w", pady=4)
        self.priority_var = tk.StringVar()
        ttk.Combobox(
            f, textvariable=self.priority_var,
            values=[PRIORITY_LABELS[p] for p in PRIORITIES], state="readonly",
        ).grid(row=3, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Статус").grid(row=4, column=0, sticky="w", pady=4)
        self.status_var = tk.StringVar()
        ttk.Combobox(
            f, textvariable=self.status_var,
            values=[STATUS_LABELS[s] for s in STATUSES], state="readonly",
        ).grid(row=4, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Срок выполнения").grid(row=5, column=0, sticky="w", pady=4)
        self.due_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.due_var).grid(row=5, column=1, sticky="ew", pady=4)
        ttk.Label(
            f, text="Формат: ГГГГ-ММ-ДД или ГГГГ-ММ-ДД ЧЧ:ММ (можно оставить пустым)",
            foreground="#777777", font=("Segoe UI", 8),
        ).grid(row=6, column=1, sticky="w")

    def _build_repeat_tab(self):
        f = self.tab_repeat
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="Повтор").grid(row=0, column=0, sticky="w", pady=4)
        self.repeat_var = tk.StringVar(value=REPEAT_OPTIONS[0])
        repeat_combo = ttk.Combobox(
            f, textvariable=self.repeat_var, values=REPEAT_OPTIONS, state="readonly"
        )
        repeat_combo.grid(row=0, column=1, sticky="ew", pady=4)
        repeat_combo.bind("<<ComboboxSelected>>", lambda e: self._update_repeat_detail())

        self.repeat_detail_frame = ttk.Frame(f)
        self.repeat_detail_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=4)
        self.weekday_var = tk.StringVar(value=WEEKDAY_LABELS[0])
        self.month_day_var = tk.IntVar(value=1)

        ttk.Separator(f).grid(row=2, column=0, columnspan=2, sticky="ew", pady=10)

        self.reminder_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            f, text="Установить напоминание", variable=self.reminder_enabled_var,
            command=self._toggle_reminder_fields,
        ).grid(row=3, column=0, columnspan=2, sticky="w")

        ttk.Label(f, text="Дата и время").grid(row=4, column=0, sticky="w", pady=4)
        self.reminder_at_var = tk.StringVar()
        self.reminder_at_entry = ttk.Entry(f, textvariable=self.reminder_at_var)
        self.reminder_at_entry.grid(row=4, column=1, sticky="ew", pady=4)

        ttk.Label(f, text="Текст").grid(row=5, column=0, sticky="w", pady=4)
        self.reminder_msg_var = tk.StringVar()
        self.reminder_msg_entry = ttk.Entry(f, textvariable=self.reminder_msg_var)
        self.reminder_msg_entry.grid(row=5, column=1, sticky="ew", pady=4)

        self._update_repeat_detail()
        self._toggle_reminder_fields()

    def _update_repeat_detail(self):
        for child in self.repeat_detail_frame.winfo_children():
            child.destroy()
        choice = self.repeat_var.get()
        if choice == "Каждую неделю":
            ttk.Label(self.repeat_detail_frame, text="День недели").pack(side="left")
            ttk.Combobox(
                self.repeat_detail_frame, textvariable=self.weekday_var,
                values=WEEKDAY_LABELS, state="readonly", width=15,
            ).pack(side="left", padx=6)
        elif choice == "Каждый месяц":
            ttk.Label(self.repeat_detail_frame, text="Число месяца").pack(side="left")
            ttk.Spinbox(
                self.repeat_detail_frame, from_=1, to=31, textvariable=self.month_day_var,
                width=5,
            ).pack(side="left", padx=6)

    def _toggle_reminder_fields(self):
        state = "normal" if self.reminder_enabled_var.get() else "disabled"
        self.reminder_at_entry.configure(state=state)
        self.reminder_msg_entry.configure(state=state)

    def _build_tags_tab(self):
        f = self.tab_tags
        self.tag_vars = {}
        for tag in self.tags:
            var = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(f, text=tag.name, variable=var, fg=tag.color, anchor="w")
            cb.pack(fill="x", pady=2)
            self.tag_vars[tag.id] = var
        if not self.tags:
            ttk.Label(f, text="Тегов пока нет. Добавьте их через меню «Теги».").pack()

    def _build_subtasks_tab(self):
        f = self.tab_subtasks
        if self.task is None:
            ttk.Label(f, text="Сохраните задачу, чтобы добавлять подзадачи.").pack()
            return

        self.subtasks_list = tk.Listbox(f, height=8)
        self.subtasks_list.pack(fill="both", expand=True)
        self.subtasks_list.bind("<Double-Button-1>", lambda e: self._edit_subtask())

        add_row = ttk.Frame(f)
        add_row.pack(fill="x", pady=(6, 0))
        self.new_subtask_var = tk.StringVar()
        entry = ttk.Entry(add_row, textvariable=self.new_subtask_var)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda e: self._add_subtask())
        ttk.Button(add_row, text="Добавить", command=self._add_subtask).pack(side="left", padx=(6, 0))

        action_row = ttk.Frame(f)
        action_row.pack(fill="x", pady=(6, 0))
        ttk.Button(action_row, text="Редактировать...", command=self._edit_subtask).pack(side="left")
        ttk.Button(action_row, text="Готово / не готово", command=self._toggle_subtask).pack(
            side="left", padx=6
        )
        ttk.Button(action_row, text="Удалить", command=self._delete_subtask).pack(side="left")

        self._refresh_subtasks()

    def _refresh_subtasks(self):
        self.subtasks_list.delete(0, "end")
        self._subtasks_cache = self.storage.list_tasks(parent_id=self.task.id, include_archived=False)
        for st in self._subtasks_cache:
            mark = "[x]" if st.status == "done" else "[ ]"
            self.subtasks_list.insert("end", f"{mark} {st.title}")

    def _add_subtask(self):
        title = self.new_subtask_var.get().strip()
        if not title:
            return
        try:
            self.task_service.add_subtask(self.task, title)
        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return
        self.new_subtask_var.set("")
        self._refresh_subtasks()

    def _edit_subtask(self):
        sel = self.subtasks_list.curselection()
        if not sel:
            return
        st = self._subtasks_cache[sel[0]]
        TaskDialog(
            self, self.storage, self.task_service, task=st,
            on_saved=self._refresh_subtasks,
        )

    def _toggle_subtask(self):
        sel = self.subtasks_list.curselection()
        if not sel:
            return
        st = self._subtasks_cache[sel[0]]
        if st.status == "done":
            self.task_service.reopen_task(st)
        else:
            self.task_service.complete_task(st)
        self._refresh_subtasks()

    def _delete_subtask(self):
        sel = self.subtasks_list.curselection()
        if not sel:
            return
        st = self._subtasks_cache[sel[0]]
        self.task_service.delete_task(st, hard=True)
        self._refresh_subtasks()

    def _build_attachments_tab(self):
        f = self.tab_attachments
        if self.task is None:
            ttk.Label(f, text="Сохраните задачу, чтобы добавлять вложения.").pack()
            return

        self.attachments_list = tk.Listbox(f, height=8)
        self.attachments_list.pack(fill="both", expand=True)
        self.attachments_list.bind("<Double-Button-1>", lambda e: self._open_attachment())

        add_row = ttk.Frame(f)
        add_row.pack(fill="x", pady=(6, 0))
        ttk.Button(add_row, text="Файл...", command=self._add_file).pack(side="left")
        ttk.Button(add_row, text="Ссылка...", command=self._add_link).pack(side="left", padx=6)
        ttk.Button(add_row, text="Заметка...", command=self._add_note).pack(side="left")

        action_row = ttk.Frame(f)
        action_row.pack(fill="x", pady=(6, 0))
        ttk.Button(action_row, text="Открыть", command=self._open_attachment).pack(side="left")
        ttk.Button(action_row, text="Удалить", command=self._delete_attachment).pack(
            side="left", padx=6
        )

        self._refresh_attachments()

    def _refresh_attachments(self):
        self.attachments_list.delete(0, "end")
        self._attachments_cache = self.storage.list_attachments(self.task.id)
        for a in self._attachments_cache:
            label = ATTACHMENT_KIND_LABELS.get(a.kind, a.kind)
            self.attachments_list.insert("end", f"[{label}] {a.value}")

    def _add_file(self):
        path = filedialog.askopenfilename(parent=self, title="Выберите файл")
        if not path:
            return
        try:
            self.task_service.add_attachment(self.task, "file", path)
        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return
        self._refresh_attachments()

    def _add_link(self):
        url = simpledialog.askstring("Ссылка", "Введите URL:", parent=self)
        if url and url.strip():
            self.task_service.add_attachment(self.task, "link", url.strip())
            self._refresh_attachments()

    def _add_note(self):
        note = simpledialog.askstring("Заметка", "Текст заметки:", parent=self)
        if note and note.strip():
            self.task_service.add_attachment(self.task, "note", note.strip())
            self._refresh_attachments()

    def _delete_attachment(self):
        sel = self.attachments_list.curselection()
        if not sel:
            return
        a = self._attachments_cache[sel[0]]
        self.task_service.delete_attachment(a)
        self._refresh_attachments()

    def _open_attachment(self):
        sel = self.attachments_list.curselection()
        if not sel:
            return
        a = self._attachments_cache[sel[0]]
        if a.kind == "file":
            if not Path(a.value).is_file():
                messagebox.showerror("Ошибка", f"Файл не найден:\n{a.value}", parent=self)
                return
            os.startfile(a.value)
        elif a.kind == "link":
            webbrowser.open(a.value)
        elif a.kind == "note":
            messagebox.showinfo("Заметка", a.value, parent=self)

    # ------------------------------------------------------------------ #
    def _load_task_data(self):
        task = self.task
        if task is None:
            self.project_var.set(self.project_id_to_name.get(self.default_project_id, "Без проекта"))
            self.priority_var.set(PRIORITY_LABELS["medium"])
            self.status_var.set(STATUS_LABELS["todo"])
            return

        self.title_var.set(task.title)
        self.desc_text.insert("1.0", task.description)
        self.project_var.set(self.project_id_to_name.get(task.project_id, "Без проекта"))
        self.priority_var.set(PRIORITY_LABELS[task.priority])
        self.status_var.set(STATUS_LABELS[task.status])
        self.due_var.set(task.due_date or "")

        for tid, var in self.tag_vars.items():
            var.set(tid in task.tag_ids)

        if task.repeat_rule:
            kind, _, value = task.repeat_rule.partition(":")
            if kind == "daily":
                self.repeat_var.set("Каждый день")
            elif kind == "weekly":
                self.repeat_var.set("Каждую неделю")
                self.weekday_var.set(WEEKDAY_LABELS[int(value)])
            elif kind == "monthly":
                self.repeat_var.set("Каждый месяц")
                self.month_day_var.set(int(value))
            self._update_repeat_detail()

        active_reminders = [r for r in self.storage.list_reminders_for_task(task.id) if not r.is_cancelled]
        if active_reminders:
            reminder = active_reminders[-1]
            self.reminder_enabled_var.set(True)
            self.reminder_at_var.set(reminder.remind_at or "")
            self.reminder_msg_var.set(reminder.message or "")
            self._toggle_reminder_fields()

    def _build_repeat_rule(self):
        choice = self.repeat_var.get()
        if choice == "Каждый день":
            return "daily"
        if choice == "Каждую неделю":
            return f"weekly:{WEEKDAY_LABELS.index(self.weekday_var.get())}"
        if choice == "Каждый месяц":
            return f"monthly:{self.month_day_var.get()}"
        return None

    def _on_save(self):
        try:
            title = self.title_var.get()
            description = self.desc_text.get("1.0", "end").strip()
            due_date = self.due_var.get().strip() or None
            priority_label = self.priority_var.get()
            priority = PRIORITIES[[PRIORITY_LABELS[p] for p in PRIORITIES].index(priority_label)]
            status_label = self.status_var.get()
            status = STATUSES[[STATUS_LABELS[s] for s in STATUSES].index(status_label)]
            project_id = self.project_map.get(self.project_var.get())
            repeat_rule = self._build_repeat_rule()
            tag_ids = [tid for tid, var in self.tag_vars.items() if var.get()]

            if self.task is None:
                self.task = self.task_service.create_task(
                    title=title, description=description, due_date=due_date,
                    priority=priority, status=status, project_id=project_id,
                    repeat_rule=repeat_rule, tag_ids=tag_ids,
                )
            else:
                self.task_service.update_task(
                    self.task, title=title, description=description, due_date=due_date,
                    priority=priority, status=status, project_id=project_id,
                    repeat_rule=repeat_rule,
                )
                self.task_service.set_tags(self.task, tag_ids)

            if self.reminder_enabled_var.get():
                remind_at = self.reminder_at_var.get().strip()
                if remind_at:
                    message = self.reminder_msg_var.get().strip() or f"Напоминание: {title}"
                    self.task_service.set_reminder(self.task, remind_at, message)

        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return

        if self.on_saved:
            self.on_saved()
        self.destroy()

    def _on_archive(self):
        if messagebox.askyesno("Подтверждение", "Перенести задачу в архив?", parent=self):
            self.task_service.delete_task(self.task, hard=False)
            if self.on_saved:
                self.on_saved()
            self.destroy()
