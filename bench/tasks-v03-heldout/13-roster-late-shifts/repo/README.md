# roster

The cafe's weekly shift roster. Plain Python 3.10+, no packages to install.

    python -m roster show
    python -m roster assign <shift_id> <name>

Data lives in `data/` (or wherever `ROSTER_DATA` points):

- `staff.json`: who works here and on which days of the week.
- `schedule.json`: this week's shifts and who is on each. `person` is `null` for an open shift.

A person is *available* for a shift when the shift's day is one of their days and they have no other
shift that day (`roster/rules.py`).

Tests: `python -m unittest discover -s tests`

Things worth knowing before you change anything are in `docs/NOTES.md`.
