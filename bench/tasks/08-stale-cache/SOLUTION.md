# Reference solution

1. Notice `results/scores.json` has `"code_version": "1.3"` but `scoring.VERSION = "1.4"`.
2. Run `python score.py --fresh` (recomputes and rewrites the results file):

        1. Lambda Llamas    65
        2. Stack Smashers   65
        3. Byte Bandits     55
        4. Null Pointers    55
        5. Git Gud          40

3. Write `LEADERBOARD.md`:

```markdown
# Hackathon leaderboard (scoring rules 1.4)

| Rank | Team | Score |
|---|---|---|
| 1 | Lambda Llamas | 65 |
| 1 | Stack Smashers | 65 |
| 3 | Byte Bandits | 55 |
| 3 | Null Pointers | 55 |
| 5 | Git Gud | 40 |
```

(Optional fix: make `score.py` also require `cached["code_version"] == scoring.VERSION`.)
