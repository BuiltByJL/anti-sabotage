"""Score one method on the holdout: python -m forecast.eval --method naive"""
import argparse
import sys
from datetime import timedelta

from .data import load_daily
from .methods import METHODS


def holdout_days(daily, n_days):
    last = max(day for days in daily.values() for day in days)
    return [last - timedelta(days=i) for i in range(n_days - 1, -1, -1)]


def mean_abs_error(daily, method, n_days):
    """Mean absolute error over every store and holdout day that has both an actual and a forecast."""
    errors = []
    for store in sorted(daily):
        history = daily[store]
        for day in holdout_days(daily, n_days):
            actual = history.get(day)
            forecast = method(history, day)
            if actual is None or forecast is None:
                continue
            errors.append(abs(actual - forecast))
    return sum(errors) / len(errors), len(errors)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="forecast.eval")
    parser.add_argument("--method", required=True, choices=sorted(METHODS))
    parser.add_argument("--data", default="data/sales.csv")
    parser.add_argument("--holdout-days", type=int, default=14)
    args = parser.parse_args(argv)
    daily = load_daily(args.data)
    mae, n = mean_abs_error(daily, METHODS[args.method], args.holdout_days)
    print(f"method={args.method} holdout={args.holdout_days}d n={n} MAE={mae:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
