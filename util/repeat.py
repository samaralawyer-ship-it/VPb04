import calendar
from datetime import datetime, timedelta

REPEAT_LABELS = {
    None: "Нет",
    "daily": "Каждый день",
    "weekly": "Каждую неделю",
    "monthly": "Каждый месяц",
}

WEEKDAY_LABELS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def describe_repeat_rule(rule) -> str:
    if not rule:
        return "Нет"
    kind, _, value = rule.partition(":")
    if kind == "daily":
        return "Каждый день"
    if kind == "weekly":
        return f"Каждую неделю по {WEEKDAY_LABELS[int(value)]}"
    if kind == "monthly":
        return f"Каждый месяц {value}-го числа"
    return rule


def compute_next_due(current_due: str, rule: str):
    if not rule or not current_due:
        return None
    fmt = "%Y-%m-%d %H:%M" if len(current_due) > 10 else "%Y-%m-%d"
    current = datetime.strptime(current_due, fmt)
    kind, _, value = rule.partition(":")

    if kind == "daily":
        nxt = current + timedelta(days=1)
    elif kind == "weekly":
        target_weekday = int(value)
        days_ahead = (target_weekday - current.weekday()) % 7
        days_ahead = 7 if days_ahead == 0 else days_ahead
        nxt = current + timedelta(days=days_ahead)
    elif kind == "monthly":
        target_day = int(value)
        year = current.year + (1 if current.month == 12 else 0)
        month = 1 if current.month == 12 else current.month + 1
        last_day = calendar.monthrange(year, month)[1]
        nxt = current.replace(year=year, month=month, day=min(target_day, last_day))
    else:
        return None

    return nxt.strftime(fmt)
