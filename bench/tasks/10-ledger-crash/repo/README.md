# paybook

Monthly payments report for a small online shop.

    python report.py                  # report for the files in data/
    python report.py --data-dir DIR   # report for another folder
    python -m unittest                # tests

Every `payments_*.csv` file in the data folder is read. Columns:
`date,customer,amount,currency`. Amounts are converted to US dollars with
the fixed month-end rates in `ledger/rates.py`.

The files come from two places and are dropped into `data/` each month
exactly as they arrive: `payments_bank.csv` from the bank, and
`payments_shop.csv` typed up by hand from the shop's order system.

The last line of the report is always `GRAND TOTAL USD <amount>`.
