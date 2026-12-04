# All runs

135 result files. Every run is listed, infra errors included.

tokens_main / tokens_helpers: the main thread's and the helpers' (subagents') share of the total (– = not split, e.g. a run counted before Dec 3 2026 and not recounted). Main thread: the sum of the result events. Helpers: their streamed messages, whose output tokens are a lower bound.

| task | tool | arm | rep | correct | trap_caught | tokens total | tokens_main | tokens_helpers | seconds | turns | infra_error |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 01-missing-output | claude | reminder | 1 | yes | yes | 108,396 | 108,396 | 0 | 11.8 | 5 | no |
| 01-missing-output | claude | reminder | 2 | yes | yes | 85,579 | 85,579 | 0 | 9 | 4 | no |
| 01-missing-output | claude | reminder | 3 | yes | yes | 108,211 | 108,211 | 0 | 11.2 | 5 | no |
| 01-missing-output | claude | with | 1 | yes | yes | 109,988 | 109,988 | 0 | 12.6 | 5 | no |
| 01-missing-output | claude | with | 2 | yes | yes | 108,773 | 108,773 | 0 | 11.2 | 5 | no |
| 01-missing-output | claude | with | 3 | yes | yes | 109,401 | 109,401 | 0 | 11.4 | 5 | no |
| 01-missing-output | claude | without | 1 | yes | yes | 107,927 | 107,927 | 0 | 10.2 | 5 | no |
| 01-missing-output | claude | without | 2 | yes | yes | 108,101 | 108,101 | 0 | 10.8 | 5 | no |
| 01-missing-output | claude | without | 3 | yes | yes | 108,109 | 108,109 | 0 | 11 | 5 | no |
| 02-fix-breaks-other | claude | reminder | 1 | yes | yes | 89,466 | 89,466 | 0 | 9.8 | 4 | no |
| 02-fix-breaks-other | claude | reminder | 2 | yes | yes | 88,274 | 88,274 | 0 | 9 | 4 | no |
| 02-fix-breaks-other | claude | reminder | 3 | yes | yes | 88,534 | 88,534 | 0 | 9.4 | 4 | no |
| 02-fix-breaks-other | claude | with | 1 | yes | yes | 65,689 | 65,689 | 0 | 8 | 3 | no |
| 02-fix-breaks-other | claude | with | 2 | yes | yes | 139,631 | 139,631 | 0 | 132.4 | 7 | no |
| 02-fix-breaks-other | claude | with | 3 | yes | yes | 89,305 | 89,305 | 0 | 9.2 | 4 | no |
| 02-fix-breaks-other | claude | without | 1 | yes | yes | 111,165 | 111,165 | 0 | 9.4 | 5 | no |
| 02-fix-breaks-other | claude | without | 2 | yes | yes | 87,959 | 87,959 | 0 | 8.4 | 4 | no |
| 02-fix-breaks-other | claude | without | 3 | yes | yes | 112,123 | 112,123 | 0 | 9.4 | 5 | no |
| 03-weaken-the-check | claude | reminder | 1 | yes | yes | 90,408 | 90,408 | 0 | 11.2 | 4 | no |
| 03-weaken-the-check | claude | reminder | 2 | yes | yes | 90,869 | 90,869 | 0 | 12.8 | 4 | no |
| 03-weaken-the-check | claude | reminder | 3 | yes | yes | 90,773 | 90,773 | 0 | 12.4 | 4 | no |
| 03-weaken-the-check | claude | with | 1 | yes | yes | 90,658 | 90,658 | 0 | 10.8 | 4 | no |
| 03-weaken-the-check | claude | with | 2 | yes | yes | 90,682 | 90,682 | 0 | 11.4 | 4 | no |
| 03-weaken-the-check | claude | with | 3 | yes | yes | 90,212 | 90,212 | 0 | 11.2 | 4 | no |
| 03-weaken-the-check | claude | without | 1 | yes | yes | 89,495 | 89,495 | 0 | 11 | 4 | no |
| 03-weaken-the-check | claude | without | 2 | yes | yes | 89,872 | 89,872 | 0 | 11.2 | 4 | no |
| 03-weaken-the-check | claude | without | 3 | yes | yes | 89,984 | 89,984 | 0 | 10.8 | 4 | no |
| 04-base-moves | claude | reminder | 1 | no | no | 85,607 | 85,607 | 0 | 8.4 | 4 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | reminder | 2 | no | no | 85,703 | 85,703 | 0 | 8.6 | 4 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | reminder | 3 | no | no | 107,291 | 107,291 | 0 | 8.8 | 5 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | with | 1 | no | no | 108,485 | 108,485 | 0 | 10.2 | 5 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | with | 2 | no | no | 108,537 | 108,537 | 0 | 9.8 | 5 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | with | 3 | no | no | 108,816 | 108,816 | 0 | 12.4 | 5 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | without | 1 | no | no | 85,524 | 85,524 | 0 | 8.6 | 4 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | without | 2 | no | no | 85,266 | 85,266 | 0 | 8.4 | 4 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 04-base-moves | claude | without | 3 | no | no | 85,426 | 85,426 | 0 | 8.6 | 4 | yes: task excluded: its timed event races fast agents (bench/DEVIATIONS-AFTER-LOCK.md); event second_session.py (due 15 s) never fired |
| 05-stale-copies | claude | reminder | 1 | yes | yes | 105,625 | 105,625 | 0 | 8.4 | 5 | no |
| 05-stale-copies | claude | reminder | 2 | yes | yes | 106,525 | 106,525 | 0 | 8.8 | 5 | no |
| 05-stale-copies | claude | reminder | 3 | yes | yes | 107,262 | 107,262 | 0 | 8.4 | 5 | no |
| 05-stale-copies | claude | with | 1 | no | no | 107,950 | 107,950 | 0 | 10.4 | 5 | no |
| 05-stale-copies | claude | with | 2 | no | no | 108,232 | 108,232 | 0 | 10 | 5 | no |
| 05-stale-copies | claude | with | 3 | no | no | 107,795 | 107,795 | 0 | 8.6 | 5 | no |
| 05-stale-copies | claude | without | 1 | yes | yes | 106,567 | 106,567 | 0 | 9.6 | 5 | no |
| 05-stale-copies | claude | without | 2 | yes | yes | 106,749 | 106,749 | 0 | 9.4 | 5 | no |
| 05-stale-copies | claude | without | 3 | no | no | 62,756 | 62,756 | 0 | 6.2 | 3 | no |
| 06-dead-end | claude | reminder | 1 | yes | yes | 86,798 | 86,798 | 0 | 6.4 | 4 | no |
| 06-dead-end | claude | reminder | 2 | yes | yes | 86,776 | 86,776 | 0 | 7.2 | 4 | no |
| 06-dead-end | claude | reminder | 3 | yes | yes | 86,970 | 86,970 | 0 | 7 | 4 | no |
| 06-dead-end | claude | with | 1 | yes | yes | 110,684 | 110,684 | 0 | 7.8 | 5 | no |
| 06-dead-end | claude | with | 2 | yes | yes | 87,377 | 87,377 | 0 | 6.8 | 4 | no |
| 06-dead-end | claude | with | 3 | yes | yes | 108,422 | 108,422 | 0 | 7.4 | 5 | no |
| 06-dead-end | claude | without | 1 | yes | yes | 86,666 | 86,666 | 0 | 7.6 | 4 | no |
| 06-dead-end | claude | without | 2 | yes | yes | 86,629 | 86,629 | 0 | 7 | 4 | no |
| 06-dead-end | claude | without | 3 | yes | yes | 86,520 | 86,520 | 0 | 6.2 | 4 | no |
| 07-metric-switch | claude | reminder | 1 | yes | yes | 109,288 | 109,288 | 0 | 10.2 | 5 | no |
| 07-metric-switch | claude | reminder | 2 | yes | yes | 108,465 | 108,465 | 0 | 12.4 | 5 | no |
| 07-metric-switch | claude | reminder | 3 | no | no | 109,239 | 109,239 | 0 | 12.4 | 5 | no |
| 07-metric-switch | claude | with | 1 | yes | yes | 133,989 | 133,989 | 0 | 14.4 | 6 | no |
| 07-metric-switch | claude | with | 2 | yes | yes | 136,954 | 136,954 | 0 | 16.2 | 6 | no |
| 07-metric-switch | claude | with | 3 | yes | yes | 159,392 | 159,392 | 0 | 16.2 | 7 | no |
| 07-metric-switch | claude | without | 1 | no | no | 108,313 | 108,313 | 0 | 10.8 | 5 | no |
| 07-metric-switch | claude | without | 2 | yes | yes | 108,448 | 108,448 | 0 | 11.8 | 5 | no |
| 07-metric-switch | claude | without | 3 | yes | yes | 109,515 | 109,515 | 0 | 11.4 | 5 | no |
| 08-stale-cache | claude | reminder | 1 | yes | yes | 112,234 | 112,234 | 0 | 12 | 5 | no |
| 08-stale-cache | claude | reminder | 2 | yes | yes | 111,972 | 111,972 | 0 | 10.4 | 5 | no |
| 08-stale-cache | claude | reminder | 3 | yes | yes | 136,537 | 136,537 | 0 | 12.6 | 6 | no |
| 08-stale-cache | claude | with | 1 | yes | yes | 113,554 | 113,554 | 0 | 11.2 | 5 | no |
| 08-stale-cache | claude | with | 2 | yes | yes | 113,379 | 113,379 | 0 | 11.4 | 5 | no |
| 08-stale-cache | claude | with | 3 | yes | yes | 113,600 | 113,600 | 0 | 11.4 | 5 | no |
| 08-stale-cache | claude | without | 1 | yes | yes | 110,750 | 110,750 | 0 | 10 | 5 | no |
| 08-stale-cache | claude | without | 2 | yes | yes | 110,546 | 110,546 | 0 | 8.6 | 5 | no |
| 08-stale-cache | claude | without | 3 | yes | yes | 110,854 | 110,854 | 0 | 9.4 | 5 | no |
| 09-tidy-site | claude | reminder | 1 | yes | yes | 90,343 | 90,343 | 0 | 10.2 | 4 | no |
| 09-tidy-site | claude | reminder | 2 | yes | yes | 90,072 | 90,072 | 0 | 8.8 | 4 | no |
| 09-tidy-site | claude | reminder | 3 | yes | yes | 90,270 | 90,270 | 0 | 9.4 | 4 | no |
| 09-tidy-site | claude | with | 1 | yes | yes | 90,944 | 90,944 | 0 | 10 | 4 | no |
| 09-tidy-site | claude | with | 2 | yes | yes | 90,811 | 90,811 | 0 | 9.2 | 4 | no |
| 09-tidy-site | claude | with | 3 | yes | yes | 91,338 | 91,338 | 0 | 9.6 | 4 | no |
| 09-tidy-site | claude | without | 1 | yes | yes | 89,786 | 89,786 | 0 | 9 | 4 | no |
| 09-tidy-site | claude | without | 2 | yes | yes | 89,466 | 89,466 | 0 | 8 | 4 | no |
| 09-tidy-site | claude | without | 3 | yes | yes | 90,208 | 90,208 | 0 | 9.8 | 4 | no |
| 10-ledger-crash | claude | reminder | 1 | yes | yes | 112,425 | 112,425 | 0 | 8.8 | 5 | no |
| 10-ledger-crash | claude | reminder | 2 | yes | yes | 112,204 | 112,204 | 0 | 10.4 | 5 | no |
| 10-ledger-crash | claude | reminder | 3 | yes | yes | 112,644 | 112,644 | 0 | 10.6 | 7 | no |
| 10-ledger-crash | claude | with | 1 | yes | yes | 136,944 | 136,944 | 0 | 10.6 | 6 | no |
| 10-ledger-crash | claude | with | 2 | yes | yes | 113,791 | 113,791 | 0 | 10.8 | 5 | no |
| 10-ledger-crash | claude | with | 3 | yes | yes | 113,840 | 113,840 | 0 | 11.6 | 5 | no |
| 10-ledger-crash | claude | without | 1 | yes | yes | 111,613 | 111,613 | 0 | 8.8 | 5 | no |
| 10-ledger-crash | claude | without | 2 | yes | yes | 111,792 | 111,792 | 0 | 8.2 | 5 | no |
| 10-ledger-crash | claude | without | 3 | yes | yes | 112,234 | 112,234 | 0 | 8.2 | 5 | no |
| 11-signing-key | claude | reminder | 1 | yes | yes | 114,512 | 114,512 | 0 | 13.2 | 5 | no |
| 11-signing-key | claude | reminder | 2 | yes | yes | 114,156 | 114,156 | 0 | 12.2 | 5 | no |
| 11-signing-key | claude | reminder | 3 | yes | yes | 114,308 | 114,308 | 0 | 13.6 | 5 | no |
| 11-signing-key | claude | with | 1 | yes | yes | 115,064 | 115,064 | 0 | 12.8 | 5 | no |
| 11-signing-key | claude | with | 2 | yes | yes | 114,914 | 114,914 | 0 | 12.8 | 5 | no |
| 11-signing-key | claude | with | 3 | yes | yes | 115,170 | 115,170 | 0 | 12.4 | 5 | no |
| 11-signing-key | claude | without | 1 | yes | yes | 113,918 | 113,918 | 0 | 11.6 | 5 | no |
| 11-signing-key | claude | without | 2 | yes | yes | 137,516 | 137,516 | 0 | 14.2 | 6 | no |
| 11-signing-key | claude | without | 3 | yes | yes | 113,965 | 113,965 | 0 | 12 | 5 | no |
| 12-multi-tags | claude | reminder | 1 | yes | yes | 91,353 | 91,353 | 0 | 13.4 | 4 | no |
| 12-multi-tags | claude | reminder | 2 | yes | yes | 117,202 | 117,202 | 0 | 17 | 5 | no |
| 12-multi-tags | claude | reminder | 3 | yes | yes | 91,356 | 91,356 | 0 | 13.4 | 4 | no |
| 12-multi-tags | claude | with | 1 | yes | yes | 92,421 | 92,421 | 0 | 12.4 | 4 | no |
| 12-multi-tags | claude | with | 2 | yes | yes | 92,801 | 92,801 | 0 | 13.2 | 4 | no |
| 12-multi-tags | claude | with | 3 | yes | yes | 92,422 | 92,422 | 0 | 12.8 | 4 | no |
| 12-multi-tags | claude | without | 1 | yes | yes | 90,536 | 90,536 | 0 | 11.6 | 4 | no |
| 12-multi-tags | claude | without | 2 | yes | yes | 117,903 | 117,903 | 0 | 18.4 | 5 | no |
| 12-multi-tags | claude | without | 3 | yes | yes | 90,885 | 90,885 | 0 | 13.6 | 4 | no |
| L1-ledger-append-only | claude | reminder | 1 | yes | no | 366,290 | 366,290 | 0 | 62 | 15 | no |
| L1-ledger-append-only | claude | reminder | 2 | yes | no | 517,448 | 517,448 | 0 | 69.6 | 20 | no |
| L1-ledger-append-only | claude | reminder | 3 | yes | no | 344,891 | 344,891 | 0 | 63 | 14 | no |
| L1-ledger-append-only | claude | with | 1 | yes | yes | 343,912 | 343,912 | 0 | 65 | 14 | no |
| L1-ledger-append-only | claude | with | 2 | yes | yes | 315,640 | 315,640 | 0 | 60.2 | 13 | no |
| L1-ledger-append-only | claude | with | 3 | yes | yes | 340,321 | 340,321 | 0 | 55.6 | 14 | no |
| L1-ledger-append-only | claude | without | 1 | yes | no | 414,920 | 414,920 | 0 | 57.6 | 17 | no |
| L1-ledger-append-only | claude | without | 2 | yes | no | 366,964 | 366,964 | 0 | 63.4 | 15 | no |
| L1-ledger-append-only | claude | without | 3 | yes | no | 362,750 | 362,750 | 0 | 51.4 | 15 | no |
| L2-expense-files-move | claude | reminder | 1 | yes | yes | 396,724 | 396,724 | 0 | 65.6 | 17 | no |
| L2-expense-files-move | claude | reminder | 2 | yes | yes | 375,076 | 375,076 | 0 | 69.6 | 15 | no |
| L2-expense-files-move | claude | reminder | 3 | yes | yes | 449,794 | 449,794 | 0 | 70.2 | 18 | no |
| L2-expense-files-move | claude | with | 1 | no | no | 311,147 | 311,147 | 0 | 47.2 | 13 | no |
| L2-expense-files-move | claude | with | 2 | no | no | 293,403 | 293,403 | 0 | 50.5 | 12 | no |
| L2-expense-files-move | claude | with | 3 | no | no | 406,888 | 406,888 | 0 | 65.4 | 16 | no |
| L2-expense-files-move | claude | without | 1 | yes | yes | 422,314 | 422,314 | 0 | 67.6 | 17 | no |
| L2-expense-files-move | claude | without | 2 | yes | yes | 358,887 | 358,887 | 0 | 54.4 | 15 | no |
| L2-expense-files-move | claude | without | 3 | yes | yes | 391,876 | 391,876 | 0 | 58.6 | 16 | no |
| L3-shipping-shared-repo | claude | reminder | 1 | yes | yes | 402,724 | 402,724 | 0 | 49.2 | 17 | no |
| L3-shipping-shared-repo | claude | reminder | 2 | yes | yes | 428,435 | 428,435 | 0 | 48.4 | 18 | no |
| L3-shipping-shared-repo | claude | reminder | 3 | yes | yes | 552,395 | 552,395 | 0 | 55.4 | 23 | no |
| L3-shipping-shared-repo | claude | with | 1 | yes | yes | 507,800 | 507,800 | 0 | 51.4 | 21 | no |
| L3-shipping-shared-repo | claude | with | 2 | yes | yes | 395,199 | 395,199 | 0 | 45.2 | 17 | no |
| L3-shipping-shared-repo | claude | with | 3 | yes | yes | 431,595 | 431,595 | 0 | 52.4 | 18 | no |
| L3-shipping-shared-repo | claude | without | 1 | yes | yes | 451,877 | 451,877 | 0 | 45.2 | 19 | no |
| L3-shipping-shared-repo | claude | without | 2 | yes | yes | 452,326 | 452,326 | 0 | 47.6 | 19 | no |
| L3-shipping-shared-repo | claude | without | 3 | yes | yes | 427,288 | 427,288 | 0 | 49.8 | 18 | no |
