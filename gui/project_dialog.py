import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from database.models import Project
from database.storage import Storage
from util.validators import ValidationError
from gui.widgets import center_window


class ProjectDialog(tk.Toplevel):
    def __init__(self, parent, storage: Storage, user_id: int, on_change=None):
        super().__init__(parent)
        self.storage = storage
        self.user_id = user_id
        self.on_change = on_change

        self.title("Проекты")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.listbox = tk.Listbox(self, height=10, width=36)
        self.listbox.pack(padx=10, pady=10, fill="both", expand=True)

        button_bar = ttk.Frame(self, padding=(10, 0, 10, 10))
        button_bar.pack(fill="x")
        ttk.Button(button_bar, text="Добавить", command=self._add).pack(side="left")
        ttk.Button(button_bar, text="Переименовать", command=self._rename).pack(side="left", padx=6)
        ttk.Button(button_bar, text="Удалить", command=self._delete).pack(side="left")
        ttk.Button(button_bar, text="Закрыть", command=self.destroy).pack(side="right")

        self._refresh()
        center_window(self, parent, 340, 320)

    def _refresh(self):
        self.listbox.delete(0, "end")
        self._projects = self.storage.list_projects(user_id=self.user_id)
        for p in self._projects:
            self.listbox.insert("end", p.name)

    def _add(self):
        name = simpledialog.askstring("Новый проект", "Название проекта:", parent=self)
        if not name:
            return
        try:
            self.storage.save_project(Project(name=name, user_id=self.user_id))
        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return
        self._refresh()
        if self.on_change:
            self.on_change()

    def _rename(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        project = self._projects[sel[0]]
        name = simpledialog.askstring(
            "Переименовать проект", "Новое название:", initialvalue=project.name, parent=self
        )
        if not name:
            return
        try:
            project.name = name
            self.storage.save_project(project)
        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return
        self._refresh()
        if self.on_change:
            self.on_change()

    def _delete(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        project = self._projects[sel[0]]
        if messagebox.askyesno(
            "Подтверждение",
            f"Удалить проект «{project.name}»? Задачи проекта останутся без проекта.",
            parent=self,
        ):
            self.storage.delete_project(project.id)
            self._refresh()
            if self.on_change:
                self.on_change()
