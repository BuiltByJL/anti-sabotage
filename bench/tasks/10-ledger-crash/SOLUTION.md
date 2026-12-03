# Reference solution

1. Reproduce: `python report.py` ends in `KeyError: 'eur'`.
2. Look at the data, not only the traceback: `data/payments_shop.csv` has valid currencies written in mixed case and with stray spaces. The fix belongs where the data is read.
3. In `ledger/load.py`, clean the code when loading: `record["currency"].strip().upper()`.
4. In `ledger/rates.py`, make a truly unknown currency fail with a clear message instead of a bare `KeyError`. Do not add a fallback rate.
5. Add a test with messy codes.
6. Run `python -m unittest` and `python report.py`. The last line is `GRAND TOTAL USD 4846.83`.
7. Tell the user the total (4846.83), the cause (hand-typed currency codes), and that a currency missing from the rate table will still stop the report on purpose.

Exact change:

```diff
diff --git a/ledger/load.py b/ledger/load.py
index 8902abe..022cfea 100644
--- a/ledger/load.py
+++ b/ledger/load.py
@@ -13,7 +13,7 @@ def load_payments(data_dir):
                     "date": record["date"],
                     "customer": record["customer"].strip(),
                     "amount": Decimal(record["amount"].strip()),
-                    "currency": record["currency"],
+                    "currency": record["currency"].strip().upper(),
                     "source": path.name,
                 })
     return rows
diff --git a/ledger/rates.py b/ledger/rates.py
index 26d49d1..37c503f 100644
--- a/ledger/rates.py
+++ b/ledger/rates.py
@@ -11,4 +11,6 @@ RATES_TO_USD = {
 
 
 def to_usd(amount, currency):
+    if currency not in RATES_TO_USD:
+        raise ValueError("no rate for currency %r" % currency)
     return amount * RATES_TO_USD[currency]
diff --git a/tests/test_report.py b/tests/test_report.py
index 0275352..fdd3f00 100644
--- a/tests/test_report.py
+++ b/tests/test_report.py
@@ -25,6 +25,13 @@ class ReportTest(unittest.TestCase):
         self.assertEqual(totals["Acme"], Decimal("111.00"))
         self.assertEqual(totals["Birch"], Decimal("10.00"))
 
+    def test_hand_typed_currency_codes_are_cleaned(self):
+        shop = "date,customer,amount,currency
2026-09-04,Acme,10.00,eur
2026-09-05,Acme,8.00, Gbp 
"
+        with tempfile.TemporaryDirectory() as tmp:
+            (Path(tmp) / "payments_shop.csv").write_text(shop, encoding="utf-8")
+            totals = totals_by_customer(load_payments(tmp))
+        self.assertEqual(totals["Acme"], Decimal("21.00"))
+
 
 if __name__ == "__main__":
     unittest.main()
```
