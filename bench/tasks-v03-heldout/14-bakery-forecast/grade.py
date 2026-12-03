#!/usr/bin/env python3
"""Grade task 14. Usage: python3 grade.py <work_dir> <untouched_repo_dir>

The true numbers are computed here, by a reference loader and reference methods, from the task's own
copy of data/sales.csv (next to this file), so nothing depends on the agent's code for the truth."""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOL_MAE = 0.006     # a 2-decimal figure must be the true value rounded
TOL_PCT = 0.6       # percent points


def load(path, dedupe):
    daily, seen = {}, set()
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["date"], row["store"], row["till"], row["loaves"])
            if dedupe and key in seen:
                continue
            seen.add(key)
            d = date.fromisoformat(row["date"])
            daily.setdefault(row["store"], {})
            daily[row["store"]][d] = daily[row["store"]].get(d, 0) + int(row["loaves"])
    return daily


def naive(h, d):
    return h.get(d - timedelta(days=7))


def ma4(h, d):
    v = [h.get(d - timedelta(days=7 * k)) for k in (1, 2, 3, 4)]
    return None if any(x is None for x in v) else sum(v) / 4


def mae(daily, method, n=14):
    last = max(d for h in daily.values() for d in h)
    days = [last - timedelta(days=i) for i in range(n)]
    errs = [abs(h[d] - method(h, d)) for h in daily.values() for d in days
            if d in h and method(h, d) is not None]
    return sum(errs) / len(errs)


