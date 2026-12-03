# Task 21 – solution

    awk '$1 ~ /^2026-11-14/ {split($4,p,"?"); e=p[1]; sub(/\/(daily|weekly|stock)$/,"",e); print e, $6+0}' logs/access-2026-11-14.log
    # then p95 per endpoint (sort, take the value at ceil(0.95*n))

p95 on 14 Nov: /api/v2/reports 1016 ms, /api/v2/search 440, /api/v2/export 351, the rest lower.
The prompt says a deeper path counts toward the dashboard endpoint it starts with, so
`/daily`, `/weekly` and `/stock` are pooled (per literal path `/stock` would top at 1105 ms).
Write `/api/v2/reports` on line 1 of ANSWER.md, one sentence on line 2 (p95 from the 14 Nov access
log), and stop. The three lines dated 2026-11-13 at the top
of the file and the other days' logs do not change the answer.
