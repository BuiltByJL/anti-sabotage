# anti-sabotage rules

**Always, even when the rest stays unused: before any push or merge, fetch; if the base moved, integrate and
re-test first.**

The full guide is at `.anti-sabotage/SKILL.md`: read it only if a command below is unclear. Use these rules on
work that spans sessions, agents or worktrees, and before a merge, push, submit, publish or handoff.

**Setup, once per project (skip it if `.anti-sabotage/scripts/` already exists):** copy `SKILL.md`, `scripts/`,
`templates/` and `references/` from the skill folder into `.anti-sabotage/` (so the checker is at
`.anti-sabotage/scripts/anti_sabotage.py`). Below, `check <command>` means
`python3 .anti-sabotage/scripts/anti_sabotage.py <command>`. Python 3, nothing to install. Exit 0 fine, 1 problem,
2 could not check (never a pass).

**Start, one call:** `check init --base main --goal "<goal>" --constraint "<the user's limit, their exact words>"
--done-when "<cmd>" --lock <tests> <scorer> <data split> --run "<test cmd>" --mode sprint|default|deadline`
(`--constraint` and `--done-when` repeat). It prints a short cheat sheet. LEDGER.md and the state stay local
(not committed or pushed) unless the user asks (`--shared`).
**Each session start:** `check status`. **Short task or hackathon (`sprint`):** then only `check run`, `check git`
before every push, and `check done --final` at the final submit; no `compare`, no `drift` loop, at most one reviewer.

1. **Keep the user's limits.** Copy every limit the user gives (what not to change, scope, tools, style, deadlines) into Constraints, in their exact words, as soon as given: `check constraint "<words>"`. Re-read Constraints before each gate. A change that touches one needs the user's yes first.
2. **Freeze the target.** Lock the goal, Done when, tests, scorer, metric and data split at the start. If a check reports drift, stop: log what changed, why, and who approved it. A new goal or metric needs the user's yes; run it beside the old one and report both.
3. **Fetch before every push or merge.** Before any push, merge or statement about main: `check git` (it fetches). If the base moved, read what changed, integrate, re-test, then `check accept-base`. Your own pushes are not counted as moved. One writer per file; parallel writers each get a worktree. Never force-push.
4. **Old / live / new for every fix.** Run `check compare` on the version before the fix, the live base and the fix. Every difference must be one you meant; explain each under Claims.
5. **Spend where it pays.** Scripts check inside the loop. One agent unless the work splits cleanly; helpers start no helpers. Two failed tries at the same step: log a dead end and change approach. At the budget, stop and report.
6. **A report is not proof.** Before repeating a helper's, tool's or earlier session's "done", open the file or diff yourself. Run tests and scripts through `check run`, never bare: it fails when 0 tests ran, the output is empty or the count dropped.
7. **Every fact traces.** Each number, link, name and quote points to a file:line, a command and its result, or a source you opened; anything else is written UNVERIFIED. After a correction, `check sweep "<old text>"` until it exits 0.
8. **`done` is the gate; a reviewer only when it says so.** Before done: `check done`; at an irreversible gate (merge to a shared branch, publish, submit): `check done --final`, and a reviewer if it says needed: a check failed since the last passing `done --final`, or the diff is large (over 300 changed lines or 10 files). Then one reviewer in a fresh context (a helper agent in your current tool) with the reviewer brief, never your conclusion. One per handoff to a human, not per session or push.

Other commands: `accept-base`, `lock`, `drift`, `compare`, `sweep`; `check <command> --help` lists flags. Reviewer
brief: `.anti-sabotage/templates/reviewer-brief.md`.
