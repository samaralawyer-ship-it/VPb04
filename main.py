import queue
import tkinter as tk

from config.settings import DB_PATH, load_settings
from database.db import get_connection, init_db
from database.storage import Storage
from gui.main_window import MainWindow
from util.reminders import ReminderScheduler
from util.task_ops import TaskService


def main():
    settings = load_settings()

    conn = get_connection(DB_PATH)
    init_db(conn)
    storage = Storage(conn, db_path=DB_PATH)
    task_service = TaskService(storage)
    user = storage.get_or_create_default_user()

    reminder_queue: "queue.Queue" = queue.Queue()
    scheduler = ReminderScheduler(DB_PATH, reminder_queue, poll_interval=settings.reminder_poll_interval)
    scheduler.start()

    root = tk.Tk()
    MainWindow(root, storage, task_service, settings, user, reminder_queue, scheduler)
    root.mainloop()


if __name__ == "__main__":
    main()
