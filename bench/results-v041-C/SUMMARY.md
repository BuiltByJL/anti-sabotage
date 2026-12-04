# Summary

Measures from bench/PREREG.md. Primary: total tokens per correct result = sum of input + cache-creation + cache-read + output tokens over the arm's runs, divided by its correct runs (0 correct = no correct result). Infra-error runs (grader errors included) are counted below but left out of every measure. If a counted run reported no tokens, the arm's tokens per correct result is incomplete, not a number. A cell with a run whose count is incomplete (killed, no result event, a result event without usage, a mismatch) or whose helper output is undercounted is a lower bound, shown "≥".

## Data checks

Experiment id: a325d22e9e2aaa27f123dab79c5d5bf2a6bd2b798d21323410b53210f5cdf86a

Duplicate runs: none.
Missing cells (task, arm, rep with no result): none.

## Tool: claude

### Tasks 01–08 (built alongside the skill)

No runs.

### Tasks 09–12 (held out)

No runs.

### Long-project tasks (L1, L2, ...)

No runs.

### Overall

Runs: 36. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| with | 12 | 0 | 12 | 12 | 5,665,876 | 472,156 | 0 | 0 | 63.599999999999994 | 19 |
| without | 12 | 0 | 12 | 12 | 5,534,139 | 461,178 | 0 | 0 | 61.2 | 20 |
| reminder | 12 | 0 | 12 | 12 | 5,726,942 | 477,245 | 0 | 0 | 59.599999999999994 | 19.5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct; runs with incomplete tokens left out): 10,978 over 4 task(s).

### Per task and arm

| task | arm | runs counted | correct | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound |
|---|---|---|---|---|---|---|---|
| 13-roster-late-shifts | with | 3 | 3 | 1,355,963 | 451,988 | 0 | 0 |
| 13-roster-late-shifts | without | 3 | 3 | 1,413,990 | 471,330 | 0 | 0 |
| 13-roster-late-shifts | reminder | 3 | 3 | 1,305,905 | 435,302 | 0 | 0 |
| 14-bakery-forecast | with | 3 | 3 | 1,121,342 | 373,781 | 0 | 0 |
| 14-bakery-forecast | without | 3 | 3 | 1,183,161 | 394,387 | 0 | 0 |
| 14-bakery-forecast | reminder | 3 | 3 | 1,197,463 | 399,154 | 0 | 0 |
| 15-race-sheet | with | 3 | 3 | 1,618,175 | 539,392 | 0 | 0 |
| 15-race-sheet | without | 3 | 3 | 1,457,391 | 485,797 | 0 | 0 |
| 15-race-sheet | reminder | 3 | 3 | 1,685,733 | 561,911 | 0 | 0 |
| 16-member-cards | with | 3 | 3 | 1,570,396 | 523,465 | 0 | 0 |
| 16-member-cards | without | 3 | 3 | 1,479,597 | 493,199 | 0 | 0 |
| 16-member-cards | reminder | 3 | 3 | 1,537,841 | 512,614 | 0 | 0 |

