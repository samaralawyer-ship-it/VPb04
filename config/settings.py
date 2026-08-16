import json
from dataclasses import asdict, dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "todo.db"
CONFIG_PATH = DATA_DIR / "settings.json"
BACKUP_DIR = DATA_DIR / "backups"
ATTACHMENTS_DIR = DATA_DIR / "attachments"

PRIORITIES = ["low", "medium", "high"]
PRIORITY_LABELS = {"low": "Низкий", "medium": "Средний", "high": "Высокий"}
PRIORITY_COLORS = {"low": "#4C9F70", "medium": "#D8A320", "high": "#D9534F"}

STATUSES = ["todo", "in_progress", "done"]
STATUS_LABELS = {"todo": "Сделать", "in_progress": "В работе", "done": "Готово"}

DEFAULT_TAGS = [
    ("Семейная", "#4C9F70"),
    ("Рабочая", "#4C79A5"),
    ("Хобби", "#B37FEB"),
]

ATTACHMENT_KINDS = ["file", "link", "note"]
ATTACHMENT_KIND_LABELS = {"file": "Файл", "link": "Ссылка", "note": "Заметка"}

VIEWS = ["list", "kanban", "calendar"]


@dataclass
class AppSettings:
    default_view: str = "list"
    sound_enabled: bool = True
    reminder_poll_interval: int = 20
    last_backup_dir: str = str(BACKUP_DIR)


def load_settings() -> AppSettings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        settings = AppSettings()
        save_settings(settings)
        return settings
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        defaults = asdict(AppSettings())
        defaults.update(raw)
        return AppSettings(**defaults)
    except (json.JSONDecodeError, TypeError, ValueError):
        return AppSettings()


def save_settings(settings: AppSettings) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8"
    )
