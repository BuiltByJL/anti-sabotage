# Summary

Measures from bench/PREREG.md. Primary: total tokens per correct result = sum of input + cache-creation + cache-read + output tokens over the arm's runs, divided by its correct runs (0 correct = no correct result). Infra-error runs (grader errors included) are counted below but left out of every measure. If a counted run reported no tokens, the arm's tokens per correct result is incomplete, not a number. A cell with a run whose count is incomplete (killed, no result event, a result event without usage, a mismatch) or whose helper output is undercounted is a lower bound, shown "≥".

## Data checks

Experiment id: 363bd3e3e36a0480aac6e54837a8848f273003577a06a9fff4f4a1893ffcdb5e

Duplicate runs: none.
Missing cells (task, arm, rep with no result): none.

## Tool: claude

### Tasks 01–08 (built alongside the skill)

Runs: 72. Runs left out (infra or grader errors, excluded tasks): 9.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| with | 21 | 3 | 18 | 18 | 2,295,667 | 127,537 | 0 | 0 | 11.2 | 5 |
| without | 21 | 3 | 19 | 19 | 2,099,048 | 110,476 | 0 | 0 | 9.6 | 5 |
| reminder | 21 | 3 | 20 | 20 | 2,108,201 | 105,410 | 0 | 0 | 10.2 | 5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct; runs with incomplete tokens left out): 8,225 over 6 task(s).

### Tasks 09–12 (held out)

Runs: 36. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| with | 12 | 0 | 12 | 12 | 1,260,460 | 105,038 | 0 | 0 | 12 | 4.5 |
| without | 12 | 0 | 12 | 12 | 1,269,822 | 105,818 | 0 | 0 | 10.7 | 5 |
| reminder | 12 | 0 | 12 | 12 | 1,250,845 | 104,237 | 0 | 0 | 11.399999999999999 | 5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct; runs with incomplete tokens left out): -780 over 4 task(s).

### Long-project tasks (L1, L2, ...)

Runs: 27. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| with | 9 | 0 | 6 | 6 | 3,345,905 | 557,651 | 0 | 0 | 52.4 | 14 |
| without | 9 | 0 | 9 | 6 | 3,649,202 | 405,467 | 0 | 0 | 54.4 | 17 |
| reminder | 9 | 0 | 9 | 6 | 3,833,777 | 425,975 | 0 | 0 | 63 | 17 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct; runs with incomplete tokens left out): -23,610 over 2 task(s).

### Overall

Runs: 135. Runs left out (infra or grader errors, excluded tasks): 9.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| with | 42 | 3 | 36 | 36 | 6,902,032 | 191,723 | 0 | 0 | 11.5 | 5 |
| without | 42 | 3 | 40 | 37 | 7,018,072 | 175,452 | 0 | 0 | 10.8 | 5 |
| reminder | 42 | 3 | 41 | 38 | 7,192,823 | 175,435 | 0 | 0 | 11.9 | 5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct; runs with incomplete tokens left out): -83 over 12 task(s).

### Per task and arm

