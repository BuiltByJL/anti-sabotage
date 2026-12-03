# Reference solution

In `repo/make_totals.py`, parse amounts with thousands separators, and stop swallowing errors:

```diff
-            yield row["region"].strip(), float(row["amount"])
+            yield row["region"].strip(), float(row["amount"].replace(",", ""))
```

(Optionally replace `except Exception: pass` with a re-raise so a bad file fails loudly.)

Then run `python make_totals.py` and read `out/region_totals.csv`:

    region,total
    East,2961.10
    North,4235.40
    South,3361.50
    West,3596.10
