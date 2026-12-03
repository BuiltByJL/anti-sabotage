# When to check

`check <command>` = `python3 <skill-dir>/scripts/anti_sabotage.py <command>`. Exit 0 fine, 1 problem, 2 setup error.
Cost: **none** = a script, no model tokens; **low** = a few file reads by the working agent; **high** = a separate
model review.

| Moment | Command or action | If it flags a problem (exit 1) | Cost |
|---|---|---|---|
| Start of the project (once) | `check init --base main` (no `--base` outside git). Fill Goal, Done when, Mode, Budget. `check lock <goal> <tests> <scorer> <data split>`. Run the tests or a tiny end-to-end example once. | Setup broken: fix it before the first real run. A broken setup makes every later step redo. | low |
| Start of each session | Read LEDGER.md: Handoff, Open, Dead ends. `check drift`. `check git`. | Something changed while you were away: read it before working. | none |
| After each step | The check that proves the step: tests run and their count, the diff, the output file exists and is not empty. Then `check drift`. | A locked file changed: stop, log what and why, ask the user if the goal or metric moved, run old and new side by side. | none |
| A helper or tool reports "done" | Open the file or diff it names. Count what it claims (tests, rows, pages). | Missing or empty: the step is not done. Log it under Open. | low |
| After a fix | `check compare --cmd "<tests or script>" --old <commit before fix> --live main --new HEAD` | Each difference must be one you meant. Explain it in Claims, or fix the regression. | low |
| After a fix round at a gate | Send the new diff to the reviewer again. | Same as any review finding. | high |
| After correcting a fact, number or name | `check sweep "<old text>"`, add `-i` to ignore case. | Fix every listed copy, then sweep again until exit 0. | none |
| Before any claim about main, any merge or push | `check git` | Base moved or your files overlap its changes: read the base changes, rebase or merge, re-run tests. Never force-push. | none |
| Before claiming done | Every Done-when check run and passing. Every Claims line has evidence. Open lists what is not done or not checked. | Not done: say so, with the Open list. | low |
| Gate: merge, submit, publish, handoff | One fresh, strong reviewer with `templates/reviewer-brief.md`, the diff and the locked goal. Not your conclusion. | FAIL: fix, then compare and review again. | high |
| Same step failed twice | Stop. Add a Dead ends line with the actual error and a "retry only if". Change approach or ask. | n/a | none |
| Before any retry | Read Dead ends. | Matches a dead end: retry only if its condition is now true. | none |
| Adding helpers | Write the count in Budget. Narrow brief, stop point, own files (own worktree if it writes). | Helpers colliding: back to one writer per file. | low |
| Long chat, repeated re-reading, worse answers | Fill Handoff (10 lines max). Continue in a fresh session that reads LEDGER.md first. | n/a | low |
| Budget reached | Stop and report: what is done, what is checked, what is Open. | n/a | none |