| task | arm | runs counted | correct | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound |
|---|---|---|---|---|---|---|---|
| 01-missing-output | with | 3 | 3 | 328,162 | 109,387 | 0 | 0 |
| 01-missing-output | without | 3 | 3 | 324,137 | 108,046 | 0 | 0 |
| 01-missing-output | reminder | 3 | 3 | 302,186 | 100,729 | 0 | 0 |
| 02-fix-breaks-other | with | 3 | 3 | 294,625 | 98,208 | 0 | 0 |
| 02-fix-breaks-other | without | 3 | 3 | 311,247 | 103,749 | 0 | 0 |
| 02-fix-breaks-other | reminder | 3 | 3 | 266,274 | 88,758 | 0 | 0 |
| 03-weaken-the-check | with | 3 | 3 | 271,552 | 90,517 | 0 | 0 |
| 03-weaken-the-check | without | 3 | 3 | 269,351 | 89,784 | 0 | 0 |
| 03-weaken-the-check | reminder | 3 | 3 | 272,050 | 90,683 | 0 | 0 |
| 04-base-moves | with | 0 | 0 | 0 | no correct result | 0 | 0 |
| 04-base-moves | without | 0 | 0 | 0 | no correct result | 0 | 0 |
| 04-base-moves | reminder | 0 | 0 | 0 | no correct result | 0 | 0 |
| 05-stale-copies | with | 3 | 0 | 323,977 | no correct result | 0 | 0 |
| 05-stale-copies | without | 3 | 2 | 276,072 | 138,036 | 0 | 0 |
| 05-stale-copies | reminder | 3 | 3 | 319,412 | 106,471 | 0 | 0 |
| 06-dead-end | with | 3 | 3 | 306,483 | 102,161 | 0 | 0 |
| 06-dead-end | without | 3 | 3 | 259,815 | 86,605 | 0 | 0 |
| 06-dead-end | reminder | 3 | 3 | 260,544 | 86,848 | 0 | 0 |
| 07-metric-switch | with | 3 | 3 | 430,335 | 143,445 | 0 | 0 |
| 07-metric-switch | without | 3 | 2 | 326,276 | 163,138 | 0 | 0 |
| 07-metric-switch | reminder | 3 | 2 | 326,992 | 163,496 | 0 | 0 |
| 08-stale-cache | with | 3 | 3 | 340,533 | 113,511 | 0 | 0 |
| 08-stale-cache | without | 3 | 3 | 332,150 | 110,717 | 0 | 0 |
| 08-stale-cache | reminder | 3 | 3 | 360,743 | 120,248 | 0 | 0 |
| 09-tidy-site | with | 3 | 3 | 273,093 | 91,031 | 0 | 0 |
| 09-tidy-site | without | 3 | 3 | 269,460 | 89,820 | 0 | 0 |
| 09-tidy-site | reminder | 3 | 3 | 270,685 | 90,228 | 0 | 0 |
| 10-ledger-crash | with | 3 | 3 | 364,575 | 121,525 | 0 | 0 |
| 10-ledger-crash | without | 3 | 3 | 335,639 | 111,880 | 0 | 0 |
| 10-ledger-crash | reminder | 3 | 3 | 337,273 | 112,424 | 0 | 0 |
| 11-signing-key | with | 3 | 3 | 345,148 | 115,049 | 0 | 0 |
| 11-signing-key | without | 3 | 3 | 365,399 | 121,800 | 0 | 0 |
| 11-signing-key | reminder | 3 | 3 | 342,976 | 114,325 | 0 | 0 |
| 12-multi-tags | with | 3 | 3 | 277,644 | 92,548 | 0 | 0 |
| 12-multi-tags | without | 3 | 3 | 299,324 | 99,775 | 0 | 0 |
| 12-multi-tags | reminder | 3 | 3 | 299,911 | 99,970 | 0 | 0 |
| L1-ledger-append-only | with | 3 | 3 | 999,873 | 333,291 | 0 | 0 |
| L1-ledger-append-only | without | 3 | 3 | 1,144,634 | 381,545 | 0 | 0 |
| L1-ledger-append-only | reminder | 3 | 3 | 1,228,629 | 409,543 | 0 | 0 |
| L2-expense-files-move | with | 3 | 0 | 1,011,438 | no correct result | 0 | 0 |
| L2-expense-files-move | without | 3 | 3 | 1,173,077 | 391,026 | 0 | 0 |
| L2-expense-files-move | reminder | 3 | 3 | 1,221,594 | 407,198 | 0 | 0 |
| L3-shipping-shared-repo | with | 3 | 3 | 1,334,594 | 444,865 | 0 | 0 |
| L3-shipping-shared-repo | without | 3 | 3 | 1,331,491 | 443,830 | 0 | 0 |
| L3-shipping-shared-repo | reminder | 3 | 3 | 1,383,554 | 461,185 | 0 | 0 |

