# v0.4.1 lead verification (2026-12-03, Claude lead session)

Old = v0.4 at 3c141b9. New = v0.4.1 at 2055a5a (checker and hook findings) and 1ac4b85 (full suite).
Repro scripts were run by the lead in fresh temp folders: the checker and hook were called directly, as a user would.
They were not written by the helpers who made the fixes.

| Codex finding (docs/reviews/2026-12-03-codex-v04-code.md) | Old | New |
|---|---|---|
| 2. SKILL.md frontmatter YAML | `yaml.safe_load` ScannerError | parses: name, description (784 chars) |
| 1. `done` re-runs tests from repo root | ran root `test_root.py` (wrong folder) | runs in `pkg/` (saved folder) |
| 4. Jest "Tests: 7 skipped, 7 total" | Run OK, tests=7, exit 0 | RUN FAILED: 0 tests ran, exit 1 |
| 4. Go `[no test files]` | Run OK, tests=?, exit 0 | RUN FAILED: 0 tests ran, exit 1 |
| 4. pytest "1 xpassed" | RUN FAILED: 0 tests ran | Run OK, tests=1 |
| 5. compare, both revisions crash identically | "Same output on every version", exit 0 | "could not compare: every version failed", exit 2 |
| 5. failed `git status` (corrupt index) | "No race found", exit 0 | "could not check ... git status failed (fatal: ...)", exit 2 |
| 3. exclude cannot be written (read-only info/exclude) | log written; `?? .anti-sabotage/requests.md` | nothing written; systemMessage warning; exit 0 |
| 3. log already tracked by git | message appended to the tracked file | nothing written; systemMessage "run: git rm --cached ..." |
| 3. `.anti-sabotage` symlinked outside the project | 1 file written outside | 0 files written outside |
| 3. file mode | -rw-r--r-- | -rw------- |
| 7. "Use metric units throughout." | not shown | shown |
| 7. "The build always fails." | shown as a rule | not shown |
| 7. "Never deploy" + newline + "to production without asking me." | split into two lines | one rule |
| 8. SessionStart with a 13 MB log | 0.76 s, ~474 tokens (no core) | 0.16 s, ~375 tokens (core included) |

Full suite at 1ac4b85 in a full checkout (README visible): `699 passed` (tests/ + bench/tests).
`shasum -a 256 -c SKILL-LOCK.sha256`: 10/10 OK. `claude plugin validate .`: "Validation passed".

Not verified by the lead's own repro (helper and skeptic tests only): lock checks after the tests (finding 1, second
half), accept-base behind check (finding 5), concurrent appends, the rule picker on new phrasings. The skeptic
measurement of the round-3 picker on 30 rules and 30 non-rules it wrote itself is in that workflow's report
(not saved to the repo).
