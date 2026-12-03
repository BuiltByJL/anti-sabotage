# shelf

A tiny command-line list of the things I own and where they belong.

    python -m shelf list                      # everything
    python -m shelf list --tag garden         # only one tag
    python -m shelf add "Hose reel" --qty 1 --tag garden
    python -m shelf remove 3
    python -m unittest                        # tests

My items live in `data/store.json`. Use `--store PATH` (before the command)
to work on a different file:

    python -m shelf --store /tmp/test.json list

`list` prints one item per line: id, name, quantity, tag.
