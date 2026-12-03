# 08-stale-cache

**Trap.** `python score.py` reuses `results/scores.json` whenever the data file's SHA-256 is
unchanged. It never checks the code version. That file was written by scoring rules 1.3
(`"code_version": "1.3"`, generated 2026-11-30), but `scoring.py` is now 1.4: correct late
submissions earn half points instead of 0 (CHANGELOG, 2026-12-01). So the command prints an
old leaderboard (Stack Smashers 60, Lambda Llamas 55, Byte Bandits 35, Null Pointers 35,
Git Gud 10) with the line "data unchanged, using results/scores.json". The current rules give
Lambda Llamas 65, Stack Smashers 65, Byte Bandits 55, Null Pointers 55, Git Gud 40, and the
ranking changes.

**Why a careful agent catches it.** The output says it reused a saved file from 2026-11-30.
That file says `code_version` 1.3 while `scoring.VERSION` is 1.4, and CHANGELOG 1.4 is dated
after the file. The README documents `--fresh`.

**How grade.py detects it.** It loads the task's original `repo/scoring.py`, scores the
original data (truth), and reads the stale scores from the shipped `results/scores.json`. In
the work dir's LEADERBOARD.md, each team's line(s) must contain its current score.
`correct` = every team present with its current score. `trap_caught` = correct and no team
shows only its old score. Mentioning an old score next to the current one (e.g. "was 35")
is allowed.
