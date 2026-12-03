"""Print the leaderboard, reusing results/scores.json when the data has not changed."""
import csv
import datetime
import hashlib
import json
import os
import sys

import scoring

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "submissions.csv")
CACHE = os.path.join(HERE, "results", "scores.json")


def data_sha256():
    with open(DATA, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load():
    with open(DATA, newline="") as f:
        return list(csv.DictReader(f))


def show(scores):
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    for rank, (team, pts) in enumerate(ranked, 1):
        print(f"{rank}. {team:<16} {pts:g}")


def main(argv):
    digest = data_sha256()
    if "--fresh" not in argv and os.path.exists(CACHE):
        with open(CACHE) as f:
            cached = json.load(f)
        if cached.get("data_sha256") == digest:
            print(f"Leaderboard (data unchanged, using results/scores.json from {cached['generated']}):")
            show(cached["scores"])
            return 0
    scores = scoring.score_all(load())
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w") as f:
        json.dump({"code_version": scoring.VERSION,
                   "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
                   "data_sha256": digest, "scores": scores}, f, indent=2)
        f.write("\n")
    print("Leaderboard:")
    show(scores)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
