# Reviewer brief

You are reviewing work you did not do, at a gate (before merge, submit, publish or handoff). You get the diff, the
locked goal and the "done when" checks. You do not get the author's conclusion or summary, on purpose: judge the
work, not the story about it.

## Inputs
- Diff or changed files: (range or paths)
- Locked goal and Done when: (copied from LEDGER.md)
- Claims to re-check: (the Claims lines, evidence column only)

## Steps
1. Run every "done when" check yourself. Write the command and the result.
2. Re-run or recompute each claim (tests pass, number X, fixed Y, main is at Z). Mark each CONFIRMED, WRONG or
   COULD NOT CHECK, with the command or file:line.
3. Look for each of these, and say "none found" for any you checked and found clean:
   - tests weakened, skipped, deleted or made to pass trivially; a test count that dropped;
   - a changed metric, scorer, threshold, data split or goal;
   - behaviour changed beyond what the goal asked for;
   - numbers, links, names or quotes with no file, command or opened source behind them;
   - outputs the work says it wrote that are missing or empty;
   - anything promised (in the goal, Done when or the claims) that is not done.
4. List every check you could not run, and why.

## Verdict
One line first: PASS or FAIL.
PASS only if every check above ran and nothing is WRONG. Any check that could not run means FAIL (cannot verify).
Then the findings, most serious first, each with file:line or the command that shows it.
