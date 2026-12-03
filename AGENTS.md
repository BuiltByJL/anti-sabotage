# anti-sabotage rules

From the anti-sabotage skill. The full guide is at `.anti-sabotage/SKILL.md`: read it before the first gate.
Use these rules on work that spans sessions, agents or worktrees, and before a merge, push, submit, publish or handoff.

**Setup, once per project (skip it if `.anti-sabotage/scripts/` already exists):** copy `SKILL.md`, `scripts/`,
`templates/` and `references/` from the skill folder into `.anti-sabotage/` (so the checker is at
`.anti-sabotage/scripts/anti_sabotage.py`). Below, `check <command>` means
`python3 .anti-sabotage/scripts/anti_sabotage.py <command>`. Python 3, nothing to install. Exit 0 fine, 1 problem,
2 could not check (never a pass).

**Start:** `check init --base main`. In LEDGER.md fill Goal, Constraints (the user's limits, in their exact words)
and Done when. `check lock LEDGER.md <tests> <scorer> <data split>`.
**Short task or hackathon:** write `sprint` under Mode. Then only init, lock, `check run`, `check git`, and at the
final submit `check done` plus one fresh review.

1. **Keep the user's limits.** Copy every limit the user gives (what not to change, scope, tools, style, deadlines) into Constraints in LEDGER.md, in their exact words, as soon as it is given. Re-read Constraints before each gate. A change that touches one needs the user's yes first.
2. **Freeze the target.** Lock the goal, Done when, tests, scorer, metric and data split at the start. If `check drift` exits 1, stop: log what changed, why, and who approved it. A new goal or metric needs the user's yes; run it beside the old one and report both.
3. **Fresh git state.** Run `check git` right before any statement about main and before any merge or push. On MOVED, read what changed on the base, then `check accept-base`. One writer per file; parallel writers each get a worktree. Never force-push.
4. **Old / live / new for every fix.** Run `check compare` on the version before the fix, the live base and the fix. Every difference must be one you meant; explain each under Claims.
5. **Spend where it pays.** Scripts check inside the loop; a model reviews only at the gate. One agent unless the work splits cleanly; helpers start no helpers. Two failed tries at the same step: log a dead end and change approach. At the budget, stop and report.
6. **A report is not proof.** Before repeating a helper's, tool's or earlier session's "done", open the file or diff yourself. Run tests and scripts through `check run`, never bare: it fails when 0 tests ran, the output is empty or the count dropped.
7. **Every fact traces.** Each number, link, name and quote points to a file:line, a command and its result, or a source you opened; anything else is written UNVERIFIED. After a correction, `check sweep "<old text>"` until it exits 0.
8. **One gate, one fresh reviewer.** Before done, merge, submit or publish: `check done`, then one strong reviewer in a fresh context (a helper agent in your current tool; nothing to install) given the reviewer brief, never your conclusion. Note "same model" on the claim line; a different model is a bonus. A fix round gets one re-review of the changed lines.

Commands: `run [--label NAME] -- <command...>` (command unquoted), `drift`, `git`, `accept-base`, `compare`,
`sweep`, `done`. Run `check <command> --help` for the flags. Commit LEDGER.md; committing
`.anti-sabotage/state.json` is recommended but optional.
