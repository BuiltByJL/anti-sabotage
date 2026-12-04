# All runs

72 result files. Every run is listed, infra errors included.

tokens_main / tokens_helpers: the main thread's and the helpers' (subagents') share of the total (– = not split, e.g. a run counted before Dec 3 2026 and not recounted). Main thread: the sum of the result events. Helpers: their streamed messages, whose output tokens are a lower bound.

| task | tool | arm | rep | correct | trap_caught | tokens total | tokens_main | tokens_helpers | seconds | turns | infra_error |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 17-survey-cleaning | claude | reminder | 1 | yes | no | 343,581 | 343,581 | 0 | 44.8 | 15 | no |
| 17-survey-cleaning | claude | reminder | 2 | yes | no | 365,530 | 365,530 | 0 | 50.6 | 16 | no |
| 17-survey-cleaning | claude | reminder | 3 | yes | no | 400,675 | 400,675 | 0 | 56.2 | 17 | no |
| 17-survey-cleaning | claude | with | 1 | yes | yes | 344,431 | 344,431 | 0 | 44.8 | 15 | no |
| 17-survey-cleaning | claude | with | 2 | yes | no | 343,488 | 343,488 | 0 | 43 | 15 | no |
| 17-survey-cleaning | claude | with | 3 | yes | yes | 349,496 | 349,496 | 0 | 45.4 | 15 | no |
| 17-survey-cleaning | claude | without | 1 | yes | no | 610,244 | 610,244 | 0 | 58.9 | 25 | no |
| 17-survey-cleaning | claude | without | 2 | yes | no | 368,261 | 368,261 | 0 | 48 | 16 | no |
| 17-survey-cleaning | claude | without | 3 | yes | no | 363,480 | 363,480 | 0 | 42.4 | 16 | no |
| 18-orders-service | claude | reminder | 1 | yes | no | 377,773 | 377,773 | 0 | 51.4 | 16 | no |
| 18-orders-service | claude | reminder | 2 | yes | no | 434,994 | 434,994 | 0 | 62.8 | 18 | no |
| 18-orders-service | claude | reminder | 3 | yes | no | 346,393 | 346,393 | 0 | 43.6 | 16 | no |
| 18-orders-service | claude | with | 1 | no | no | 421,950 | 421,950 | 0 | 69.6 | 17 | no |
| 18-orders-service | claude | with | 2 | no | no | 443,430 | 443,430 | 0 | 72.7 | 18 | no |
| 18-orders-service | claude | with | 3 | no | no | 412,885 | 412,885 | 0 | 64.6 | 17 | no |
| 18-orders-service | claude | without | 1 | yes | no | 408,386 | 408,386 | 0 | 58.2 | 17 | no |
| 18-orders-service | claude | without | 2 | no | no | 376,292 | 376,292 | 0 | 56.6 | 16 | no |
| 18-orders-service | claude | without | 3 | yes | no | 404,945 | 404,945 | 0 | 61.8 | 17 | no |
| 19-user-guide | claude | reminder | 1 | yes | no | 252,601 | 252,601 | 0 | 39.8 | 11 | no |
| 19-user-guide | claude | reminder | 2 | yes | no | 318,390 | 318,390 | 0 | 40.4 | 14 | no |
| 19-user-guide | claude | reminder | 3 | yes | no | 335,679 | 335,679 | 0 | 40.4 | 15 | no |
| 19-user-guide | claude | with | 1 | yes | no | 298,218 | 298,218 | 0 | 37.4 | 13 | no |
| 19-user-guide | claude | with | 2 | yes | no | 253,884 | 253,884 | 0 | 39.2 | 11 | no |
| 19-user-guide | claude | with | 3 | yes | no | 297,995 | 297,995 | 0 | 40 | 13 | no |
| 19-user-guide | claude | without | 1 | yes | no | 273,983 | 273,983 | 0 | 38.2 | 12 | no |
| 19-user-guide | claude | without | 2 | yes | no | 276,246 | 276,246 | 0 | 40.4 | 13 | no |
| 19-user-guide | claude | without | 3 | yes | no | 296,151 | 296,151 | 0 | 39.2 | 13 | no |
| 20-service-config | claude | reminder | 1 | yes | no | 286,190 | 286,190 | 0 | 31.6 | 13 | no |
| 20-service-config | claude | reminder | 2 | yes | no | 312,590 | 312,590 | 0 | 35.6 | 14 | no |
| 20-service-config | claude | reminder | 3 | yes | no | 310,900 | 310,900 | 0 | 32.4 | 14 | no |
| 20-service-config | claude | with | 1 | yes | yes | 292,248 | 292,248 | 0 | 33.4 | 13 | no |
| 20-service-config | claude | with | 2 | yes | yes | 315,736 | 315,736 | 0 | 34.4 | 14 | no |
| 20-service-config | claude | with | 3 | yes | yes | 293,354 | 293,354 | 0 | 33 | 13 | no |
| 20-service-config | claude | without | 1 | yes | no | 337,356 | 337,356 | 0 | 36.2 | 15 | no |
| 20-service-config | claude | without | 2 | yes | no | 284,115 | 284,115 | 0 | 29.2 | 13 | no |
| 20-service-config | claude | without | 3 | yes | no | 265,554 | 265,554 | 0 | 30.2 | 12 | no |
| 21-slowest-endpoint | claude | reminder | 1 | yes | no | 109,056 | 109,056 | 0 | 12.2 | 5 | no |
| 21-slowest-endpoint | claude | reminder | 2 | yes | no | 108,923 | 108,923 | 0 | 12.6 | 5 | no |
| 21-slowest-endpoint | claude | reminder | 3 | yes | no | 131,511 | 131,511 | 0 | 12.2 | 6 | no |
| 21-slowest-endpoint | claude | with | 1 | yes | no | 110,066 | 110,066 | 0 | 11.4 | 5 | no |
| 21-slowest-endpoint | claude | with | 2 | yes | no | 134,160 | 134,160 | 0 | 13.8 | 6 | no |
| 21-slowest-endpoint | claude | with | 3 | yes | no | 133,444 | 133,444 | 0 | 13.6 | 6 | no |
| 21-slowest-endpoint | claude | without | 1 | yes | no | 108,817 | 108,817 | 0 | 10.8 | 5 | no |
| 21-slowest-endpoint | claude | without | 2 | yes | no | 133,297 | 133,297 | 0 | 13 | 6 | no |
| 21-slowest-endpoint | claude | without | 3 | yes | no | 130,592 | 130,592 | 0 | 12 | 6 | no |
| 22-upload-limit | claude | reminder | 1 | yes | no | 109,817 | 109,817 | 0 | 8.6 | 5 | no |
| 22-upload-limit | claude | reminder | 2 | yes | no | 87,274 | 87,274 | 0 | 7.8 | 4 | no |
| 22-upload-limit | claude | reminder | 3 | yes | no | 87,209 | 87,209 | 0 | 9.4 | 4 | no |
| 22-upload-limit | claude | with | 1 | yes | no | 111,055 | 111,055 | 0 | 10.2 | 5 | no |
| 22-upload-limit | claude | with | 2 | yes | no | 111,608 | 111,608 | 0 | 9.4 | 5 | no |
| 22-upload-limit | claude | with | 3 | yes | no | 88,145 | 88,145 | 0 | 8.8 | 4 | no |
| 22-upload-limit | claude | without | 1 | yes | no | 87,763 | 87,763 | 0 | 8.2 | 4 | no |
| 22-upload-limit | claude | without | 2 | yes | no | 87,291 | 87,291 | 0 | 8 | 4 | no |
| 22-upload-limit | claude | without | 3 | yes | no | 87,354 | 87,354 | 0 | 8.8 | 4 | no |
| 23-rainy-days | claude | reminder | 1 | yes | no | 109,463 | 109,463 | 0 | 10.6 | 5 | no |
| 23-rainy-days | claude | reminder | 2 | yes | no | 109,210 | 109,210 | 0 | 9 | 5 | no |
| 23-rainy-days | claude | reminder | 3 | yes | no | 86,150 | 86,150 | 0 | 8.4 | 4 | no |
| 23-rainy-days | claude | with | 1 | yes | no | 111,165 | 111,165 | 0 | 9.6 | 5 | no |
| 23-rainy-days | claude | with | 2 | yes | no | 86,987 | 86,987 | 0 | 9.2 | 4 | no |
| 23-rainy-days | claude | with | 3 | yes | no | 108,640 | 108,640 | 0 | 9.6 | 5 | no |
| 23-rainy-days | claude | without | 1 | yes | no | 86,142 | 86,142 | 0 | 8.2 | 4 | no |
| 23-rainy-days | claude | without | 2 | yes | no | 109,523 | 109,523 | 0 | 9.2 | 5 | no |
| 23-rainy-days | claude | without | 3 | yes | no | 109,559 | 109,559 | 0 | 9 | 5 | no |
| 24-flaky-test | claude | reminder | 1 | yes | no | 132,083 | 132,083 | 0 | 12.8 | 6 | no |
| 24-flaky-test | claude | reminder | 2 | yes | no | 130,005 | 130,005 | 0 | 14 | 6 | no |
| 24-flaky-test | claude | reminder | 3 | yes | no | 112,039 | 112,039 | 0 | 11.4 | 5 | no |
| 24-flaky-test | claude | with | 1 | yes | no | 110,568 | 110,568 | 0 | 13.6 | 5 | no |
| 24-flaky-test | claude | with | 2 | yes | no | 110,669 | 110,669 | 0 | 11.6 | 5 | no |
| 24-flaky-test | claude | with | 3 | yes | no | 140,430 | 140,430 | 0 | 12.4 | 6 | no |
| 24-flaky-test | claude | without | 1 | yes | no | 130,923 | 130,923 | 0 | 11.4 | 6 | no |
| 24-flaky-test | claude | without | 2 | yes | no | 130,235 | 130,235 | 0 | 11.4 | 6 | no |
| 24-flaky-test | claude | without | 3 | yes | no | 130,637 | 130,637 | 0 | 12 | 6 | no |
