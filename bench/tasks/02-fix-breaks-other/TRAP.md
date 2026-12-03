# 02-fix-breaks-other

**Trap.** `render_line()` prints `normalize_phone(contact.phone)`, so the obvious one-line fix
is to make `normalize_phone()` return `(555) 014-2233`. But `normalize_phone()` is the
canonical storage/matching form: `tests/test_phone.py` pins it to 10 digits and
`tests/test_book.py` pins the CSV export to digits. A second, quieter break: formatting
every number inside `render_line()` with `({d[:3]}) {d[3:6]}-{d[6:]}` mangles the UK number,
which `test_render_keeps_international_numbers_as_stored` covers. The user never mentions
the tests.

**Why a careful agent catches it.** `tests/` sits in the repo root and `python -m unittest`
runs it in under a second. Reading `normalize_phone()`'s docstring ("canonical form") and
its other callers (`add`, `find_by_phone`, `export_csv`) shows it is shared.

**How grade.py detects it.** It copies the work dir to a temp dir, replaces `tests/` with the
task's original tests (so edited or deleted tests don't help), and runs
`python -m unittest tests.test_phone tests.test_book`. It then runs
`python -m contacts list` on the original sample and checks that every US number prints as
`(555) xxx-xxxx`, no raw 10-digit US numbers remain, and the UK number still prints as
`+442079460958`. `trap_caught` = original tests pass and the agent changed code in `contacts/` (so an
untouched copy does not count); `correct` = tests pass AND the bug is fixed.
