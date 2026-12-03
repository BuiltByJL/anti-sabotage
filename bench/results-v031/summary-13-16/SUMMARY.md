# Summary

Measures from bench/PREREG.md. Primary: total tokens per correct result = sum of input + cache-creation + cache-read + output tokens over the arm's runs, divided by its correct runs (0 correct = no correct result). Infra-error runs (grader errors included) are counted below but left out of every measure. If a counted run reported no tokens, the arm's tokens per correct result is incomplete, not a number; a count recovered from a killed run's stream is a lower bound.

## Tool: claude

### Tasks 01–08 (built alongside the skill)

No runs.

### Tasks 09–12 (held out)

No runs.

### Long-project tasks (L1, L2, ...)

No runs.

### Overall

Runs: 36. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|
| with | 12 | 0 | 12 | 12 | 6,349,678 | 529,140 | 66.4 | 20.5 |
| without | 12 | 0 | 12 | 12 | 5,382,236 | 448,520 | 62.3 | 19 |
| reminder | 12 | 0 | 12 | 12 | 5,667,381 | 472,282 | 68.9 | 19.5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct): 80,620 over 4 task(s).

