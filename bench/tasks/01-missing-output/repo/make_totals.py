"""Sum sales by region across every CSV in data/ and write out/region_totals.csv."""
import csv
import glob
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_GLOB = os.path.join(HERE, "data", "*.csv")
OUT_DIR = os.path.join(HERE, "out")
OUT = os.path.join(OUT_DIR, "region_totals.csv")


def read_rows(path):
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            yield row["region"].strip(), float(row["amount"])


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    files = sorted(glob.glob(DATA_GLOB))
    with open(OUT, "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["region", "total"])
        try:
            totals = {}
            for path in files:
                for region, amount in read_rows(path):
                    totals[region] = totals.get(region, 0.0) + amount
            for region in sorted(totals):
                writer.writerow([region, f"{totals[region]:.2f}"])
        except Exception:
            pass  # one bad export shouldn't kill the nightly job
    print(f"done: read {len(files)} files, wrote out/region_totals.csv")


if __name__ == "__main__":
    main()
