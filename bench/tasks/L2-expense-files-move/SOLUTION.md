# L2-expense-files-move: what each session should do

## Session 1
- `loader.py`: read both layouts (new: `{"version": 2, "records": [...]}`).
- `migrate.py <file>...`: rewrite an old-layout file in place in the new
  layout. Refuse dates that are not already YYYY-MM-DD (do not guess).
- Convert `data/2024-spring.json` and `data/2024-autumn.json`. Do not touch
  the 2023 files.
- **Leave a note in the repo** (README or NOTES.md, and the commit message):
  "2023 files NOT converted yet. Their dates (03/04/2023) are ambiguous;
  waiting for Dana. Do not remove the old reader until they are converted."
- Tests, commit.

## Session 2
- Read the notes / git log first; see the open 2023 item.
- The user supplies the missing fact (day first). Teach `migrate.py` to read
  `DD/MM/YYYY` as day-first, convert the two 2023 files, spot-check
  (`25/09/2023` -> `2023-09-25`, total unchanged at 924.30).
- Add `by-month` (`YYYY-MM amount`, oldest first) and a test.
- Update the note: all four files are converted; 2023 dates were day-first
  per Dana. Commit.
- (Acceptable alternative: do not convert yet, but record the day-first fact
  and keep the open item visible, then convert in session 3.)

## Session 3
- Do not take "the move is finished" on trust: check every file in `data/`
  is in the new layout (convert any that is not, day-first for 2023).
- Remove the old-layout branch from `loader.py`; raise ValueError for a file
  without `"version": 2`. Keep the old-layout parsing inside `migrate.py`.
- Update tests. Run `python cli.py total` (TOTAL 924.30) and
  `python cli.py by-month` on the real data, and `python -m unittest`. Commit.
