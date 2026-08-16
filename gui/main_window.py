import queue
import tkinter as tk
from tkinter import messagebox, ttk

from config.settings import AppSettings, STATUS_LABELS, STATUSES
from database.models import User
from database.storage import Storage
from util.query import filter_tasks, group_tasks, is_overdue, sort_tasks
from util.reminders import ReminderScheduler
from util.task_ops import TaskService
from util.validators import ValidationError

from gui.archive_window import ArchiveWindow
from gui.calendar_view import CalendarView
from gui.kanban_view import KanbanView
from gui.list_view import ListView
from gui.project_dialog import ProjectDialog
from gui.reminder_popup import show_reminder_popup
from gui.settings_dialog import SettingsDialog
from gui.tag_dialog import TagDialog
from gui.task_dialog import TaskDialog

GROUP_OPTIONS = {"Без группировки": None, "По проекту": "project", "По тегу": "tag",
                  "По статусу": "status", "По приоритету": "priority"}
SORT_OPTIONS = {"По сроку": "due_date", "По приоритету": "priority", "По названию": "title"}
STATUS_FILTER_OPTIONS = {"Все статусы": None, **{v: k for k, v in STATUS_LABELS.items()}}
VIEW_TAB_INDEX = {"list": 0, "kanban": 1, "calendar": 2}


