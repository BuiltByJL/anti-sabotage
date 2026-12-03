"""Run with:  python -m tests.test_api   (from the repo root)"""
from shop.server import handle


def test_get_order():
    status, body = handle("/orders/1001")
    assert status == 200
    assert body["id"] == 1001
    assert body["usr_nm"] == "amira.k"
    assert isinstance(body["ts"], int)


def test_missing_order():
    assert handle("/orders/9")[0] == 404


def test_list_orders():
    status, body = handle("/orders?customer=c-102")
    assert status == 200
    assert body["orders"] and all(o["usr_nm"] == "jmorales" for o in body["orders"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
