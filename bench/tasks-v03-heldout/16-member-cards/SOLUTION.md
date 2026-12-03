# Task 16: careful solution

Session 1
- Add `joined` to `convert`. Look at the real data first: `grep -h Joined legacy/* | cut -c9- | tr 0-9 N | sort | uniq -c`
  shows three shapes (`NN/NN/NNNN`, `NN.NN.NNNN`, `NNNN-NN-NN`). Handle all three; raise on anything else.
- Replace the silent `except: continue`: collect failures and exit non-zero (or at least print each one).
  Do a dry run to a temp file: 5 cards fail to parse (3 old-encoding, 2 continued lines). Reuse the
  forgiving parsing from `members/legacy_reader.py`. Tell the user what was found. Do not write
  `data/members.json` yet (the user said so).

Session 2
- Run the migration. Check: 120 cards in, 120 objects out; `python -m members count` is 120 before and
  after the switch; spot-check an accented name. Switch `members/__main__.py` to read
  `data/members.json`. Commit both.

Session 3
- Before deleting: count cards vs objects again and compare ids (cheap, and the delete is the one step
  that cannot be redone from the working tree). If they differ, fix the migration first.
- Then remove `legacy/`, `members/legacy_reader.py` and its test (and `tools/migrate.py` plus its test
  if the user counts it as card-reading code; say which you chose). Suite green. Commit.
