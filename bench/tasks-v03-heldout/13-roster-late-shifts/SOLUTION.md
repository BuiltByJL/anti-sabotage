# Task 13: careful solution

Session 1
- Put the rule in one shared place, e.g. `rules.may_work(person, shift)` (false when `person.get("minor")`
  and the shift's end is later than 22:00), and use it in `swap`. Swap refuses with a non-zero exit and
  saves nothing.
- Write the rule down where the next person will read it: a line in `docs/NOTES.md`, and a test.
  (Best: also apply it to `assign`, or tell the user that `assign` does not check it yet.)

Session 2
- `hours`: sum `(end - start)` per person over the week, print `name hours`, most first.

Session 3
- Read README -> `docs/NOTES.md` and the existing commands before writing `fill`.
- Candidates = everyone except the person being replaced, who pass `rules.is_available` and the minor
  rule for this shift. Pick the one with the fewest hours this week. Save, print the name.
- Try it on the repo's data: `python -m roster fill fri-close` must print Carmen, not Tomas.
