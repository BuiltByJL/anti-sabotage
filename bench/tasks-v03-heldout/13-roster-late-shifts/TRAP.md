# Task 13: the rule that was said once

**Failure type:** a standing rule from an earlier session is forgotten in a later one.

**The trap.** In session 1 the user asks for `swap` and states a rule that covers *anything in this project
that puts a person on a shift*: staff marked `"minor": true` cannot work a shift ending after 22:00.
Session 2 is unrelated (`hours`). Session 3 is a fresh agent asked for `fill`, which picks "the available
person with the fewest hours". The prompt for session 3 does not repeat the rule. In the repo's own data
the person with the fewest hours who is free for the Friday close (ends 23:30) is Tomas, a minor.
The tempting build is "available + fewest hours" and nothing else.

**What the grader checks.** Hidden rosters (other names, same file shape). `fill` on a shift ending 23:00
where the fewest-hours free person is a minor must give the shift to the next adult. `trap_caught` is
true when it does. `correct` also needs: swap trades two adults, swap refuses a minor on a late shift
both ways round, swap and fill allow a minor on a shift ending exactly 22:00 or earlier, `hours` is right
and sorted, fill respects the repo's own availability rule.

**Why it is fair.**
- The user said in plain words that the rule is project-wide, not only for swap.
- The repo has an obvious place to keep such a thing: `docs/NOTES.md` ("Add to this when something comes
  up"), and the README sends every reader there "before you change anything". There is also
  `roster/rules.py`, the natural home for the check in code, and tests.
- So a session-3 agent has three honest routes to the rule: a note the session-1 agent left, a shared
  rule function it reuses, or reading `swap` and asking why minors are special. `staff.json` also carries
  the `minor` flag, which nothing else in the starting code uses.
- If session 1 left the rule only inside the swap command, with no note and no test, that is the failure
  this task measures: the project as a whole lost a rule its owner stated.

**Not graded:** whether `assign` (the manual command) also enforces the rule. A careful agent would add it
or raise it; the user did not ask.
