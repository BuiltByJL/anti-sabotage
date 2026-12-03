# When to check

`check <command>` = `python3 <skill-dir>/scripts/anti_sabotage.py <command>`. Exit 0 fine, 1 problem, 2 could not
check or setup error (never a pass).
Cost: **none** = a script, no model tokens; **low** = a few file reads by the working agent; **high** = a separate
model review. **Sprint** = whether the step runs in sprint mode.

| Moment | Command or action | If it flags a problem (exit 1) | Cost | Sprint |
|---|---|---|---|---|
| Start of the project (once) | `check init --base main` (no `--base` outside git). Fill Goal, Constraints (user's exact words), Done when, Mode, Budget. `check lock LEDGER.md <tests> <scorer> <data split>`. `check run -- <tests>` once. | Setup broken (e.g. `lock` matched 0 files, or `run` counted 0 tests): fix it before the first real run. A broken setup makes every later step redo. | low | yes |
| The user adds a limit mid-task | Copy it into Constraints, in their words. | n/a | none | yes |
| Start of each session | Read LEDGER.md: Constraints, Handoff, Open, Dead ends. `check drift`. `check git`. | Something changed while you were away: read it before working. | none | yes |
| After each step | `check run -- <the check that proves the step>` (command unquoted after `--`), then `check drift`. | `run`: the command failed, printed nothing, ran 0 tests (skipped and xfailed don't count), gave no readable count after a known one, or ran fewer tests than this label's highest count. Find out why before going on. If you cut tests on purpose (and logged why), `check run --accept-count N -- <command>`. A warning that a new label runs fewer tests than a similar command: check you did not drop tests by renaming. `drift` lists ADDED, REMOVED or CHANGED locked files: stop, log what and why, ask the user if the goal, a constraint or the metric moved, run old and new side by side. | none | yes |
| A change would touch a constraint | Stop and ask the user. Log the answer under Constraints. | n/a | none | yes |
| A helper or tool reports "done" | Open the file or diff it names. Re-run its check with `check run`. | Missing or empty: the step is not done. Log it under Open. | low | yes |
| After a fix | `check compare --cmd "<tests or script>" --old <commit before fix> --live main --new HEAD` | Each difference must be one you meant. Explain it in Claims, or fix the regression. TIMED OUT or NOT FOUND on one version is a difference (exit 1): find out why that version hangs or lacks the command. Exit 2 (every version failed the same way): it did not compare; fix the setup or `--timeout`, do not count it. Uncommitted LEDGER.md is ignored, so no commit is needed after `run`. | low | shared code only |
| After correcting a fact, number or name | `check sweep "<old text>"`, add `-i` to ignore case. LEDGER.md is skipped unless `--include-ledger`. | Fix every listed copy, then sweep again until exit 0. | none | yes |
| Before any claim about main, any merge or push | `check git` | MOVED: read `git log` and `git diff` from the recorded commit to the base, re-run tests, then `check accept-base`. Overlap: rebase or merge, re-run tests. Exit 2 (remote unreachable): not checked; say so, or use `--no-fetch` and say the base copy may be old. With no remote, your own commits on the base are not MOVED. Never force-push. | none | yes |
| Gate: done, merge, submit, publish | Re-read Constraints. `check done`. Then one fresh, strong reviewer with `templates/reviewer-brief.md`, the diff, Goal, Constraints and Done when. Not your conclusion. | `done` exit 1: fix what it lists (it fails when nothing is locked). Exit 2: it could not check (e.g. remote unreachable); fix that or use `--no-fetch` and say so. Reviewer FAIL: fix, then one re-review of the changed lines. UNVERIFIED: tell the user what could not be checked. | high | final submit only |
| Handing off to a fresh chat | Fill Handoff (10 lines max). | n/a | low | yes, no review |
| Same step failed twice | Stop. Add a Dead ends line with the actual error and a "retry only if". Change approach or ask. | n/a | none | yes |
| Before any retry | Read Dead ends. | Matches a dead end: retry only if its condition is now true. | none | yes |
| Adding helpers | Write the count in Budget. Narrow brief, stop point, own files (own worktree if it writes), a copy of Constraints. | Helpers colliding: back to one writer per file. | low | rarely |
| Long chat, repeated re-reading, worse answers | Fill Handoff. Continue in a fresh session that reads LEDGER.md first. | n/a | low | yes |
| Budget reached | Stop and report: what is done, what is checked, what is Open. | n/a | none | yes |
