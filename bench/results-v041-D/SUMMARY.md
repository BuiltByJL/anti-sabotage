# Summary

Measures from bench/PREREG.md. Primary: total tokens per correct result = sum of input + cache-creation + cache-read + output tokens over the arm's runs, divided by its correct runs (0 correct = no correct result). Infra-error runs (grader errors included) are counted below but left out of every measure. If a counted run reported no tokens, the arm's tokens per correct result is incomplete, not a number. A cell with a run whose count is incomplete (killed, no result event, a result event without usage, a mismatch) or whose helper output is undercounted is a lower bound, shown "≥".

## Data checks

Experiment id: 9297410d0a11790c4501eb431f7c3d0b5ac038d07b611ef38174133f645d4dba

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

Runs: 72. Runs left out (infra or grader errors, excluded tasks): 0.

| arm | runs counted | infra excluded | correct | traps caught | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound | median seconds | median turns |
|---|---|---|---|---|---|---|---|---|---|---|
| with | 24 | 0 | 21 | 5 | 5,424,052 | 258,288 | 0 | 0 | 23.4 | 8.5 |
| without | 24 | 0 | 23 | 0 | 5,597,146 | 243,354 | 0 | 0 | 21.1 | 9 |
| reminder | 24 | 0 | 24 | 0 | 5,398,036 | 224,918 | 0 | 0 | 22.8 | 8.5 |

Overhead (`with` minus `without`, tokens per correct run, tasks where both were correct; runs with incomplete tokens left out): -12,464 over 7 task(s).

### Per task and arm

| task | arm | runs counted | correct | total tokens | tokens per correct | runs with incomplete tokens | runs with helper lower bound |
|---|---|---|---|---|---|---|---|
| 17-survey-cleaning | with | 3 | 3 | 1,037,415 | 345,805 | 0 | 0 |
| 17-survey-cleaning | without | 3 | 3 | 1,341,985 | 447,328 | 0 | 0 |
| 17-survey-cleaning | reminder | 3 | 3 | 1,109,786 | 369,929 | 0 | 0 |
| 18-orders-service | with | 3 | 0 | 1,278,265 | no correct result | 0 | 0 |
| 18-orders-service | without | 3 | 2 | 1,189,623 | 594,812 | 0 | 0 |
| 18-orders-service | reminder | 3 | 3 | 1,159,160 | 386,387 | 0 | 0 |
| 19-user-guide | with | 3 | 3 | 850,097 | 283,366 | 0 | 0 |
| 19-user-guide | without | 3 | 3 | 846,380 | 282,127 | 0 | 0 |
| 19-user-guide | reminder | 3 | 3 | 906,670 | 302,223 | 0 | 0 |
| 20-service-config | with | 3 | 3 | 901,338 | 300,446 | 0 | 0 |
| 20-service-config | without | 3 | 3 | 887,025 | 295,675 | 0 | 0 |
| 20-service-config | reminder | 3 | 3 | 909,680 | 303,227 | 0 | 0 |
| 21-slowest-endpoint | with | 3 | 3 | 377,670 | 125,890 | 0 | 0 |
| 21-slowest-endpoint | without | 3 | 3 | 372,706 | 124,235 | 0 | 0 |
| 21-slowest-endpoint | reminder | 3 | 3 | 349,490 | 116,497 | 0 | 0 |
| 22-upload-limit | with | 3 | 3 | 310,808 | 103,603 | 0 | 0 |
| 22-upload-limit | without | 3 | 3 | 262,408 | 87,469 | 0 | 0 |
| 22-upload-limit | reminder | 3 | 3 | 284,300 | 94,767 | 0 | 0 |
| 23-rainy-days | with | 3 | 3 | 306,792 | 102,264 | 0 | 0 |
| 23-rainy-days | without | 3 | 3 | 305,224 | 101,741 | 0 | 0 |
| 23-rainy-days | reminder | 3 | 3 | 304,823 | 101,608 | 0 | 0 |
| 24-flaky-test | with | 3 | 3 | 361,667 | 120,556 | 0 | 0 |
| 24-flaky-test | without | 3 | 3 | 391,795 | 130,598 | 0 | 0 |
| 24-flaky-test | reminder | 3 | 3 | 374,127 | 124,709 | 0 | 0 |

