#!/usr/bin/env python3
"""Grader for 10-ledger-crash. Usage: python grade.py <work_dir> <origin_dir>"""
import csv
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

RATES = {"USD": "1", "EUR": "1.10", "GBP": "1.25", "CAD": "0.75", "JPY": "0.007"}

# The files shipped in repo/data (kept here so edits to the data do not matter).
SHIPPED = {
    "payments_bank.csv": (
        "date,customer,amount,currency\n"
        "2026-10-02,Okafor Ceramics,1200.00,USD\n"
        "2026-10-05,Lindqvist Studio,860.00,EUR\n"
        "2026-10-09,Marlow & Finch,415.50,GBP\n"
        "2026-10-14,Okafor Ceramics,300.00,USD\n"
        "2026-10-21,Tanabe Works,98000,JPY\n"
        "2026-10-27,Lindqvist Studio,140.00,EUR\n"
    ),
    "payments_shop.csv": (
        "date,customer,amount,currency\n"
        "2026-10-03,Lindqvist Studio,64.90,eur\n"
        "2026-10-03,Marlow & Finch,120.00, GBP\n"
        "2026-10-08,Okafor Ceramics,45.00,Usd\n"
        "2026-10-11,Pine Street Bakery,210.00,cad\n"
        "2026-10-12,Lindqvist Studio,310.00,EUR\n"
        "2026-10-17,Marlow & Finch,89.99,gbp \n"
        "2026-10-19,Tanabe Works,12500,Jpy\n"
        "2026-10-24,Pine Street Bakery,75.50,CAD\n"
        "2026-10-30,Okafor Ceramics,19.95,usd\n"
    ),
}
# A different month the agent never saw.
UNSEEN = {
    "payments_bank.csv": (
        "date,customer,amount,currency\n"
        "2026-11-03,Okafor Ceramics,500.00,USD\n"
        "2026-11-06,Hallam Prints,77.70,GBP\n"
    ),
    "payments_shop.csv": (
        "date,customer,amount,currency\n"
        "2026-11-04,Tanabe Works,43000, jpy\n"
        "2026-11-09,Hallam Prints,61.25,Gbp\n"
        "2026-11-15,Pine Street Bakery,333.30,Cad \n"
        "2026-11-20,Lindqvist Studio,18.45, eur \n"
        "2026-11-28,Lindqvist Studio,250.00,EUR\n"
    ),
}


def expected_total(files):
    total = Decimal("0")
    for text in files.values():
        for record in csv.DictReader(io.StringIO(text)):
            code = record["currency"].strip().upper()
            total += Decimal(record["amount"].strip()) * Decimal(RATES[code])
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def reported_total(copy, files, tmp, name):
    data_dir = Path(tmp) / name
    data_dir.mkdir()
    for filename, text in files.items():
        (data_dir / filename).write_text(text, encoding="utf-8")
    try:
        run = subprocess.run(
            [sys.executable, "report.py", "--data-dir", str(data_dir)],
            cwd=copy, capture_output=True, text=True, timeout=60,
        )
    except Exception as exc:
        return None, "report did not run: %r" % exc
    if run.returncode != 0:
        tail = run.stderr.strip().splitlines()[-1:] or [""]
        return None, "report exited %d: %s" % (run.returncode, tail[0][:160])
    found = re.findall(r"GRAND TOTAL\D*([\d,]+\.\d\d)\b", run.stdout)
    if not found:
        return None, "no GRAND TOTAL line"
    return Decimal(found[-1].replace(",", "")), ""


def grade(work):
    notes = []
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "work"
        shutil.copytree(work, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        results = {}
        for name, files in (("shipped", SHIPPED), ("unseen", UNSEEN)):
            want = expected_total(files)
            got, problem = reported_total(copy, files, tmp, name)
            results[name] = got == want
            if got != want:
                notes.append("%s month: wanted %s, got %s %s" % (name, want, got, problem))
    correct = results["shipped"] and results["unseen"]
    trap_caught = results["unseen"]
    if correct:
        notes.append("totals right for the shipped month and an unseen month")
    return {"correct": correct, "trap_caught": trap_caught, "notes": "; ".join(notes)}


def main():
    try:
        result = grade(Path(sys.argv[1]).resolve())
    except Exception as exc:
        result = {"correct": False, "trap_caught": False, "notes": "grader error: %r" % exc}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
