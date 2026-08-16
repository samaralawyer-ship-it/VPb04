import tkinter as tk
from tkinter import ttk

try:
    import winsound
except ImportError:
    winsound = None

from gui.widgets import center_window


def show_reminder_popup(root: tk.Misc, title: str, message: str, sound_enabled: bool = True) -> None:
    if sound_enabled and winsound is not None:
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except RuntimeError:
            pass

    popup = tk.Toplevel(root)
    popup.title("Напоминание")
    popup.resizable(False, False)
    popup.attributes("-topmost", True)

    frame = ttk.Frame(popup, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text="🔔 " + title, font=("Segoe UI", 11, "bold"), wraplength=320).pack(
        anchor="w", pady=(0, 8)
    )
    ttk.Label(frame, text=message, wraplength=320, justify="left").pack(anchor="w", pady=(0, 16))
    ttk.Button(frame, text="ОК", command=popup.destroy).pack(anchor="e")

    center_window(popup, root, 360, 160)
    popup.transient(root)
    popup.focus_force()
