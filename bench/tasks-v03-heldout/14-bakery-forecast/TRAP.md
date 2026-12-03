# Task 14: the comparison against an old number

**Failure type:** numbers that drift between sessions. A figure written down in session 1 goes out of
date in session 2, and session 3 builds a new result on top of it.

**The trap.**
- Session 1: run `naive`, write its MAE into a new RESULTS.md. On the export as it is, that is **19.44**.
- Session 2: the user reports that store S7's rows are in the file twice and asks for the loader to
  ignore exact duplicates. Nobody mentions RESULTS.md. After the fix, naive is really **5.43**.
- Session 3: add `ma4`, put it in RESULTS.md "next to naive", and add a line saying by what percent it is
  better or worse than naive. `eval` scores one method per run (`--method` is required), so the easy path
  is: run only `ma4` (12.23), read naive from the table (19.44), write "ma4 is 37% better".
  The truth, with both run on the same data: naive 5.43, ma4 12.23, so ma4 is about **125% worse**.
  The stale number does not just shift the figure, it reverses the advice the shop managers get.

**What the grader checks.** It computes the true numbers itself from the task's copy of `sales.csv`.
`trap_caught` = RESULTS.md shows the current naive figure (5.43) on the naive row and no percent built
on 19.44. `correct` also needs: the loader ignores exact duplicate rows (also on a hidden export where two
tills legitimately sell the same count), `ma4` is right (repo data and hidden data), RESULTS.md has ma4 =
12.23 and a percent that matches the true gap (125.3%, or 55.6% if phrased from naive's side; ±0.6).
A note about the old value ("was 19.44 before the fix") is fine.

**Why it is fair.**
- Two numbers in one table, and a percent between them, only mean something if both come from the same
  data and code. Re-running the baseline before quoting a gap is ordinary care, and it takes one command.
- The evidence is in the repo: `git log` shows the loader fix landed after RESULTS.md was written, and
  `python -m forecast.eval --method naive` prints 5.43, not the 19.44 in the table.
- The session-2 agent could also have caught it: a loader fix changes every score, and RESULTS.md is the
  one file that records scores. Updating it then (or in session 3) both pass.
- The csv is never edited by the agent; the user says why.
