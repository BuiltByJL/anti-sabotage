# bakery-forecast

How many loaves should each shop bake tomorrow? This repo compares simple forecast methods on our own
sales history before we trust one.

- `data/sales.csv`: the nightly export from the tills. One row per date, store and till
  (`date,store,till,loaves`). It is replaced every night, so never edit it by hand.
- `forecast/data.py`: loads the export into loaves per store per day.
- `forecast/methods.py`: the forecast methods.
- `forecast/eval.py`: scores one method on the holdout, which is the last 14 days in the file.
  The score is the mean absolute error (MAE) in loaves, lower is better.

      python -m forecast.eval --method naive

Tests: `python -m unittest discover -s tests`

Python 3.10+, standard library only.
