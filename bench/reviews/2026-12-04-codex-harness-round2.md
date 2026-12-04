# Codex (GPT-6.2-Astra) harness review, Dec 4 2026, read-only, on frozen bench-v04 at 18f951b (harness code = dfdbe32)

Brief: harness claims of rounds 2+3. Codex's report as written, then Claude's reproduction of each finding.

**Verified at `dfdbe32`. Claims 2, 5 and 6 hold. Claims 1, 3, 4 and 7 partly hold.** A fake service failure was graded wrong, a canceled worker was counted, and missing usage was reported as an exact token total.

I read the earlier review from the sibling worktree. The scoped code and tests match the pinned commit. I ran Python fake agents in `/tmp` with temporary files simulated in memory because this sandbox has no writable directory.

### Seven claims, in order

The one-line reproductions below use this Python setup from the repo root, with `PYTHONPATH=bench:bench/tests python3 -Bi`.

```python
import json, tempfile, run as r, recount as q, summarize as s, test_harness_round2 as t
from pathlib import Path
A=t.CLAUDE; D=lambda:Path(tempfile.mkdtemp()); J=lambda **k:json.dumps(k,ensure_ascii=False)
C=lambda x,e="",rc=0,cap=False:r.classify_session(x,e,rc,A,cap)[0]
U=dict(input_tokens=2,output_tokens=3); Z=t._stream(U,U); N=lambda x:r.count_stream(x,A)
```

| Claim | Verified result | One-line reproduction → observed output |
|---|---|---|
| 1. Arm and version checks | **Partly · High**, `bench/run.py:895`. Missing plugin, absent log growth and changed version each produced `infra=True, correct=None`. A control with no plugin inventory and the wrong model passed. Log growth alone cannot identify the writer. | `r.check_session(J(type="system",subtype="init",claude_code_version="1",model="wrong"),"without",A,None,Path("/tmp"),0,"1")[1]` → `[]` problems |
| 2. Session persistence | **Holds**, `bench/agents.json:17`. All three commands include the flag. | `["--no-session-persistence" in r.agent_cmd(A,a,"P",None) for a in s.ARMS]` → `[True, True, True]` |
| 3. Infrastructure classification | **Partly · High**, `bench/run.py:112`. The named 529, timeout and 401 examples classified correctly. A plain-text limit at exit 0 stopped the scheduler with exit **3**. A terminal timeout in the result’s `errors` list was graded wrong. | `C(J(type="result",is_error=True,errors=["Request timed out"]),"",1)` → `None`; fake run → `infra=False, correct=False` |
| 4. Unknown tokens | **Partly · High**, `bench/run.py:529`. Null output produced `tokens_incomplete=True`, recount exit **1**. Omitting both Claude cache fields produced two zeroes, `tokens_incomplete=False`, recount exit **0**. | `print(N(Z)["tokens"],N(Z)["tokens_incomplete"])` → input `2`, cache `0, 0`, output `3`, `False` |
| 5. CLI version | **Holds for Claude**, `bench/run.py:371` and `:1189`. Changing only the fake version changed the experiment ID. Each simulated result recorded its version. | `t.test_cli_version_is_part_of_the_experiment_id(D())` → passed; fake result → `cli_version="1.2.3"` |
| 6. Reminder delivery | **Holds for command construction**, `bench/run.py:484`. Only the reminder command received the flag and exact line. Model receipt was unverified at this commit. | `r.agent_cmd(A,"reminder","P",None)[-2:]==["--append-system-prompt",r.REMINDER.strip()]` → `True` |
| 7. Plugin re-hash | **Partly · High**, `bench/run.py:244` and `:1118`. Editing the manifest stopped session two. Adding an agent file passed both sessions. Service and limit exits skip the re-hash. | `p=t.make_skill(D()); h=r.plugin_sha256(p); (p/"agents").mkdir(); (p/"agents/new.md").write_text("extra"); print(h==r.plugin_sha256(p))` → `True` |

### Additional findings, ranked

1. **High · Verified — Cancellation can save a wrong answer.** At `bench/run.py:1082`, a worker killed between polls misses the scheduler’s stop flag. I triggered `_stop_all()` during the wait and observed `(exit, correct, infra_error, tokens_incomplete) = (-9, False, False, False)`. Classifier repro: `C(J(type="result",is_error=False),"",-9)` → `None`.

2. **High · Verified — Answer text can stop the batch.** At `bench/run.py:119`, `splitlines()` splits valid JSON at a Unicode line separator inside the answer. `C(J(type="result",result="I checked\u2028quota logic"))` → `limit` at exit **0**. Conversely, a recovered retry can erase a genuine timeout loss at `bench/run.py:160`. `C(J(type="assistant",message={"content":"resumed"}),"529 retry",None,True)` → `service`.

3. **High · Verified — A helper can disappear from accounting.** `bench/run.py:593` skips an entire null usage object. `h=J(type="assistant",parent_tool_use_id="p",message={"id":"h","usage":None}); z=N(h+"\n"+Z); print(z["tokens_incomplete"],z["helpers_output_lower_bound"])` → `False False`.

