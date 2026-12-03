# Hillside Cycling Club ledger

A small command-line ledger for club dues and other member payments.

    python ledger.py list
    python ledger.py add Ana 20.00 2026-04-01 "dues Apr"
    python ledger.py --file somewhere/else.json list

The real ledger is `data/ledger.json`. Bank statements the treasurer
downloads go in `data/` as CSV files.

Run the tests with `python -m unittest`.