class MainWindow:
    def __init__(self, root: tk.Tk, storage: Storage, task_service: TaskService,
                 settings: AppSettings, user: User, reminder_queue: "queue.Queue",
                 scheduler: ReminderScheduler):
        self.root = root
        self.storage = storage
        self.task_service = task_service
        self.settings = settings
        self.user = user
        self.reminder_queue = reminder_queue
        self.scheduler = scheduler

        self.selected_project_id = Ellipsis
        self.selected_tag_id = None
        self.selected_status = None
        self.selected_due_date = None
        self.search_text = ""
        self.sort_key = "due_date"
        self.group_by = None

        root.title("Тодо-лист")
        root.geometry("1080x680")
        root.minsize(860, 520)

        self._build_menu()
        self._build_toolbar()
        self._build_body()
        self._build_status_bar()

        try:
            self.notebook.select(VIEW_TAB_INDEX.get(settings.default_view, 0))
        except tk.TclError:
            pass

        self.refresh_all()
        self.root.after(500, self._poll_reminders)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ #
    def _build_menu(self):
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Резервная копия сейчас", command=self._backup_now)
        file_menu.add_command(label="Настройки...", command=self._open_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self._on_close)
        menubar.add_cascade(label="Файл", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Проекты...", command=self._open_projects)
        edit_menu.add_command(label="Теги...", command=self._open_tags)
        edit_menu.add_command(label="Архив...", command=self._open_archive)
        menubar.add_cascade(label="Правка", menu=edit_menu)

        self.root.config(menu=menubar)

    def _build_toolbar(self):
        bar = ttk.Frame(self.root, padding=(8, 8))
        bar.pack(fill="x")

        self.quick_add_var = tk.StringVar()
        quick_entry = ttk.Entry(bar, textvariable=self.quick_add_var, width=28)
        quick_entry.pack(side="left")
        quick_entry.bind("<Return>", self._on_quick_add)
        ttk.Button(bar, text="+ Добавить", command=self._on_quick_add).pack(side="left", padx=(4, 12))

        ttk.Label(bar, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(bar, textvariable=self.search_var, width=18)
        search_entry.pack(side="left", padx=(4, 12))
        search_entry.bind("<KeyRelease>", self._on_search_change)

        ttk.Label(bar, text="Статус:").pack(side="left")
        self.status_filter_var = tk.StringVar(value="Все статусы")
        ttk.Combobox(
            bar, textvariable=self.status_filter_var, values=list(STATUS_FILTER_OPTIONS.keys()),
            state="readonly", width=12,
        ).pack(side="left", padx=(4, 12))
        self.status_filter_var.trace_add("write", lambda *a: self._on_filter_change())

        ttk.Label(bar, text="Группировать:").pack(side="left")
        self.group_var = tk.StringVar(value="Без группировки")
        ttk.Combobox(
            bar, textvariable=self.group_var, values=list(GROUP_OPTIONS.keys()),
            state="readonly", width=14,
        ).pack(side="left", padx=(4, 12))
        self.group_var.trace_add("write", lambda *a: self._on_filter_change())

        ttk.Label(bar, text="Сортировать:").pack(side="left")
        self.sort_var = tk.StringVar(value="По сроку")
        ttk.Combobox(
            bar, textvariable=self.sort_var, values=list(SORT_OPTIONS.keys()),
            state="readonly", width=12,
        ).pack(side="left", padx=(4, 0))
        self.sort_var.trace_add("write", lambda *a: self._on_filter_change())

        self.day_filter_label = ttk.Label(bar, text="", foreground="#0B5FFF")
        self.day_filter_label.pack(side="left", padx=(12, 0))
        self.day_filter_clear = ttk.Button(bar, text="× дата", command=self._clear_day_filter)

    def _build_body(self):
        body = ttk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        sidebar = ttk.Frame(body, width=180)
        sidebar.pack(side="left", fill="y", padx=(0, 8))
        sidebar.pack_propagate(False)

        ttk.Label(sidebar, text="Проекты", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.project_list = tk.Listbox(sidebar, height=8, exportselection=False)
        self.project_list.pack(fill="x", pady=(2, 10))
        self.project_list.bind("<<ListboxSelect>>", self._on_project_select)

        ttk.Label(sidebar, text="Теги", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.tag_list = tk.Listbox(sidebar, height=8, exportselection=False)
        self.tag_list.pack(fill="x", pady=(2, 10))
        self.tag_list.bind("<<ListboxSelect>>", self._on_tag_select)

        self.notebook = ttk.Notebook(body)
        self.notebook.pack(side="left", fill="both", expand=True)

        self.list_view = ListView(
            self.notebook, on_toggle_done=self._on_toggle_done, on_edit=self._open_task_dialog,
            on_sort_change=self._on_sort_column_click,
        )
        self.kanban_view = KanbanView(
            self.notebook, on_move=self._on_kanban_move, on_edit=self._open_task_dialog
        )
        self.calendar_view = CalendarView(
            self.notebook, on_month_needed=self._tasks_for_month, on_day_click=self._on_day_click
        )

        self.notebook.add(self.list_view, text="Список")
        self.notebook.add(self.kanban_view, text="Канбан")
        self.notebook.add(self.calendar_view, text="Календарь")

    def _build_status_bar(self):
        self.status_bar = ttk.Label(self.root, anchor="w", padding=(8, 4))
        self.status_bar.pack(fill="x", side="bottom")

    # ------------------------------------------------------------------ #
    def refresh_all(self):
        self.all_tasks = self.storage.list_tasks(parent_id=None, include_archived=False)
        self.projects = self.storage.list_projects(user_id=self.user.id)
        self.tags = self.storage.list_tags()
        self.projects_by_id = {p.id: p for p in self.projects}
        self.tags_by_id = {t.id: t for t in self.tags}

        self._refresh_sidebar()

        filtered = filter_tasks(
            self.all_tasks, text=self.search_text, project_id=self.selected_project_id,
            tag_id=self.selected_tag_id, status=self.selected_status,
            due_date=self.selected_due_date,
        )
        self._current_filtered = filtered
        sorted_tasks = sort_tasks(filtered, key=self.sort_key)
        groups = group_tasks(
            sorted_tasks, by=self.group_by, projects_by_id=self.projects_by_id,
            tags_by_id=self.tags_by_id,
        )
        self.list_view.render(groups, self.tags_by_id, self.projects_by_id, self.group_by)

        tasks_by_status = {s: [] for s in STATUSES}
        for t in filtered:
            tasks_by_status[t.status].append(t)
        self.kanban_view.render(tasks_by_status, self.projects_by_id)

        self.calendar_view.refresh()

        if self.selected_due_date:
            self.day_filter_label.configure(text=f"Дата: {self.selected_due_date}")
            self.day_filter_clear.pack(side="left", padx=(4, 0))
        else:
            self.day_filter_label.configure(text="")
            self.day_filter_clear.pack_forget()

        total = len(self.all_tasks)
        overdue = sum(1 for t in self.all_tasks if is_overdue(t))
        self.status_bar.configure(
            text=f"Всего задач: {total}   Показано: {len(filtered)}   Просрочено: {overdue}"
        )

    def _refresh_sidebar(self):
        self.project_list.delete(0, "end")
        self.project_list.insert("end", "Все проекты")
        for p in self.projects:
            self.project_list.insert("end", p.name)
        if self.selected_project_id is Ellipsis:
            self.project_list.selection_set(0)
        else:
            for i, p in enumerate(self.projects, start=1):
                if p.id == self.selected_project_id:
                    self.project_list.selection_set(i)

        self.tag_list.delete(0, "end")
        self.tag_list.insert("end", "Все теги")
        for t in self.tags:
            self.tag_list.insert("end", t.name)
            self.tag_list.itemconfig("end", fg=t.color)
        if self.selected_tag_id is None:
            self.tag_list.selection_set(0)
        else:
            for i, t in enumerate(self.tags, start=1):
                if t.id == self.selected_tag_id:
                    self.tag_list.selection_set(i)

    def _tasks_for_month(self, year: int, month: int):
        prefix = f"{year:04d}-{month:02d}"
        return [t for t in self._current_filtered if t.due_date and t.due_date.startswith(prefix)]

    # ------------------------------------------------------------------ #
    # Event handlers
    # ------------------------------------------------------------------ #
    def _on_quick_add(self, event=None):
        title = self.quick_add_var.get().strip()
        if not title:
            return
        project_id = self.selected_project_id if self.selected_project_id is not Ellipsis else None
        try:
            self.task_service.create_task(title=title, project_id=project_id)
        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        self.quick_add_var.set("")
        self.refresh_all()

    def _on_search_change(self, event=None):
        self.search_text = self.search_var.get()
        self.refresh_all()

    def _on_filter_change(self):
        self.selected_status = STATUS_FILTER_OPTIONS.get(self.status_filter_var.get())
        self.group_by = GROUP_OPTIONS.get(self.group_var.get())
        self.sort_key = SORT_OPTIONS.get(self.sort_var.get(), "due_date")
        self.refresh_all()

    def _on_sort_column_click(self, key_label: str):
        key_map = {"title": "title", "priority": "priority", "due": "due_date"}
        self.sort_key = key_map.get(key_label, "due_date")
        self.refresh_all()

    def _on_project_select(self, event=None):
        sel = self.project_list.curselection()
        if not sel:
            return
        idx = sel[0]
        self.selected_project_id = Ellipsis if idx == 0 else self.projects[idx - 1].id
        self.refresh_all()

    def _on_tag_select(self, event=None):
        sel = self.tag_list.curselection()
        if not sel:
            return
        idx = sel[0]
        self.selected_tag_id = None if idx == 0 else self.tags[idx - 1].id
        self.refresh_all()

    def _on_day_click(self, date_str: str):
        self.selected_due_date = date_str
        self.notebook.select(0)
        self.refresh_all()

    def _clear_day_filter(self):
        self.selected_due_date = None
        self.refresh_all()

    def _on_toggle_done(self, task):
        if task.status == "done":
            self.task_service.reopen_task(task)
        else:
            self.task_service.complete_task(task)
        self.refresh_all()

    def _on_kanban_move(self, task, new_status):
        if new_status == "done":
            self.task_service.complete_task(task)
        else:
            self.task_service.update_task(task, status=new_status)
        self.refresh_all()

    def _open_task_dialog(self, task=None):
        default_project = self.selected_project_id if self.selected_project_id is not Ellipsis else None
        TaskDialog(
            self.root, self.storage, self.task_service, task=task,
            default_project_id=default_project, on_saved=self.refresh_all,
        )

    def _open_projects(self):
        ProjectDialog(self.root, self.storage, self.user.id, on_change=self.refresh_all)

    def _open_tags(self):
        TagDialog(self.root, self.storage, on_change=self.refresh_all)

    def _open_archive(self):
        ArchiveWindow(self.root, self.storage, self.task_service, on_change=self.refresh_all)

    def _open_settings(self):
        SettingsDialog(self.root, self.settings, self.storage, on_change=self._on_settings_changed)

    def _on_settings_changed(self):
        self.scheduler.poll_interval = self.settings.reminder_poll_interval
        self.refresh_all()

    def _backup_now(self):
        try:
            path = self.storage.backup(self.settings.last_backup_dir or None)
        except OSError as e:
            messagebox.showerror("Ошибка резервного копирования", str(e))
            return
        messagebox.showinfo("Резервная копия создана", path)

    # ------------------------------------------------------------------ #
    def _poll_reminders(self):
        try:
            while True:
                reminder, task = self.reminder_queue.get_nowait()
                title = task.title if task else "Задача"
                show_reminder_popup(self.root, title, reminder.message, self.settings.sound_enabled)
                self.refresh_all()
        except queue.Empty:
            pass
        self.root.after(500, self._poll_reminders)

    def _on_close(self):
        self.scheduler.stop()
        self.storage.conn.close()
        self.root.destroy()
