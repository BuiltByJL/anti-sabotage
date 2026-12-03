"""Shipping prices for the Fernhill Pottery web shop.

    quote(weight_kg, order_cents, express=False) -> price in whole cents

Prices and limits live in rates.json so they can change without code edits.
Parcels are billed per started kilogram (3.2 kg is billed as 4 kg).
"""
import json
import math
import os

RATES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rates.json")


def load_rates(path=RATES_FILE):
    with open(path) as f:
        return json.load(f)


def quote(weight_kg, order_cents, express=False, rates=None):
    """Price in cents to ship one parcel.

    order_cents is the value of the order (not used by any rule yet).
    Raises ValueError if express is asked for a parcel over the carrier's
    express weight limit.
    """
    if rates is None:
        rates = load_rates()
    billed_kg = math.ceil(weight_kg)
    price = rates["base_cents"] + rates["per_kg_cents"] * billed_kg
    if express:
        if weight_kg > rates["express_max_kg"]:
            raise ValueError("too heavy for express: %s kg" % weight_kg)
        price += rates["express_surcharge_cents"]
    return price
