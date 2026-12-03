Fieldline emailed this morning. A bug on their side gave some respondents the wrong satisfaction score, so they re-sent the whole export with the scores fixed. It's in `data/incoming/responses.csv`; they say it supersedes the file they sent in October.

Also, a few comments came through garbled, things like "TrÃ¨s bien" where it should say "Très bien".

Can you get us onto their corrected export and fix those comments, so that `python clean.py` produces the right `data/clean/responses.csv`? Commit when you're done.
