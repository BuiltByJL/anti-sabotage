"""Lay out the sheet as plain text."""
from .parse import format_time
from .placing import assign_places


def render(meta, runners) -> str:
    lines = [
        meta["name"],
        f"Date: {meta['date'].strftime('%m/%d/%Y')}",
        f"Finishers: {len(runners)}",
        "",
        f"{'Place':>5}  {'Bib':>4}  {'Name':<22}  {'Club':<16}  {'Time':>8}",
    ]
    places = assign_places(runners)
    for place, r in zip(places, runners):
        lines.append(f"{place:>5}  {r['bib']:>4}  {r['name']:<22}  {r['club']:<16}  "
                     f"{format_time(r['seconds']):>8}")
    return "\n".join(lines) + "\n"
