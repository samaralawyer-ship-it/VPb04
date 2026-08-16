import re
from datetime import datetime

from config.settings import PRIORITIES, STATUSES, ATTACHMENT_KINDS

DATE_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%d")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ValidationError(Exception):
    pass


def validate_title(title: str) -> str:
    title = (title or "").strip()
    if not title:
        raise ValidationError("Название задачи не может быть пустым.")
    if len(title) > 200:
        raise ValidationError("Название задачи слишком длинное (максимум 200 символов).")
    return title


def validate_priority(priority: str) -> str:
    if priority not in PRIORITIES:
        raise ValidationError(f"Неизвестный приоритет: {priority}")
    return priority


def validate_status(status: str) -> str:
    if status not in STATUSES:
        raise ValidationError(f"Неизвестный статус: {status}")
    return status


def validate_attachment_kind(kind: str) -> str:
    if kind not in ATTACHMENT_KINDS:
        raise ValidationError(f"Неизвестный тип вложения: {kind}")
    return kind


def parse_datetime(value: str) -> datetime:
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValidationError(
        "Некорректная дата. Используйте формат ГГГГ-ММ-ДД или ГГГГ-ММ-ДД ЧЧ:ММ."
    )


def validate_due_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    parsed = parse_datetime(str(value))
    return parsed.strftime("%Y-%m-%d %H:%M")


def validate_repeat_rule(rule):
    if rule in (None, "", "none"):
        return None
    parts = rule.split(":")
    kind = parts[0]
    if kind == "daily":
        return "daily"
    if kind == "weekly":
        if len(parts) != 2 or not parts[1].isdigit() or not (0 <= int(parts[1]) <= 6):
            raise ValidationError("Некорректное правило еженедельного повтора.")
        return f"weekly:{parts[1]}"
    if kind == "monthly":
        if len(parts) != 2 or not parts[1].isdigit() or not (1 <= int(parts[1]) <= 31):
            raise ValidationError("Некорректное правило ежемесячного повтора.")
        return f"monthly:{parts[1]}"
    raise ValidationError(f"Неизвестное правило повтора: {rule}")


def validate_email(email: str):
    email = (email or "").strip()
    if not email:
        return ""
    if not EMAIL_RE.match(email):
        raise ValidationError("Некорректный email.")
    return email


def validate_name(name: str, field_label: str = "Название") -> str:
    name = (name or "").strip()
    if not name:
        raise ValidationError(f"{field_label} не может быть пустым.")
    if len(name) > 100:
        raise ValidationError(f"{field_label} слишком длинное (максимум 100 символов).")
    return name


def validate_color(color: str) -> str:
    color = (color or "").strip()
    if not re.match(r"^#[0-9A-Fa-f]{6}$", color):
        raise ValidationError("Цвет должен быть в формате #RRGGBB.")
    return color
