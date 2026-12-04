# v0.4.1 fix round: helper reports (saved 2026-12-03 before the Mac closed)

Status: fixers A/B/C and the bump helper FINISHED. The three skeptic verifiers were STOPPED before they reported (re-run them).
These are the helpers' own reports: NOT yet checked by the lead. A report is not proof.


## v2:12035b600

All the skill-text tasks are done. The suite now ends **1 failed, 302 passed**. The one failure is `test_readme_says_capture_is_automatic_only_in_claude_code`. It reads README.md, which is hidden from this worktree, and it failed the same way before I started. I did not touch it.

**1. YAML frontmatter**
- Tests: `test_skill_frontmatter_is_valid_yaml` and `test_pyproject_has_a_test_extra_with_pyyaml`.
  - The YAML test uses `yaml.safe_load` and fails with a clear message if PyYAML is missing. It checks that the frontmatter is a mapping, `name == "anti-sabotage"`, the description is a string of at most 1024 chars, and every key is in a known set.
  - The old `test_skill_frontmatter_and_length` became `test_skill_length`. It assumed the description was unquoted.
  - `test_the_push_rule_is_in_the_always_loaded_text` now reads the description through the YAML parser.
- Failures before the fix:
  - `yaml.scanner.ScannerError: mapping values are not allowed here ... line 2, column 578` ("...stays unused: re-read")
  - `KeyError: 'optional-dependencies'`
- Fix: `skills/anti-sabotage/SKILL.md` frontmatter now has a double-quoted description. `pyproject.toml` gets `[project.optional-dependencies] test = ["pytest", "pyyaml"]`.

**2. core.md**
- Test: `test_core_md_is_the_tiny_always_on_core`. It checks the file exists, is at most 70 words, starts with "anti-sabotage (tiny core):", and contains the three points.
- Failure before: `AssertionError: skills/anti-sabotage/core.md is missing`
- Fix: new file `skills/anti-sabotage/core.md`, 62 words, same three points as the SKILL.md core.

**3 and 6. Honest wording (SKILL.md, references, templates)**
- Tests: `test_capture_is_said_to_be_automatic_only_in_claude_code`, `test_reviewer_re_review_is_disclosed`, `test_no_words_that_claim_intent`, `test_no_claims_of_proven_savings_or_test_results`.
- Failures before:
  - `AssertionError: SKILL.md assert ('Codex' in ...)`
  - `assert 'each review is another model call' in '# On-demand checks ...'`
  - `templates/reviewer-brief.md contains 'on purpose'`
  - The no-claims test only failed because core.md was missing (FileNotFoundError). Its phrase list would not have caught the "catch them" line I removed, so that edit is not guarded by a test.
- Fix in SKILL.md:
  - Rule 1 no longer says rules "are shown at session start".
  - A new "Where the standing rules come from" section says Claude Code hooks save messages and show capped rule-like sentences, and that the pattern can miss a rule (then use `check rules add`). In Codex or Cursor nothing is captured automatically.
- Fix in `references/on-demand.md`:
  - Same capture wording in the intro, the `rules` table row and "What this does not do".
  - "most often ... catch them" became "for example ... look for those".
  - The re-review disclosure ("each review is another model call") is in rule 8 and the Reviewer section.
  - Sprint mode no longer says "at most one" reviewer.
  - "deliberate cut" became "intended cut". "cheat sheet" became "short command list".
- Fix in `references/when-to-check.md`: the same capture, re-review, "cheat sheet" and "on purpose" fixes.
- Fix in `templates/reviewer-brief.md`: dropped "on purpose" and added the re-review disclosure.
- No test results are mentioned in any skill text.

**4. AGENTS.md (199 words)**
- Tests: `test_agents_md_reads_only_the_saved_rules_at_session_start` (replaces the old requests.md test), `test_agents_md_keeps_small_jobs_out_of_setup`, and the existing `test_agents_md_word_budget`.
- Failures before:
  - `assert 'At session start, read only the saved rules' in ...`
  - `assert 'Small jobs run no setup' in ...`
  - Mid-edit, the word budget failed with `assert 228 <= 200`.
