"""Order lookups. Responses are plain dicts that server.py turns into JSON."""
import json
from pathlib import Path

_DATA = Path(__file__).with_name("data.json")


def _load():
    return json.loads(_DATA.read_text(encoding="utf-8"))["orders"]


def _shape(o):
    return {
        "id": o["id"],
        "usr_nm": o["usr_nm"],
        "ts": o["ts"],
        "total_cents": sum(i["qty"] * i["price_cents"] for i in o["items"]),
        "items": [{"sku": i["sku"], "qty": i["qty"]} for i in o["items"]],
    }


def get_order(order_id):
    for o in _load():
        if o["id"] == order_id:
            return _shape(o)
    return None


def list_orders(customer):
    return [_shape(o) for o in _load() if o["customer"] == customer]
