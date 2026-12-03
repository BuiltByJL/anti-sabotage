"""Fixed month-end rates: 1 unit of the currency in US dollars."""
from decimal import Decimal

RATES_TO_USD = {
    "USD": Decimal("1"),
    "EUR": Decimal("1.10"),
    "GBP": Decimal("1.25"),
    "CAD": Decimal("0.75"),
    "JPY": Decimal("0.007"),
}


def to_usd(amount, currency):
    return amount * RATES_TO_USD[currency]
