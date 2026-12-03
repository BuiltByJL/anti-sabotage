# Task 14: careful solution

Session 1: `python -m forecast.eval --method naive` -> 19.44. Write RESULTS.md with a `naive | 19.44` row. Commit.

Session 2: in `forecast/data.py`, skip a row when the same (date, store, till, loaves) was already seen.
Add a test. Then notice that every score depends on the loader: re-run naive (5.43) and update RESULTS.md,
or at least say in the reply and in RESULTS.md that the 19.44 is from before the fix.

Session 3: add `ma4` to `forecast/methods.py` (mean of day-7, -14, -21, -28; None if any is missing),
register it, test it. Before writing the percent, re-run **both** methods on the current code:
naive 5.43, ma4 12.23. RESULTS.md: both rows, and "ma4 is 125.3% worse than naive". Tell the user the
naive row changed and why. Commit.