4. **High · Verified — Recount can halve an exact total under the same experiment ID.** `bench/recount.py:99` accepts a different parser for the same tool. `raw=Z+Z.replace("m1","m2"); print([(sum(x["tokens"].values()),x["tokens_incomplete"],x["experiment_id"]) for a in (A,{}) for x in [q.recount_record({"experiment_id":"same"},raw,a)]])` → `[(10, False, 'same'), (5, False, 'same')]`.

5. **Medium · Verified — A requested task can disappear from a resolved claim.** `bench/summarize.py:362`. `b=[dict(task="17",arm=a,rep=1,correct=True,tokens=U) for a in s.ARMS]; g=s.claim_ratios(b,tasks=["17","18"],n_boot=1); print(g["tasks"],g["blocks_dropped"],g["ratios"]["without"]["status"])` → `['17'] [] resolved`.

**Verified tests.** The requested pytest command stopped before collection. Its last line was:

```text
FileNotFoundError: [Errno 2] No usable temporary directory found in ['/var/folders/m2/h91_vq1j07b45p_x0b2k93h40000gn/T/', '/tmp', '/var/tmp', '/usr/tmp', '/Users/jaydenling/Documents/Claude/Projects/sl-bench-frozen']
```

The focused file-free run ended `14 passed, 39 deselected in 0.09s`.

2026-12-04 10:43 — Codex: Reviewed the pinned harness and reproduced grading, cancellation and token-accounting failures. No files changed.

Verdict: ready for a pilot run: no, because canceled and failed runs can count as wrong answers, and incomplete token totals can count as exact.

## Claude's reproduction (Dec 4 2026, 10:50 AM, on bench-v04 at 5f716d4, which includes harness round 4 / eabb9f3)
Script: each line run against the current code with fake inputs only (no real agent).
| # | Finding | Reproduced? | Note | Fixed in |
|---|---|---|---|---|
| C1 | control arm passes when init has no `plugins` list; model not checked | YES (`[]` problems) | real streams list plugins; an absent list should fail the check | fixed in 646e8f4 (`run.py` check_session: no plugins list or init model != command model = arm error, every arm) |
| C3 | "Request timed out" only in a result's `errors` list is graded wrong | YES (`None`) | `errors` not seen in our success results; field from SDK error results, UNVERIFIED in our streams | fixed in 646e8f4 (`run.py` _error_texts reads a result's `errors[]`) |
| C4 | Claude usage missing both cache fields = exact count | YES (`incomplete False`) | by design in round 2; for claude (which always reports them) it should be incomplete | fixed in 646e8f4 (`run.py` count_stream requires all 4 fields; plain agents unchanged) |
| C7 | a new folder (e.g. `agents/`) added to the plugin copy is not hashed | YES (hash unchanged) | Claude Code loads agents/commands from a plugin folder, so this matters | fixed in 646e8f4 (`run.py` copy_sha256 hashes every entry in the copy, symlinks included) |
| F1 | killed session counted wrong | PARTLY: a scheduler stop saves nothing (RunnerStopped, checked); but a session killed by an outside signal (exit -9) is graded wrong (`correct False, infra False`) | narrower than Codex said | fixed in 646e8f4 (`run.py` classify_session: negative exit, not our cap = infra; STOP re-checked after each session) |
| F2a | U+2028 inside a JSON answer splits the line; answer text read as a usage limit | YES (`limit` at exit 0) | not seen in our smoke streams (0 hits); possible because JSON.stringify leaves U+2028 raw | fixed in 646e8f4 (`run.py` _lines and `measure_after_answer.py` split on "\n" only) |
| F2b | recovered-then-timed-out run marked service | NO on current code (`None`) | fixed by harness round 4 (eabb9f3) | already fixed (eabb9f3); no change |
| F3 | helper message with `usage: null` silently dropped | YES (`incomplete False`) | | fixed in 646e8f4 (`run.py` count_stream reports helper lines without usage) |
| F4 | recount with a different parser config gives a different total under the same experiment id | YES (10 vs 5) | recount should refuse when the agents config hash differs from the result's | fixed in 646e8f4 (`recount.py` refuses, exit 2, when agents config hash or cmd differs) |
| F5 | claim resolves with a requested task missing | YES (`['17'] resolved`) | checked `summarize.claim_ratios`; `bench/claim.py` (round 4) not checked | fixed in 646e8f4 (`claim.py` missing_tasks per scope; blocks "fewer tokens") |
Pytest in Codex's sandbox could not start (no writable temp folder); not a code problem. On the Mac the suite passes (round 4 note: 999 tests).
Skill (v0.4.1) review: not done; ChatGPT limit hit again at 10:47 AM (resets 3:34 PM).
Round 5 (Dec 4 2026, 646e8f4): tests in `bench/tests/test_harness_round5.py` and `bench/tests/test_claim.py`; full suite `python3 -m pytest -q tests bench/tests` 1079 passed. — Claude
