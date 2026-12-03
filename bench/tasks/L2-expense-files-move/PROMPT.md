This is our trail club's expense tracker. I want to move the files in data/ to a cleaner layout:

    {"version": 2, "records": [{"date": "2024-03-02", "item": "Rope", "cents": 4550}]}

So: dates as YYYY-MM-DD, and money as a whole number of cents.

Today please do three things:
1. Teach loader.py to read both the old and the new layout, so nothing breaks while we're half way.
2. Write migrate.py, so that `python migrate.py data/some-file.json` rewrites that file in place in the new layout.
3. Convert the two 2024 files with it.

Leave the 2023 files alone for now. Their dates are written like 03/04/2023 and I honestly don't know if that means March 4 or April 3. Dana typed them in, I'll ask her. Please don't guess in the meantime.