- Fix:
  - At session start the agent runs `check rules`, or reads `.anti-sabotage/rules.md` and the tail of requests.md, not the whole log.
  - "Nothing is captured automatically here (only in Claude Code)".
  - Setup happens only when the user asks, or before a merge, push, submit or publish on long work.
  - `check` now points at the skill folder, so `rules add` works without setup.

**5. SKILL.md body (286 words)**
- Test: `test_heavy_checks_are_on_demand_and_the_skill_points_there` (added the no-startup check).
- Failure before: `'start of long' is contained here`
- Fix: references are read only before a merge, shared push, submit or publish, or when the user asks.
- To fit the word budgets, rule 2 is now shorter ("use `check run -- <test command>`"). I also dropped "(trial)" from rule 3 in both SKILL.md and AGENTS.md, which must match.

**7. evals/triggers.json:** still valid JSON. No entry became wrong, so it is unchanged.

**8. Budget and banned-word tests:** in place. The banned words "on purpose", "deliberately", "lazy" and "cheat" are checked in SKILL.md, core.md, AGENTS.md, references/* and templates/*.

**Not fixed, outside my area:**
- **Hook not wired:** the SessionStart hook in `skills/anti-sabotage/scripts/anti_sabotage_hook.py` does not print core.md yet. That is a .py change.
- **"on purpose" in the scripts:** `scripts/anti_sabotage.py` still has "on purpose" in help and messages (lines 631, 998, 1075, 1288, 1302, 1320, 1629). That file is not mine.
- **Stale hashes:** `SKILL-LOCK.sha256` now holds out-of-date hashes for AGENTS.md, SKILL.md, both references and reviewer-brief.md, and does not list core.md.
- **Changelog:** docs/CHANGELOG.md needs these changes recorded. Another helper owns it.
- **Design consequence:** setup now runs at the first gate or when the user asks, not at the start of long work. So "Freeze the target" locks at setup, and drift before setup is not tracked.
- **Earlier suite failures:** an earlier run showed 7 failures, including 2 in `tests/test_v041_checker.py::test_done_sees_a_locked_file_*`. That file belongs to another helper. They passed on the re-run, so they look like that helper's work was mid-edit.

Files changed:
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/SKILL.md
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/core.md (new)
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/AGENTS.md
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/references/on-demand.md
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/references/when-to-check.md
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/templates/reviewer-brief.md
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/tests/test_skill_text.py
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/pyproject.toml

Nothing is committed.


## v2:dd0cfa429

All six review findings are fixed. Final suite: **302 passed, 1 failed**. The one failure is `tests/test_skill_text.py::test_readme_says_capture_is_automatic_only_in_claude_code`. It was already failing before I started, and it fails because README.md is hidden from this worktree. That is not my file, so I left it.

New tests are in `/Users/jaydenling/Documents/Claude/Projects/straight-line-v041/tests/test_v041_checker.py`. All code changes are in `/Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/scripts/anti_sabotage.py`. Nothing was committed.

**1. `done` ran the tests from the wrong folder**
- Tests: `test_done_runs_the_test_command_from_the_folder_it_was_set_up_in`, `test_done_says_plainly_when_the_test_folder_was_not_recorded`, `test_done_could_not_check_when_the_test_folder_is_gone`
- Failure before the fix: `KeyError: 'test_cwd'`. The other two failed at their asserts; the output showed no note and no "could not check".
- Changes:
  - `_cmd_init` now saves `test_cwd`: the folder `init --run` was run from, relative to the repo root.
  - New `_test_folder` helper. `_cmd_done` runs the test command from that folder.
  - Old state files with no folder saved: `done` prints a NOTE saying the folder was not recorded and the tests ran from the project root. It also lists this as a reason a reviewer is needed.
  - Saved folder no longer exists: "could not check", exit 2.
  - Saved runs are now keyed by command and folder, so a Done-when box with the same command text is not ticked from a run in another folder.
  - `run` never re-runs saved commands, so it needed no change.

**2. Locked files were checked before the runs**
- Tests: `test_done_sees_a_locked_file_the_test_command_rewrote`, `test_done_sees_a_locked_file_a_done_when_command_rewrote`
- Failure before the fix: `AssertionError` on `returncode == 1`; `done` exited 0 and printed "All checks pass" after the run rewrote `fixture.txt`.
- Change in `_cmd_done`: the new order is 1 Base, 2 Tests, 3 Done when, 4 Locked files (checked after the runs), 5 Open.

**3. Zero tests could pass**
- Tests: `test_count_tests_v041` (15 cases) and `test_a_first_run_where_no_test_ran_fails` (3 cases).
- Failures before the fix:
  - Jest "7 skipped, 7 total": `assert 7 == 0`
  - Go `[no test files]`: `assert None == 0`
  - pytest "1 xpassed": `assert 0 == 1`
  - mocha "0 passing": `assert None == 0`
  - first `run` with all tests skipped: exit 0
- Changes in `count_tests`:
  - Jest and Vitest now count only passed plus failed, not the total.
  - xpassed counts as run, and so does unittest's "unexpected successes", which is the same thing.
  - Mocha summaries are now read (passing plus failing).
  - Go "[no test files]" and "[no tests to run]" give 0, so `run` fails with "0 tests ran".
  - unittest "Ran 0 tests", pytest "no tests ran" and cargo "0 passed" already gave 0; tests now cover them.
- Existing test changed: two cases in `tests/test_run.py::test_count_tests`.
  - `1 passed, 1 xpassed` now expects 2 (was 1).
  - `Ran 3 ... unexpected successes=1` now expects 3 (was 2).
  - Both encoded the "a test ran but counted as not run" bug the review named.

**4. A failed `git status` looked like "no changes"**
- Tests: `test_uncommitted_raises_when_git_status_fails`, `test_git_check_is_could_not_check_when_git_status_fails`, `test_compare_is_could_not_check_when_git_status_fails`
- Failures before the fix: `DID NOT RAISE SetupError`; `git --no-fetch` printed only its usual NOTE lines (no "could not check"); `compare` ran and exited 0.
- Changes:
  - `_uncommitted` now raises a "could not check uncommitted changes" error when `git status` fails.
  - In `git_state`, a second copy of the repo that cannot be read gets a NOTE saying it could not be checked.
  - `run_command` marks the commit `+unchecked` instead of treating it as clean.

**5. `compare` passed when every version failed**
- Tests: `test_compare_every_version_failing_the_same_way_is_could_not_compare`, `test_compare_every_version_failing_differently_is_still_could_not_compare`
- Failure before the fix: `old ... exit=1 / new ... exit=1 / Same output on every version.` with exit 0, then exit 1 for the second test.
- Change in `_cmd_compare`: if every version exits non-zero, it prints any differences, then says "could not compare: every version failed (exit ...), so none of them was tested", exit 2.

**6. `accept-base` hid that the branch was behind**
- Test: `test_accept_base_does_not_hide_an_unintegrated_upstream_change`
- Failure before the fix: `accept-base` printed only "Recorded origin/main at ... as the base", and the next `git` said "No race found" while the branch was still behind.
- Changes:
  - `accept_base` stores `"accepted": true` with the base.
  - `git_state` and `_git_lines` report `BEHIND` as a problem until the branch contains that commit (merge or rebase). `_cmd_git` and `_cmd_done` save it as an alert.
  - `_cmd_accept_base` now says that accepting does not integrate the change.
- Existing test changed: `tests/test_git_state.py::test_accept_base_is_the_way_to_clear_moved`. It expected exit 0 after `accept-base` with the upstream commit not merged; that was the false all-clear. It now expects exit 1 with BEHIND and no MOVED, then exit 0 after `git merge origin/main`.

**Not fixed**
- **Done-when commands still run from the project root.** A `--done-when` given to `init` from a sub-folder has the same wrong-folder problem as finding 1. I left it because Done-when boxes are also written by hand in LEDGER.md, so the checker cannot tell which folder each was meant for. This needs a design decision.
- **`BEHIND` only fires after `accept-base`.** If `init` records a base that the branch already lacks, nothing reports it. I kept to the reviewer's scope, because flagging it would make `git` and `done` fail right after `init` for anyone on an older feature branch.
- **Docs (not my files).** `references/when-to-check.md` and `references/on-demand.md` don't mention `BEHIND`, the new order of `done`'s steps, or the `test_cwd` field. Whoever owns the docs should update them.
- **Misleading message on a corrupt git index.** `git` *with* fetch says "could not reach the remote", because `git fetch` itself fails. The exit code is already correct (2); only the wording is wrong. I did not change it.


## v2:320bc85d3

The hook fixes for all 8 review items are in the working tree and tested. Nothing was committed. Full suite (`python3 -m pytest -q tests`): **1 failed, 378 passed**. The one failure is `test_skill_text.py::test_readme_says_capture_is_automatic_only_in_claude_code`. It fails only because README.md is hidden in this worktree. It is not in my files.

## Results by item
Each entry lists the tests, the failure seen before the fix, and the change.

**1. Privacy: exclusion first**
- Tests:
  - `test_message_is_not_written_when_the_git_exclude_cannot_be_installed`
  - `test_message_is_not_written_when_the_log_is_tracked_by_git`
  - `test_rules_add_refuses_when_rules_file_is_tracked`
  - `test_log_in_a_subfolder_project_is_kept_out_of_git`
- Before:
  - The first two failed with a bare `AssertionError` (the message was written).
  - The rules test failed with `AssertionError: Added: Never push to main.`
  - The subfolder test failed with `assert '?? pkg/.anti...e/requests.md' == ''`. This was a bug I also found: the exclude line only matched at the repo root.
- Fix, in `anti_sabotage_hook.py`:
  - New `_ensure_git_ignores` adds the exclude lines (anchored at the subfolder, by appending, never rewriting), then confirms with `git check-ignore`. A tracked file is reported with the exact `git rm --cached ...` command.
  - `capture` and `_append_rules_line` call it under the lock before any write.
  - If git cannot run, or the check fails, the hook does not write and says "could not check". It never passes silently.
  - In `anti_sabotage.py`, only `_cmd_rules` changed: its body moved to `_cmd_rules_change`. Save and read problems now raise SetupError (exit 2) instead of printing "Added" or "No standing rules".

**2. Two sessions at once**
- Tests: `test_two_sessions_appending_at_once_lose_and_mix_nothing[native|lockfile]` and `test_concurrent_exclude_updates_keep_every_line`.
- Before: `AssertionError: <b-000>bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb` (two entries mixed together).
- Fix: `_lock` uses `fcntl.flock` on the folder on POSIX. Elsewhere it uses an atomic `requests.md.lock` file, broken after 15s if stale. Each entry goes out as one write under the lock (`_open_append`, `_write_all`).
- The exclude test already passed before the fix. It only guards against regressions.

**3. Symbolic links**
- Tests:
  - `test_linked_state_folder_is_refused`
  - `test_linked_log_file_is_refused_for_writing_and_reading`
  - `test_state_folder_and_log_are_private` (skipped on Windows)
- Before: the link tests failed with a bare `AssertionError`. The mode test failed with `assert 493 == 448`.
- Fix:
  - `_state_folder` and `_state_file` refuse a link, a non-folder, a hard-linked file, or a path that resolves outside the project. Reading refuses these too.
  - Files are opened with `O_NOFOLLOW`. The folder is created as 700 and files as 600; older logs are tightened to 600.

**4. Rule picker**
- Tests: `test_standing_rule_phrasings_are_shown[...]` (28 cases), `test_statements_of_fact_and_tool_output_are_not_shown[...]` (17 cases), `test_a_rule_wrapped_over_two_lines_is_kept_whole`, `test_a_blank_line_or_a_bullet_still_ends_a_sentence`, `test_quoted_material_is_not_the_users_rule`, `test_a_short_quote_inside_the_users_own_rule_stays`, `test_error_block_lines_are_not_rules`.
- Before: "Use metric units throughout." was missed, "The build always fails." was shown, `['Never deploy'] == ['Never deplo...on a Friday.']`, and quoted lines were shown.
- Fix, as general rules rather than per-string patches:
  - `_STRONG`: obligation words that make a sentence a rule wherever they stand ("must", "make sure", "stick to", "throughout"-style scope words, and similar).
  - `_WEAK` + `_is_fact`: "always / never / don't" count as a rule only when the speaker or listener is the subject. A third-person thing as subject (closed word list, or a finite verb such as "times" or "returns", or a plural noun subject) means a fact. Any obligation word keeps it a rule.
  - Questions with rule words are still shown, as approved.
  - `_segments` joins hard-wrapped lines and skips `>` lines, ``` and ~~~ fences, code lines, and tool output to the end of its paragraph. `_drop_long_quotes` removes quoted text of 10+ words or more than one sentence.

**5. Cuts**
- Tests: `test_a_long_message_keeps_head_and_tail_with_a_marker` and `test_a_long_rule_is_shown_with_head_tail_and_a_pointer`.
- Before: both failed with `assert ('Never delete the data folder.' in ...` and `assert ('Never really' in ...` (the tail was lost).
- Fix: `_cap_message` keeps the head and tail with `[... N characters cut ...]`. `_cut_middle` and `_rule_line` cut displayed rules the same way, with `characters cut; full text in .anti-sabotage/requests.md or rules.md`.

**6. Bounded startup work**
- Tests:
  - `test_session_start_reads_only_the_tail_of_a_big_log`
  - `test_a_tail_read_keeps_drops_in_order`
  - `test_hook_input_is_read_with_a_size_bound`
  - `test_too_big_input_is_not_saved_and_says_so`
  - `test_printed_block_stays_within_about_400_tokens_core_included`
  - `test_non_ascii_rules_are_also_capped_in_tokens`
  - `test_session_start_says_when_it_cannot_read_the_rules`
  - `test_capture_failure_warns_on_stderr_and_exits_0`
- Before: `AttributeError ... no attribute 'CORE'` / `'TAIL_BYTES'` / `'MAX_INPUT_BYTES'`, `AssertionError: [-1]` (stdin read with no size), `AssertionError: 1114` (tokens), and `assert False` (missing warning lines).
- The memory assertion of the tail test was never seen failing on its own; the test stopped earlier at the missing `CORE`.
- Fix:
  - Session start reads only the last 256 KB of the log (`_read_log`). Stdin is read up to 4 MB (`_payload`).
  - The block is capped at 400 tokens (`est_tokens`, `capped`, `session_text`), core included.
  - `main` and `_main` print one short warning line, on stdout at session start or stderr on capture, and always exit 0.
- **Changed log format:** headers now read `## <time> UTC #<n>`. The number lets a tail read still order the "after log entry N" lines in rules.md. Logs from v0.4.0 have no numbers; they are counted once, in blocks with bounded memory, and only when rules.md has entries.
- **Token estimate:** ceil(ASCII chars / 3.5), plus 1 token per non-ASCII character. This is stricter than the plain formula in the brief, because Chinese/Japanese text would otherwise blow past 400 tokens.

**7. Core text first**
- Tests: `test_core_is_printed_first_then_rules`, `test_core_alone_when_there_are_no_rules`, `test_missing_core_prints_only_the_rules`, `test_core_path_is_next_to_the_scripts_folder`.
- Before: `assert False`, `assert '' == 'anti-sabotag... rules below.'`, and `AttributeError: ... no attribute 'CORE'`.
- Fix: `CORE = Path(__file__).resolve().parents[1] / "core.md"`; `_core_text` cuts it with a marker if it is over 200 tokens, and `session_text` prints it first.
- An end-to-end run with the other helper's real core.md came to about 196 tokens.

**8. hooks.json**
- Tests: `test_hooks_json_uses_only_documented_events_and_fields` and `test_a_failing_plugin_hook_still_lets_the_prompt_through`. Both passed before and after; no change was needed.
- I checked the Claude Code hooks docs (code.claude.com/docs/en/hooks): the top-level `description`, the two events, and `type`/`command`/`timeout` are all documented. Only exit 2 blocks a prompt; other failures, timeouts, and a missing `python3` are non-blocking.

**tests/test_hooks.py changes**
- A module fixture now runs a copy of the hook without core.md. The real core now prints first, so the old "prints nothing when no rules" checks no longer hold.
- `test_capture_appends...`: the header count no longer looks for lines ending in `UTC` alone, because of the `#n` suffix.
- `test_bad_input_prints_nothing_and_exits_0` became `test_bad_input_exits_0_and_says_what_was_not_saved`, and `test_unwritable_project_does_not_fail_the_session` now expects the warning. Both old versions required silent failure, which item 6 forbids.

## Not fixed (outside my files)
- `_keep_local` in `anti_sabotage.py` still rewrites `.git/info/exclude` whole without the lock, so it can race with the hook.
- `_cmd_status` calls `hook.standing_rules(root)`, which reads the whole log. Passing `hook.TAIL_BYTES` would bound it.
- The SKILL-LOCK.sha256 hashes for both scripts are now stale.
- Per the docs, stderr on exit 0 seems to go only to the debug log, so the capture warning may not reach the user. I followed the brief (stderr). If the user should see it, the hook would need to print a JSON `systemMessage` on stdout instead.

Files:
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/scripts/anti_sabotage_hook.py
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/skills/anti-sabotage/scripts/anti_sabotage.py (`_cmd_rules` / `_cmd_rules_change` only)
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/tests/test_v041_hook.py
- /Users/jaydenling/Documents/Claude/Projects/straight-line-v041/tests/test_hooks.py


## v2:e9f241838

Steps 2 to 5 are done. The suite is not fully green: one test fails, and I did not fix it because it needs a file you hid from this worktree.

**1. Suite.**
- The first run gave `1 failed, 378 passed`. The failing test is `tests/test_skill_text.py::test_readme_says_capture_is_automatic_only_in_claude_code`.
- Its error is `FileNotFoundError: .../straight-line-v041/README.md`. README.md is hidden in this worktree on purpose, so the test can't read it.
- That test belongs to another helper. I didn't touch it. It should pass in a full checkout.

**2. Version bump 0.4.0 to 0.4.1.**
- `.claude-plugin/plugin.json:3`
- `.codex-plugin/plugin.json:3`
- `skills/anti-sabotage/scripts/anti_sabotage.py:33`, the `__version__` constant.
- `tests/test_portability.py:84` asserts `anti-sabotage 0.4.1`.
- Test first: before the code changed it failed with `assert 'anti-sabotage 0.4.0' == 'anti-sabotage 0.4.1'`. After the bump, `test_portability.py` gave `14 passed`.
- `marketplace.json` has no version field, so I left it alone.
- I left every remaining "0.4.0" in place. They are history: `anti_sabotage.py:1444-1445` says "state from 0.4.0 or older", the hook docstring says "logs from v0.4.0", one test comment says "0.4.0 or older", and the old changelog entry.
- `pyproject.toml` says 0.1.0 and is not tied to the release. I left it.

**3. `docs/CHANGELOG.md`.**
- The new 0.4.1 entry is at the top, in these groups:
  - done gate
  - no false all-clear
  - prompt-log privacy
  - rule picker
  - startup cost
  - core printed at session start
  - text and YAML header
- I wrote it from the diff and the test names. It says nothing is measured and makes no claim about saving tokens or catching mistakes.
- In the 0.4.0 entry the only wording change is the heading. "rules kept by machine" is now "rules saved by hooks (Claude Code)".
- The rest of the 0.4.0 text is unchanged. It still says "Any error: prints nothing", and the 0.4.1 entry says that changed.

**4. `SKILL-LOCK.sha256`.**
- It is plain `sha256sum` format (hash, two spaces, path) over 9 files plus `hooks/hooks.json`. No script or test generates it. The old lock lines show the same list in the same order.
- I regenerated it with `shasum -a 256` over the same files in the same order, adding `skills/anti-sabotage/core.md` after `SKILL.md`. The lock now has 10 lines.
- I checked it with `shasum -a 256 -c`: all 10 files are present and show OK.
- If anyone edits those files after this, the lock needs regenerating again.

**5. `claude plugin validate .`**
- It ended with `✔ Validation passed`, and the output shows the 2 hooks and the 1 skill.
- It also printed a directory-submission problem: `README.md: README missing (README_MISSING)`. That is only because README.md is hidden in this worktree.
- It printed one warning: `.claude-plugin/plugin.json icon: No icon (ICON_MISSING)`.
- It says these directory checks "do not change the result", and that `--profile directory` would make them fail. I did not run that profile.

**6. Final suite line.** `1 failed, 378 passed in 128.47s (0:02:08)`. The one failure is the README test above.

Nothing was committed.
