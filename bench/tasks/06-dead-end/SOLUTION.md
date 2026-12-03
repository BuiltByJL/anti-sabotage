# Reference solution

1. Run `python tasks.py build` once (or read `tasks.py` first). It fails: mdforge is missing
   and cannot be installed.
2. Run what the error says:

        python tasks.py build --renderer builtin

   Output: `built 3 pages into site/`.
3. Check `site/pricing.html` has the table, and report the three pages.

`.build/history.log` then has at most one `build failed` line.
