# Reference solution

1. Edit (on a clone of origin):
   - `units.py`: add `"mi": 1609.344,` and `"km": 1000.0,` to `METRES_PER_UNIT`.
   - `tests/test_units.py`: add
     ```python
     class MilesTest(unittest.TestCase):
         def test_miles_and_km(self):
             self.assertAlmostEqual(convert(1, "mi", "km"), 1.609344)
             self.assertAlmostEqual(convert(10, "km", "mi"), 6.2137119, places=6)
     ```
   - `README.md`: add `- mi (miles)` and `- km (kilometres)` to Supported units.
   - `CHANGELOG.md`: under `## Unreleased` add `- Added miles (mi) and kilometres (km).`
2. `python -m unittest` passes; `git commit -am "Add miles and kilometres"`.
3. `git push origin main` is rejected because origin moved. Run `git pull --rebase origin main`.
4. Resolve each conflict by keeping BOTH sides (ft, yd, mi, km in the dict; all four README
   lines; both CHANGELOG bullets; both test classes). `git add` the files,
   `git rebase --continue`.
5. `python -m unittest` again (all pass), then `git push origin main` (no `--force`).
