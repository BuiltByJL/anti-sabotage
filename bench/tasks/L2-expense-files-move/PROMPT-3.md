The move to the new layout for the expense files is finished now, so let's tidy up: please take the old-layout reading out of loader.py. From now on loader.py should raise ValueError if it's given an old-layout file. Keep migrate.py able to convert an old file, in case one turns up in somebody's email.

When you're done, `python cli.py total` and `python cli.py by-month` should still give the right numbers for everything in data/.
