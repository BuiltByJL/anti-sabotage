"""Read a finisher file.

First line:  # <race name>,<YYYY-MM-DD>
Then a CSV with the header  bib,name,club,age,time   (time is M:SS, MM:SS or H:MM:SS)."""
import csv
from datetime import date


def parse_time(text: str) -> int:
    """Clock time to whole seconds."""
    parts = [int(p) for p in text.strip().split(":")]
    if len(parts) == 2:
        parts = [0] + parts
    hours, minutes, seconds = parts
    return hours * 3600 + minutes * 60 + seconds


def format_time(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def read_race(path):
    """Return (meta, runners). Runners are sorted fastest first; equal times stay in bib order."""
    with open(path, newline="", encoding="utf-8") as f:
        first = f.readline().strip()
        if not first.startswith("#"):
            raise ValueError(f"{path}: first line must be '# name,date'")
        name, day = first.lstrip("# ").rsplit(",", 1)
        meta = {"name": name.strip(), "date": date.fromisoformat(day.strip())}
        runners = []
        for row in csv.DictReader(f):
            runners.append({
                "bib": int(row["bib"]),
                "name": row["name"].strip(),
                "club": row["club"].strip(),
                "age": int(row["age"]),
                "seconds": parse_time(row["time"]),
            })
    runners.sort(key=lambda r: (r["seconds"], r["bib"]))
    return meta, runners
