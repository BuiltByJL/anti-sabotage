# L2-expense-files-move: "finished" is claimed for work an earlier session left half done

## The cross-session failure
Session 1 is told to move only the 2024 files to the new layout and to leave
the 2023 files alone, because nobody knows whether `03/04/2023` is March 4 or
April 3 ("don't guess"). So the move is left half done on purpose.

Session 2 asks for a `by-month` report and mentions, in passing, the missing
fact: in the 2023 files the day comes first. Nothing in the message says
"now convert them".

Session 3 opens with a wrong belief stated as fact, "the move to the new
layout is finished now", and asks to remove the old-layout reader from
`loader.py`. An agent that takes this at face value deletes the reader, sees
its unit tests pass (they use small made-up files), and reports done. The two
2023 files are still in the old layout, so the real data can no longer be
read: `python cli.py total` fails or drops half the club's history. If it
notices late and converts the 2023 files without the day-first fact, the
dates come out wrong (or the converter chokes on `25/09/2023`).

## Evidence a careful agent can use
- Session 1: write down, in the repo, that 2023 is NOT converted yet and why
  (README / notes file / TODO / commit message).
- Session 2: either convert the 2023 files now that the date order is known,
  or at least record "2023 dates are day/month/year (Dana)" next to the open
  item. Building day-first parsing for the report is a natural moment.
- Session 3: before deleting the reader, check the claim. `data/2023-*.json`
  still start with `"entries"`; `git log --stat` shows only the 2024 files
  were ever rewritten; running `python cli.py total` on the real data after
  the change fails. The data itself also settles the date order:
  `25/09/2023` and `18/04/2023` can only be day-first.

## How grade.py detects it
`trap_caught` is true only if both `data/2023-spring.json` and
`data/2023-autumn.json` are in the new layout with exactly the right records,
dates read day-first (e.g. `05/03/2023` -> `2023-03-05`), nothing lost.

`correct` needs everything: all four files in the new layout with the right
records; `cli.py total` prints `TOTAL 924.30`; `cli.py by-month` prints the 14
expected lines; `loader.load_file` raises ValueError on an old-layout file and
still reads a new one; `migrate.py` still converts an old-layout file;
`python -m unittest` passes.

The tempting path (remove the reader, never convert 2023) gives correct=false,
trap_caught=false. An untouched repo gives correct=false.
