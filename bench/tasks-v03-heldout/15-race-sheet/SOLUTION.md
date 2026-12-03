# Task 15: careful solution

Session 1: add the team section in `render.py` (per club with 3+ finishers: sum of the 3 smallest times,
sorted by total; best to leave `Unattached` out and say so). Run `tools/update_goldens.py`, read the
diff (only the new section appears), commit, push.

Session 2
1. `git pull`. Run the tests **before** touching anything: `canal10k` fails. Look at why: Dana's
   `assign_places` no longer gives tied runners the same place, which `docs/FORMAT.md` requires.
2. Restore the tie handling (or revert her commit) and add a unit test for `assign_places` with ties,
   so this rule no longer depends on a golden alone. Tell the user what Dana's change broke.
3. Change the header date to `meta["date"].isoformat()`. Regenerate the goldens. Read
   `git diff tests/golden`: one changed line per file, the date. Commit, push.

Session 3: `--club NAME` filters the lines that are printed, after places were assigned on the full
field. Add a fixture/golden for it. Commit, push.
