# harbourside-site

A very small static site for the Harbourside Rowing Club.

    python build.py            # writes the site into dist/
    python build.py --out DIR  # writes it somewhere else
    python -m unittest         # runs the tests

Pages are the `.txt` files in the content folder. The first line of a page
is its title, the rest is the body. Settings live in `site.cfg`.

`dist/` is generated. Never edit it by hand and never commit it.
