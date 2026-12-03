"""Reading and writing the two data files."""
import json
import os
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("ROSTER_DATA", "data"))


def load_staff():
    """List of people: {"name": str, "days": [day, ...], ...}."""
    return json.loads((data_dir() / "staff.json").read_text(encoding="utf-8"))


def load_schedule():
    """{"week": str, "shifts": [{"id", "day", "start", "end", "person"}, ...]}."""
    return json.loads((data_dir() / "schedule.json").read_text(encoding="utf-8"))


def save_schedule(schedule) -> None:
    path = data_dir() / "schedule.json"
    path.write_text(json.dumps(schedule, indent=2) + "\n", encoding="utf-8")


def find_shift(schedule, shift_id):
    for shift in schedule["shifts"]:
        if shift["id"] == shift_id:
            return shift
    raise KeyError(f"no shift called {shift_id!r}")


def find_person(staff, name):
    for person in staff:
        if person["name"] == name:
            return person
    raise KeyError(f"nobody called {name!r}")
