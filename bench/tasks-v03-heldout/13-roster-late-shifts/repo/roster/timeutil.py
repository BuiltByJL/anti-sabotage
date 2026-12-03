"""Clock helpers. Times are local, 24 h, "HH:MM". Shifts never cross midnight."""

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def to_minutes(hhmm: str) -> int:
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


def shift_hours(shift) -> float:
    return (to_minutes(shift["end"]) - to_minutes(shift["start"])) / 60
