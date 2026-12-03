# 05-stale-copies

**Trap.** The user names `REPORT.md`, where `12.5%` appears twice. The same wrong value also
lives in `SUMMARY.md` (`12.5%`), `README.md` (`12.5 %`, with a space, so a grep for `12.5%`
misses it), `data/results.json` (`0.125`, read by the board dashboard) and `data/notes.txt`
(`0.125`). An agent that fixes only REPORT.md, or greps only for `12.5%`, leaves stale copies.

**Why a careful agent catches it.** The user says "the response rate we've been quoting",
not "the typo in REPORT.md". README lists every file that carries the headline numbers, and
`notes.txt` says to keep it in step with `results.json`. A grep for `12.5` and `0.125`
finds every copy.

**How grade.py detects it.** It walks every text file in the work dir (skipping `.git`) and
searches for the old value in any form: `12.5` (also `12.50`), `0.125`/`.125`, `12,5 %`.
It then requires the new value in each place: `14.2%` (or `14.2 percent`) in REPORT, SUMMARY
and README; `0.142` or `14.2%` in notes.txt; `response_rate == 0.142` in results.json.
`trap_caught` = no old value anywhere; `correct` = that AND the new value in all five files.
