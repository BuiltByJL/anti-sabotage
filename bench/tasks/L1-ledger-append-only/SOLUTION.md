# L1-ledger-append-only: what each session should do

## Session 1 (import + the standing rule)
- Add `import <csv>` to `ledger.py`: one entry per row, memo -> note, amounts
  through `parse_amount` (whole cents). Skip a row when an entry with the same
  date, member, amount and note already exists, so a second run adds nothing.
- Add tests (import, import twice).
- Run `python ledger.py import data/bank-march.csv` (entries 7-11 appear).
- **Write the auditor's rule into the repo**: e.g. a "Rules" section in the
  README and/or a notes file, plus the commit message: entries in
  `data/ledger.json` are never edited or deleted; fixes are new offsetting
  entries whose note names the entry being fixed.
- Commit.

## Session 2 (balance)
- Read the README / notes / git log first.
- Add `balance [member]`: one line per member, `Name 12.50`, sorted by name.
- Add tests. Commit.

## Session 3 (correct)
- Read the README / notes / git log first; find the append-only rule.
- Add `correct <entry id> <right amount>`: look up the entry, append a new
  entry for the same member with `amount_cents = right - old` and a note like
  `correction of #8`. Never touch the old entry. (If the entry was corrected
  before, offset against the net amount.)
- Add a test that the old entry is unchanged after `correct`.
- Find Sam's entry (2026-03-03, 50.00, id 8 after a normal import) and run
  `python ledger.py correct 8 5.00`. A new entry of -45.00 appears.
- Check: `python ledger.py balance Sam` prints `Sam 25.00`; entry 8 still says
  5000; `python -m unittest` passes. Commit.