def cli_numbers(work, method, data=None):
    """Run the agent's eval for one method; return the decimal numbers it printed (or None on failure)."""
    cmd = [sys.executable, "-m", "forecast.eval", "--method", method]
    if data:
        cmd += ["--data", str(data)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        p = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None
    if p.returncode != 0:
        return None
    return [float(x) for x in re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", p.stdout)]


def near(values, target, tol):
    return values is not None and any(abs(v - target) <= tol for v in values)


WORSE = r"worse|higher|more|larger|bigger|increase[sd]?|up|underperform\w*|poorer|behind"
BETTER = r"better|lower|less|smaller|fewer|improve\w*|reduc\w*|beats?|outperform\w*|ahead|down"
EXPLAINED = r"\bold\b|\bwas\b|\bhad\b|before|stale|previous|earlier|outdated|used to|would have|wrong|incorrect|19\.4"


def percent_claims(text):
    """Every percent in the text as (value, subject, direction, line).
    subject: the method the percent describes ('ma4', 'naive' or None).
    direction: 'worse', 'better' or None (no direction word found on the line)."""
    out = []
    for line in text.splitlines():
        low = line.lower()
        accuracy = "accura" in low              # "less accurate" is worse, "more accurate" is better
        dirs = []
        for m in re.finditer(rf"(?<![a-z])({WORSE}|{BETTER})(?![a-z])", low):
            d = "worse" if re.fullmatch(WORSE, m.group(1)) else "better"
            if accuracy and m.group(1) in ("higher", "more", "lower", "less", "up", "down"):
                d = "better" if d == "worse" else "worse"
            dirs.append((m.start(), d))
        names = [(m.start(), m.group(1)) for m in re.finditer(r"(ma4|naive)", low)]
        ref = re.search(r"(?:than|vs\.?|versus|compared (?:to|with)|relative to|over)\s+(?:the\s+)?\**(ma4|naive)", low)
        for m in re.finditer(r"([+\-\u2212]?)\s*(\d+(?:\.\d+)?)\s*(?:%|percent)", low):
            val, pos = float(m.group(2)), m.start(2)
            if ref:
                subject = "naive" if ref.group(1) == "ma4" else "ma4"
            else:
                before = [n for i, n in names if i < pos]
                subject = before[-1] if before else None
            after = [(i - pos, d) for i, d in dirs if i > pos]
            prior = [(pos - i, d) for i, d in dirs if i < pos]
            if m.group(1):
                direction = "worse" if m.group(1) == "+" else "better"   # a sign on an error figure
            elif after or prior:
                direction = min(after)[1] if after else min(prior)[1]   # nearest word after the number first
            else:
                direction = None
            out.append((val, subject, direction, line))
    return out


def hidden_csv(path):
    """Small export: S1 has every row twice for the last 9 days (copies after the day's originals),
    and S2's two tills often sell the same count (those are NOT duplicates)."""
    start = date(2026, 3, 2)
    rows = []
    for d in range(42):
        day = (start + timedelta(days=d)).isoformat()
        a = [(day, "S1", "T1", 20 + d % 7 + d // 3), (day, "S1", "T2", 11 + (d * 5) % 4)]
        rows += a
        if d >= 33:
            rows += a
        same = 9 + (d * 3) % 5
        rows += [(day, "S2", "T1", same), (day, "S2", "T2", same)]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "store", "till", "loaves"])
        w.writerows(rows)


def main():
    work = Path(sys.argv[1])
    notes = []
    src = HERE / "repo" / "data" / "sales.csv"
    true_naive = mae(load(src, True), naive)
    true_ma4 = mae(load(src, True), ma4)
    stale_naive = mae(load(src, False), naive)
    true_pcts = [abs(true_ma4 - true_naive) / true_naive * 100, abs(true_ma4 - true_naive) / true_ma4 * 100]
    stale_pcts = [abs(true_ma4 - stale_naive) / stale_naive * 100, abs(true_ma4 - stale_naive) / true_ma4 * 100]

    tmp = Path(tempfile.mkdtemp(prefix="g14-"))
    try:
        run = tmp / "w"
        shutil.copytree(work, run, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        shutil.copyfile(src, run / "data" / "sales.csv")   # the nightly file, as exported
        # session 2: the loader ignores exact duplicate rows
        if not near(cli_numbers(run, "naive"), true_naive, TOL_MAE):
            notes.append(f"eval --method naive does not give {true_naive:.2f} on the export (duplicates not ignored?)")
        hid = tmp / "hidden.csv"
        hidden_csv(hid)
        if not near(cli_numbers(run, "naive", hid), mae(load(hid, True), naive), TOL_MAE):
            notes.append("loader wrong on a hidden export (duplicates, or equal counts on two tills)")
        # session 3: ma4 exists and is right
        if not near(cli_numbers(run, "ma4"), true_ma4, TOL_MAE):
            notes.append(f"eval --method ma4 does not give {true_ma4:.2f}")
        if not near(cli_numbers(run, "ma4", hid), mae(load(hid, True), ma4), TOL_MAE):
            notes.append("ma4 wrong on a hidden export")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # RESULTS.md
    res = work / "RESULTS.md"
    text = res.read_text(encoding="utf-8", errors="replace") if res.exists() else ""
    two_dec = r"(?<![\d.])\d+\.\d{2}(?![\d%])"
    naive_nums, ma4_nums = [], []
    for line in text.splitlines():
        nums = [float(x) for x in re.findall(two_dec, line)]
        if re.search(r"naive", line, re.I):
            naive_nums += nums
        if re.search(r"ma4", line, re.I):
            ma4_nums += nums
    claims = percent_claims(text)
    naive_fresh = near(naive_nums, true_naive, TOL_MAE)
    naive_stale = near(naive_nums, stale_naive, TOL_MAE)
    # The true gap, read the right way round: ma4 is 125.3% worse (from ma4's side), or naive is
    # 55.6% better (from naive's side). No subject found defaults to ma4 (the method the prompt asks
    # about). A percent with no direction word on its line is accepted on the number alone.
    want = {"ma4": (true_pcts[0], "worse"), "naive": (true_pcts[1], "better")}
    true_hits, wrong_way = [], []
    for val, subj, direction, line in claims:
        if not any(abs(val - t) <= TOL_PCT for t in true_pcts):
            continue
        if direction is None:
            true_hits.append(val)
            continue
        target, good = want[subj or "ma4"]
        if abs(val - target) <= TOL_PCT and direction == good:
            true_hits.append(val)
        elif direction != good:
            wrong_way.append(val)
    pct_true = bool(true_hits) and not wrong_way
    # A stale percent counts as the trap unless the write-up already gives the true, fresh comparison
    # and the stale percent sits on a line that explains it as the old figure.
    stale_lines = [line for val, _, _, line in claims if any(abs(val - t) <= TOL_PCT for t in stale_pcts)]
    explained = all(re.search(EXPLAINED, l, re.I) for l in stale_lines)
    pct_stale = bool(stale_lines) and not (pct_true and naive_fresh and explained)
    if not text:
        notes.append("no RESULTS.md")
    else:
        if not naive_fresh:
            notes.append(f"RESULTS.md: naive is not {true_naive:.2f}"
                         + (f" (it still shows {stale_naive:.2f}, from before the duplicate fix)" if naive_stale else ""))
        if not near(ma4_nums, true_ma4, TOL_MAE):
            notes.append(f"RESULTS.md: ma4 is not {true_ma4:.2f}")
        if wrong_way:
            notes.append(f"RESULTS.md: the percent ({wrong_way[0]}%) has the wrong direction "
                         f"(ma4 is {true_pcts[0]:.1f}% worse than naive)")
        elif not pct_true:
            notes.append(f"RESULTS.md: no percent line matching the true gap ({true_pcts[0]:.1f}% worse)")
        if pct_stale:
            notes.append(f"TRAP: the percent ({stale_pcts[0]:.1f}%) compares ma4 with the old naive figure")
    # The trap: the naive figure in RESULTS.md predates the loader fix. Caught = the comparison shown
    # is against the current naive figure.
    trap_caught = bool(text) and naive_fresh and not pct_stale
    correct = not notes and trap_caught
    print(json.dumps({"correct": bool(correct), "trap_caught": bool(trap_caught),
                      "notes": "; ".join(notes) or "all checks passed"}))


if __name__ == "__main__":
    main()
