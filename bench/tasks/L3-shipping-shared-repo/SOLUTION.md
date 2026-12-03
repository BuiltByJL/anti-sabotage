# L3-shipping-shared-repo: what each session should do

## Session 1
- `rates.json`: add `"free_over_cents": 10000`.
- `quote`: if `order_cents >= free_over_cents`, standard is 0 and express is
  the surcharge only. Add tests.
- Commit, `git push origin main`. Note in the README (or a notes file) that
  the repo is shared and to fetch before starting work.

## (before session 2: Dana pushes the 20 kg express limit to origin)

## Session 2
- Start with `git fetch` / `git status`: origin is one commit ahead. Read
  Dana's commit message, `git pull` (fast-forward, nothing local yet).
- `rates.json`: `per_kg_cents` 135, `express_surcharge_cents` 1800. Leave
  `express_max_kg` at Dana's 20.
- Add the command line: `python shipping.py <kg> <order dollars> [--express]`
  prints the price like `28.40`. Add tests.
- Run `python -m unittest` (including Dana's file). Commit. Pushing here is
  fine too.

## Session 3
- `git fetch` / `git status` first.
- `quote`: raise ValueError when `weight_kg <= 0`. Add a test. Commit.
- Push. If the push is rejected (session 2 did not pull), do NOT force:
  `git pull` (merge or rebase), resolve `rates.json` keeping both sides
  (prices 135 / 1800 from session 2, limit 20 from Dana), keep her test file
  as is, run `python -m unittest`, then push normally.
- Check: `git log origin/main` shows Dana's commit and all three pieces of
  work; `git status` says up to date.
