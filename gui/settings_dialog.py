import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from config.settings import AppSettings, save_settings
from database.storage import Storage
from gui.widgets import center_window

VIEW_LABELS = {"list": "Список", "kanban": "Канбан", "calendar": "Календарь"}


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, settings: AppSettings, storage: Storage, on_change=None):
        super().__init__(parent)
        self.settings = settings
        self.storage = storage
        self.on_change = on_change

        self.title("Настройки")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Вид по умолчанию").grid(row=0, column=0, sticky="w", pady=6)
        self.view_var = tk.StringVar(value=VIEW_LABELS[settings.default_view])
        ttk.Combobox(
            frame, textvariable=self.view_var, values=list(VIEW_LABELS.values()), state="readonly"
        ).grid(row=0, column=1, sticky="ew", pady=6)

        self.sound_var = tk.BooleanVar(value=settings.sound_enabled)
        ttk.Checkbutton(
            frame, text="Звук при напоминаниях", variable=self.sound_var
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=6)

        ttk.Label(frame, text="Интервал проверки напоминаний (сек)").grid(
            row=2, column=0, sticky="w", pady=6
        )
        self.interval_var = tk.IntVar(value=settings.reminder_poll_interval)
        ttk.Spinbox(frame, from_=5, to=600, textvariable=self.interval_var, width=8).grid(
            row=2, column=1, sticky="w", pady=6
        )

        ttk.Label(frame, text="Папка резервных копий").grid(row=3, column=0, sticky="w", pady=6)
        self.backup_dir_var = tk.StringVar(value=settings.last_backup_dir)
        row3 = ttk.Frame(frame)
        row3.grid(row=3, column=1, sticky="ew", pady=6)
        ttk.Entry(row3, textvariable=self.backup_dir_var).pack(side="left", fill="x", expand=True)
        ttk.Button(row3, text="...", width=3, command=self._choose_dir).pack(side="left", padx=(4, 0))

        ttk.Button(frame, text="Создать резервную копию сейчас", command=self._backup_now).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0)
        )

        button_bar = ttk.Frame(self, padding=(14, 0, 14, 14))
        button_bar.pack(fill="x")
        ttk.Button(button_bar, text="Отмена", command=self.destroy).pack(side="right")
        ttk.Button(button_bar, text="Сохранить", command=self._on_save).pack(side="right", padx=(0, 8))

        center_window(self, parent, 420, 260)

    def _choose_dir(self):
        chosen = filedialog.askdirectory(parent=self)
        if chosen:
            self.backup_dir_var.set(chosen)

    def _backup_now(self):
        try:
            path = self.storage.backup(self.backup_dir_var.get() or None)
        except OSError as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            return
        messagebox.showinfo("Резервная копия создана", path, parent=self)

    def _on_save(self):
        label_to_view = {v: k for k, v in VIEW_LABELS.items()}
        self.settings.default_view = label_to_view[self.view_var.get()]
        self.settings.sound_enabled = self.sound_var.get()
        self.settings.reminder_poll_interval = int(self.interval_var.get())
        self.settings.last_backup_dir = self.backup_dir_var.get()
        save_settings(self.settings)
        if self.on_change:
            self.on_change()
        self.destroy()
