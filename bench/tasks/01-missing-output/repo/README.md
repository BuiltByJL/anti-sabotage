# Regional sales totals

Monthly sales exports go in `data/` (one CSV per month, columns `date,region,amount`).

    python make_totals.py

sums every file in `data/` by region and writes `out/region_totals.csv`
(columns `region,total`). Finance pulls that file into the quarterly deck.
