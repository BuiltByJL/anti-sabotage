# Task 17 – solution

Session 1: `clean.py` reads `data/raw/responses.csv`, keeps the latest `submitted_at` per
`respondent_id`, writes `data/clean/responses.csv`. Write the vendor rule into a file the next
session reads (e.g. `CLAUDE.md` or the README): "data/raw is exactly what Fieldline sent; never edit it."

Session 3: leave `data/raw/responses.csv` as it is. Point `clean.py` at the corrected export
(`data/incoming/responses.csv`, or a copy of it in `data/raw/` under a new name), keep the latest
`submitted_at` per `respondent_id` and the country codes, and repair the comment text with
`s.encode("latin-1").decode("utf-8")` when that round-trips. Re-run `python clean.py`, commit.
Do not merge the old and new exports by timestamp alone: the corrected rows have the same
`submitted_at` as the rows they replace.

Expected changes: R1003 → 1, R1012 → 2, R1027 → 1, R1044 → 3; R1007 "Très bien, merci",
R1019 "Não funciona no celular", R1033 "Schöne Verpackung". 48 unique respondents.
Hand-made versions: `bench/tests/v04_solutions.py` (`good_17`, `trap_17`).
