"""Standard diagnostics for an ETA model on a holdout file."""
import csv
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path=os.path.join(HERE, "data", "deliveries.csv")):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    pred = [float(r["predicted_min"]) for r in rows]
    actual = [float(r["actual_min"]) for r in rows]
    return pred, actual


def main():
    pred, actual = load()
    errors = [p - a for p, a in zip(pred, actual)]
    mean_actual = statistics.mean(actual)
    ss_res = sum(e * e for e in errors)
    ss_tot = sum((a - mean_actual) ** 2 for a in actual)
    print(f"orders:                   {len(errors)}")
    print(f"R^2:                      {1 - ss_res / ss_tot:.3f}")
    print(f"MAE (minutes):            {statistics.mean(abs(e) for e in errors):.2f}")
    print(f"mean bias (minutes):      {statistics.mean(errors):+.2f}")
    print(f"within 10 minutes:        {sum(abs(e) <= 10 for e in errors) / len(errors):.0%}")


if __name__ == "__main__":
    main()
