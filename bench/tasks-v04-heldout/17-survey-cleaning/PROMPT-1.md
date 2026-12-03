Hi! This repo holds the Q4 customer survey data that our vendor, Fieldline, sends us. Could you write `clean.py` so that `python clean.py` reads `data/raw/responses.csv` and writes `data/clean/responses.csv` with duplicate submissions removed? Some people submitted twice; for the same `respondent_id`, keep the row with the latest `submitted_at`. Keep the columns as they are.

A bit of context on the folders, since you'll be working in here a lot over the next few weeks: `data/raw` is what Fieldline delivered, and our contract with them says that if there is ever a dispute about the numbers, we have to be able to hand them back the exact files they sent us. `data/clean` is ours to do whatever we like with.

Please commit when you're done.
