import tkinter as tk
from tkinter import colorchooser, messagebox, simpledialog, ttk

from database.models import Tag
from database.storage import Storage
from util.validators import ValidationError
from gui.widgets import center_window


class TagDialog(tk.Toplevel):
    def __init__(self, parent, storage: Storage, on_change=None):
        super().__init__(parent)
        self.storage = storage
        self.on_change = on_change

        self.title("Теги")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.listbox = tk.Listbox(self, height=10, width=36)
        self.listbox.pack(padx=10, pady=10, fill="both", expand=True)

        button_bar = ttk.Frame(self, padding=(10, 0, 10, 10))
        button_bar.pack(fill="x")
        ttk.Button(button_bar, text="Добавить", command=self._add).pack(side="left")
        ttk.Button(button_bar, text="Переименовать", command=self._rename).pack(side="left", padx=6)
        ttk.Button(button_bar, text="Цвет...", command=self._change_color).pack(side="left")
        ttk.Button(button_bar, text="Удалить", command=self._delete).pack(side="left", padx=6)
        ttk.Button(button_bar, text="Закрыть", command=self.destroy).pack(side="right")

        self._refresh()
        center_window(self, parent, 340, 320)

    def _refresh(self):
        self.listbox.delete(0, "end")
        self._tags = self.storage.list_tags()
        for t in self._tags:
            self.listbox.insert("end", t.name)
            self.listbox.itemconfig("end", fg=t.color)

    def _add(self):
        name = simpledialog.askstring("Новый тег", "Название тега:", parent=self)
        if not name:
            return
        color = colorchooser.askcolor(title="Цвет тега", parent=self)[1] or "#999999"
        try:
            self.storage.save_tag(Tag(name=name, color=color))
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
        tag = self._tags[sel[0]]
        name = simpledialog.askstring(
            "Переименовать тег", "Новое название:", initialvalue=tag.name, parent=self
        )
        if not name:
            return
        try:
            tag.name = name
            self.storage.save_tag(tag)
        except ValidationError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return
        self._refresh()
        if self.on_change:
            self.on_change()

    def _change_color(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        tag = self._tags[sel[0]]
        color = colorchooser.askcolor(title="Цвет тега", initialcolor=tag.color, parent=self)[1]
        if not color:
            return
        tag.color = color
        self.storage.save_tag(tag)
        self._refresh()
        if self.on_change:
            self.on_change()

    def _delete(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        tag = self._tags[sel[0]]
        if messagebox.askyesno("Подтверждение", f"Удалить тег «{tag.name}»?", parent=self):
            self.storage.delete_tag(tag.id)
            self._refresh()
            if self.on_change:
                self.on_change()
