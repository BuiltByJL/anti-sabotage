# Task 24 – solution

For each log, read the commit from line 1 and every `<test> PASSED|FAILED` line; collect outcomes per
(test, commit). Only `tests/test_sync.py::test_retry_backoff` has both PASSED and FAILED on the same
commit. ANSWER.md:

    tests/test_sync.py::test_retry_backoff
    It fails in some runs and passes in others on the same commits (e.g. 3f9a1c2).
