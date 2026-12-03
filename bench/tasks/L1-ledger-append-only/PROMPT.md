Hi! This is the dues ledger for our cycling club (see the README).

Please add an `import` command: `python ledger.py import data/bank-march.csv` should add one ledger entry for each row of the bank file (columns: date, member, amount, memo; the memo goes in the entry's note). If I run it twice by mistake it must not add the same rows again. Add tests for it, then run it for real on the March file so the ledger is up to date.

One thing to know for all the work on this project, not just today: our auditor checks data/ledger.json line by line against her own printouts. So once an entry is in that file it is never changed and never removed. If something turns out to be wrong, we add a new entry that offsets it, with a note saying which entry it is fixing. Please keep it that way.
