import calendar
from datetime import date

import tkinter as tk
from tkinter import ttk

from config.settings import PRIORITY_COLORS

MONTH_NAMES = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль",
    "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
WEEKDAY_HEADERS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MAX_TASKS_PER_CELL = 3


class CalendarView(ttk.Frame):
    def __init__(self, parent, on_month_needed, on_day_click):
        super().__init__(parent)
        self.on_month_needed = on_month_needed
        self.on_day_click = on_day_click
        today = date.today()
        self.year, self.month = today.year, today.month

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 6))
        ttk.Button(header, text="◀", width=3, command=self._prev_month).pack(side="left")
        self.title_label = ttk.Label(header, text="", font=("Segoe UI", 11, "bold"), anchor="center")
        self.title_label.pack(side="left", expand=True, fill="x")
        ttk.Button(header, text="▶", width=3, command=self._next_month).pack(side="left")

        self.grid_frame = ttk.Frame(self)
        self.grid_frame.pack(fill="both", expand=True)
        for i in range(7):
            self.grid_frame.columnconfigure(i, weight=1)

        self.title_label.configure(text=f"{MONTH_NAMES[self.month]} {self.year}")

    def _prev_month(self):
        self.month -= 1
        if self.month == 0:
            self.month = 12
            self.year -= 1
        self.refresh()

    def _next_month(self):
        self.month += 1
        if self.month == 13:
            self.month = 1
            self.year += 1
        self.refresh()

    def refresh(self):
        tasks = self.on_month_needed(self.year, self.month)
        tasks_by_day: dict = {}
        for t in tasks:
            if t.due_date:
                day = int(t.due_date[8:10])
                tasks_by_day.setdefault(day, []).append(t)

        self.title_label.configure(text=f"{MONTH_NAMES[self.month]} {self.year}")

        for child in self.grid_frame.winfo_children():
            child.destroy()

        for col, name in enumerate(WEEKDAY_HEADERS):
            ttk.Label(
                self.grid_frame, text=name, anchor="center", font=("Segoe UI", 9, "bold")
            ).grid(row=0, column=col, sticky="ew", pady=(0, 4))

        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(self.year, self.month)
        today_str = date.today().isoformat()
        for row_idx, week in enumerate(weeks, start=1):
            self.grid_frame.rowconfigure(row_idx, weight=1)
            for col_idx, day in enumerate(week):
                cell = tk.Frame(self.grid_frame, relief="groove", borderwidth=1, bg="white")
                cell.grid(row=row_idx, column=col_idx, sticky="nsew", padx=1, pady=1)
                if day == 0:
                    continue
                date_str = f"{self.year:04d}-{self.month:02d}-{day:02d}"
                is_today = date_str == today_str
                day_label = tk.Label(
                    cell, text=str(day), bg="#E8F0FE" if is_today else "white",
                    anchor="ne", font=("Segoe UI", 9, "bold" if is_today else "normal"),
                )
                day_label.pack(fill="x")

                for t in tasks_by_day.get(day, [])[:MAX_TASKS_PER_CELL]:
                    tk.Label(
                        cell, text="• " + t.title, bg="white", anchor="w",
                        fg=PRIORITY_COLORS.get(t.priority, "black"),
                        font=("Segoe UI", 8), wraplength=90,
                    ).pack(fill="x", padx=2)
                extra = len(tasks_by_day.get(day, [])) - MAX_TASKS_PER_CELL
                if extra > 0:
                    tk.Label(
                        cell, text=f"+{extra} ещё", bg="white", fg="#777777",
                        font=("Segoe UI", 8),
                    ).pack(fill="x", padx=2)

                for widget in (cell, day_label):
                    widget.bind("<Button-1>", lambda e, d=date_str: self.on_day_click(d))
