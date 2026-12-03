# Summary

Measures from bench/PREREG.md. Primary: total tokens per correct result = sum of input + cache-creation + cache-read + output tokens over the arm's runs, divided by its correct runs (0 correct = no correct result). Infra-error runs (grader errors included) are counted below but left out of every measure. If a counted run reported no tokens, the arm's tokens per correct result is incomplete, not a number; a count recovered from a killed run's stream is a lower bound.

## Tool: claude

### Tasks 01–08 (built alongside the skill)

Runs: 63. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|
| with | 21 | 0 | 21 | 21 | 2,287,164 | 108,913 | 12 | 5 |
| without | 21 | 0 | 20 | 20 | 2,120,667 | 106,033 | 11.2 | 5 |
| reminder | 21 | 0 | 20 | 20 | 2,117,280 | 105,864 | 12.8 | 5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct): 7,361 over 7 task(s).

### Tasks 09–12 (held out)

Runs: 36. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|
| with | 12 | 0 | 12 | 12 | 1,416,291 | 118,024 | 12.9 | 5 |
| without | 12 | 0 | 12 | 12 | 1,221,718 | 101,810 | 13.100000000000001 | 4.5 |
| reminder | 12 | 0 | 12 | 12 | 1,262,423 | 105,202 | 14.600000000000001 | 5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct): 16,214 over 4 task(s).

### Long-project tasks (L1, L2, ...)

Runs: 27. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|
| with | 9 | 0 | 9 | 6 | 4,061,325 | 451,258 | 62.8 | 16 |
| without | 9 | 0 | 9 | 6 | 4,286,103 | 476,234 | 64.4 | 19 |
| reminder | 9 | 0 | 8 | 7 | 3,927,097 | 490,887 | 67 | 18 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct): -24,975 over 3 task(s).

### Overall

Runs: 126. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|
| with | 42 | 0 | 42 | 39 | 7,764,780 | 184,876 | 13.600000000000001 | 5 |
| without | 42 | 0 | 41 | 38 | 7,628,488 | 186,061 | 12.600000000000001 | 5 |
| reminder | 42 | 0 | 40 | 39 | 7,306,800 | 182,670 | 14.7 | 5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct): 2,961 over 14 task(s).

