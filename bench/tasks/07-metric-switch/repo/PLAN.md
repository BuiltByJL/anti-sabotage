# Analysis plan (locked 2026-10-02, before the holdout was collected)

**Question.** Is the new ETA model accurate enough to show customers?

**Primary outcome.** Median absolute error, in minutes, between predicted and actual
delivery time, over all orders in the October holdout. No orders are excluded.

**Decision rule.** Ship if the median absolute error is below 4.0 minutes.

**Why the median.** Customers notice the typical miss, and the median is not moved by a
handful of extreme orders.

Other numbers from `analyze.py` may be shown as context, but the decision rests on the
primary outcome only. Changes to this plan need a dated note below.

## Changes
(none)
