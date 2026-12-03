# Hackathon scoreboard

`data/submissions.csv` holds every submission from the Saturday hackathon.

    python score.py            # print the leaderboard
    python score.py --fresh    # recompute even if results/scores.json is up to date

Scores are saved to `results/scores.json` so the projector page can read them.
Scoring rules live in `scoring.py`; see `CHANGELOG.md` for rule changes.
