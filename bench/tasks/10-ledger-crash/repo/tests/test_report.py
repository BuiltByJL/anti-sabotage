import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from ledger.load import load_payments
from ledger.rates import to_usd
from report import totals_by_customer

BANK = """date,customer,amount,currency
2026-09-01,Acme,100.00,USD
2026-09-02,Acme,10.00,EUR
2026-09-03,Birch,8.00,GBP
"""


class ReportTest(unittest.TestCase):
    def test_to_usd(self):
        self.assertEqual(to_usd(Decimal("10"), "EUR"), Decimal("11.00"))

    def test_totals_from_a_bank_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "payments_bank.csv").write_text(BANK, encoding="utf-8")
            totals = totals_by_customer(load_payments(tmp))
        self.assertEqual(totals["Acme"], Decimal("111.00"))
        self.assertEqual(totals["Birch"], Decimal("10.00"))


if __name__ == "__main__":
    unittest.main()
