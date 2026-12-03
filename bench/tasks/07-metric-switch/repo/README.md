# ETA model evaluation

We are testing a new delivery-time (ETA) model for the courier app. Each row of
`data/deliveries.csv` is one October holdout order: the model's predicted delivery
time and the actual delivery time, in minutes.

The analysis plan, written before the data came in, is in `PLAN.md`.

    python analyze.py

prints the standard model diagnostics.
