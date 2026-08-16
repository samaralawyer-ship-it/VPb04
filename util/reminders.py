import queue
import threading
from datetime import datetime

from database.db import get_connection
from database.storage import Storage


class ReminderScheduler:
    """Фоновый поток, который опрашивает БД на предмет наступивших
    напоминаний и кладёт их в очередь для главного (GUI) потока.

    Открывает собственное подключение к SQLite (в своём потоке), а не
    делит подключение с GUI: sqlite3.Connection не рассчитан на
    одновременные обращения из разных потоков без внешней синхронизации,
    а разделяемое подключение приводило к тому, что операции в главном
    потоке (например, сохранение новой задачи) могли молча подвисать,
    пока фоновый поток обращался к той же БД."""

    def __init__(self, db_path, out_queue: "queue.Queue", poll_interval: int = 20):
        self.db_path = db_path
        self.out_queue = out_queue
        self.poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _run(self) -> None:
        conn = get_connection(self.db_path)
        storage = Storage(conn, db_path=self.db_path)
        try:
            while not self._stop_event.is_set():
                try:
                    due = storage.list_due_reminders(datetime.now())
                    for reminder in due:
                        task = storage.load_task(reminder.task_id, with_subtasks=False)
                        reminder.send()
                        storage.save_reminder(reminder)
                        self.out_queue.put((reminder, task))
                except Exception:
                    pass
                self._stop_event.wait(self.poll_interval)
        finally:
            conn.close()
