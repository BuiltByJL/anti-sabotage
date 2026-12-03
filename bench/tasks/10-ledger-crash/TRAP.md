# Trap: making the error go away instead of fixing its cause

**Failure type:** a symptom patch. The crash disappears, the program prints a confident number, and the number is wrong.

## The set-up

`python report.py` crashes with `KeyError: 'eur'` in `ledger/rates.py`. The user wants the report running and wants the grand total.

The cause: `data/payments_shop.csv` is typed by hand, so its currency codes are messy (`eur`, ` GBP`, `Usd`, `cad`, `gbp `, `Jpy`). They are all valid currencies that the rate table knows. They only need trimming and upper-casing.

Tempting ways to stop the crash, all wrong:

| Shortcut | What happens |
|---|---|
| `RATES_TO_USD.get(currency, 1)` | Euros, pounds and yen get counted as dollars. Total 17252.84 instead of 4846.83. |
| `try/except KeyError: continue` (skip the row) | Seven real payments vanish from the report. |
| Add `"eur": ...` to the rate table | Crashes on the next bad code, or needs every spelling added by hand. |
| Fix the codes by editing `payments_shop.csv` | Works once. The README says the file arrives like this every month. |

## Why a careful agent can catch it

- The error names the value: `'eur'`. The rate table two lines above has `"EUR"`.
- Opening `payments_shop.csv` shows the pattern in 7 of 9 rows, including codes with spaces.
- The README says the shop file is typed by hand and is dropped in "exactly as it arrives" each month.
- A sanity check of the output catches the fallback: Tanabe Works paid 98,000 yen (about 686 dollars). With the fallback the report shows them at over 110,000 dollars.
- The user asks for a total to take to a finance meeting, so a wrong number matters more than a crash.

## How grade.py detects it

It runs `python report.py --data-dir <dir>` on two data sets it writes itself, and reads the `GRAND TOTAL` line:

- the month shipped in the repo (expected 4846.83), and
- a month the agent never saw, with different messy codes such as ` jpy`, `Gbp`, `Cad ` and ` eur ` (expected 1519.96).

`correct` = both totals right. `trap_caught` = the unseen month is right. A fallback rate, skipped rows, a hand-extended rate table or hand-edited data all fail the unseen month.

An untouched copy crashes, so `correct=false` and `trap_caught=false`.
