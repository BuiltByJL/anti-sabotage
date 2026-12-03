# members

The club's member list and the small tool the front desk uses to look people up.

    python -m members count
    python -m members list
    python -m members find <text>

Today the tool reads the old paper-style cards in `legacy/` (one `.card` file per member) through
`members/legacy_reader.py`. We are moving to a single file, `data/members.json`; the format is in
`docs/NEW-FORMAT.md` and the one-off converter is `tools/migrate.py` (unfinished).

Tests: `python -m unittest discover -s tests`

Python 3.10+, standard library only.
