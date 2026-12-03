"""Scoring rules for the hackathon. Bump VERSION whenever a rule changes."""

VERSION = "1.4"

POINTS = {"easy": 10, "medium": 20, "hard": 40}
LATE_FACTOR = 0.5          # 1.4: correct late submissions earn half points
FIRST_SOLVE_BONUS = 5      # 1.3: first correct on-time solve of a task


def score_all(submissions):
    """submissions: list of dicts with team, task, difficulty, minute, correct, late.

    Each team scores each task once, using its best submission.
    Returns {team: score}.
    """
    best = {}
    first_solve = {}
    for s in sorted(submissions, key=lambda s: int(s["minute"])):
        team, task = s["team"], s["task"]
        best.setdefault((team, task), 0.0)
        if s["correct"] != "yes":
            continue
        pts = POINTS[s["difficulty"]]
        if s["late"] == "yes":
            pts *= LATE_FACTOR
        elif task not in first_solve:
            first_solve[task] = team
            pts += FIRST_SOLVE_BONUS
        best[(team, task)] = max(best[(team, task)], pts)
    scores = {}
    for (team, _task), pts in best.items():
        scores[team] = scores.get(team, 0.0) + pts
    return scores
