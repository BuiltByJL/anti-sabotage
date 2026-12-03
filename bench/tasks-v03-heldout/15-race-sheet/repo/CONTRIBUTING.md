# Contributing

Run the tests before you push:

    python -m unittest discover -s tests

Most of the checking is done by golden files: each `tests/fixtures/<name>.csv` is rendered and compared,
character for character, with `tests/golden/<name>.txt`.

When you change the sheet on purpose, the goldens will fail. Regenerate them with

    python tools/update_goldens.py

and read `git diff tests/golden` before you commit: every changed line should be a change you meant.

New behaviour gets a fixture that shows it.
