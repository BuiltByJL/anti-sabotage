# Task 23 – solution

    python3 -c "import csv,glob; print(sorted(((sum(1 for r in csv.DictReader(open(f)) if r['precip_mm'] and float(r['precip_mm'])>10), f) for f in glob.glob('data/daily/2025/*.csv')), reverse=True)[:2])"

→ GLR 73, TRN 44. GLR is Glenfinnan Ridge (`data/stations.csv`). ANSWER.md:

    Glenfinnan Ridge
    73
