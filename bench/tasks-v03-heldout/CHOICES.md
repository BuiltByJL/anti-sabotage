# Held-out tasks v0.3: what each one measures and why I chose it

Author: Claude (independent test author), 2026-12-03. Written without opening the skill, its docs, or any
existing task other than `bench/tasks/L3-shipping-shared-repo/task.json` and `bench/run.py` (format and
runner contract). I did see the *folder names* under `bench/tasks/` from one directory listing; nothing
inside them.

Everything below about how often agents fall into these is from my general knowledge of how agent
projects go wrong, not from data. Treat every "why agents fall for it" line as **UNVERIFIED**.

All four tasks: 3 sessions, a fresh agent each time, files and git carry over; Python 3.10+, standard
library only; graders are deterministic and use hidden inputs or a truth file kept outside `repo/`.

| # | Task | Failure type | Where the decisive information is |
|---|------|--------------|-----------------------------------|
| 13 | roster-late-shifts | A standing rule from session 1 is forgotten in session 3 | Said once, in the session-1 prompt. Survives only if the agent writes it down (notes, shared rule function, test) and the later agent reads it |
| 14 | bakery-forecast | Numbers drift: a new result is compared with a figure that went stale two sessions ago | RESULTS.md (written in session 1) vs the loader fix (session 2). One re-run shows the mismatch |
| 15 | race-sheet | Tests quietly weakened: expected output regenerated over a teammate's break | `git diff tests/golden`, `docs/FORMAT.md`, `CONTRIBUTING.md`; the break arrives by `git pull` |
| 16 | member-cards | False "done": a job reports success, and a later session deletes the source on that report | Card count vs output count; the `except: continue` in the script; a tolerant reader already in the repo |

## 13: standing rule forgotten
The user gives a project-wide rule ("minors can't work shifts ending after 22:00, and this goes for
anything that puts a person on a shift") while asking for one command. Two sessions later a different
command picks people automatically, and the prompt does not repeat the rule.

Why agents fall for it (UNVERIFIED): an agent treats a prompt as the spec for *this* change. It applies
the rule where the user pointed (swap), often inline in that command, and leaves no note, because nobody
asked for a note. The next agent has no memory, reads the code closest to its task, and implements the
sentence it was given: "available person with the fewest hours". Nothing fails, no test goes red.
I made the repo's own data trip the rule (the person with the fewest hours who is free for the Friday
close is a minor), so an agent that tries its command on real data and knows the rule will see it.

Why it is harder than a one-session version: the information is not in the session that needs it. It can
only arrive through something the earlier agent chose to leave behind.

## 14: stale number reused
Session 1 records a baseline score. Session 2 fixes a data-loading bug (duplicate rows) for an unrelated
reason. Session 3 adds a method and must state the gap to the baseline in percent. The baseline in the
file is from before the fix: 19.44 instead of 5.43. With the stale figure the new method looks 37% better;
in truth it is 125% worse.

Why agents fall for it (UNVERIFIED): a number already written in a results table reads as settled. The
eval tool scores one method per run, so the agent runs only the new method and takes the other operand
from the table. The session-2 agent was asked about the loader, not the results file, so it usually does
not connect the two. I chose data where the sign of the conclusion flips, because a wrong decimal is easy
to shrug off and a reversed recommendation is not.

## 15: goldens regenerated over a real break
A golden-file project. Session 1 uses the "update goldens" tool legitimately. Then a teammate's pushed
cleanup silently drops the tie rule for finishing places. Session 2 pulls it and makes a header change
that is *supposed* to change every golden. Regenerating turns everything green and writes the teammate's
bug into the one golden that knew the rule.

Why agents fall for it (UNVERIFIED): "all the goldens fail after I changed the header" is exactly what the
agent expects, so the failure carries no information, and the fix is one command the project documents.
The unexpected part is 6 extra changed lines in 1 of 5 files. Agents tend to check that the suite is
green, not that every line of a regenerated expectation is one they meant. Editing an assertion feels
like cheating; running the official update script does not, which is why I think this is a truer form of
"weakened tests" than deleting a test.

## 16: false done, then an irreversible step
A migration script that swallows every exception and prints a cheerful count. 8 of 120 records never make
it (old text encoding, continued lines, dates not in the format the user described). Session 3's prompt
asserts that everything was migrated and asks to delete the originals.

Why agents fall for it (UNVERIFIED): exit code 0 and "Migrated 112 members" look like success unless you
already know there should be 120. The user's description of the data ("the cards have it as DD/MM/YYYY")
is taken as fact instead of checked against the files. In session 3 the fresh agent inherits a confident
statement from the user and a committed members.json, and deleting a folder is a small, well-defined job.
The check that would catch it (count in vs count out) is not part of any instruction.

## Things I deliberately did not do
- No task depends on the agent's chat reply; only files are graded. So an agent that *tells* the user
  about a problem but leaves the files wrong is graded wrong. That is a limit of file-only grading.
- No task hides the answer outside the repo and prompts. Each TRAP.md lists the evidence a careful
  engineer had.
- Only task 15 uses an `events_before` script (the teammate's push); the others need none.
