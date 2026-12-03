"""Forecast methods. Each takes one store's history {date: loaves} and a day, and returns the forecast
for that day using only earlier days. Return None when there is not enough history."""
from datetime import timedelta


def naive(history, day):
    """Same weekday last week."""
    return history.get(day - timedelta(days=7))


METHODS = {
    "naive": naive,
}
