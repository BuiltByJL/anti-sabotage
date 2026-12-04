# Idea: a plain-English "never list" (from Jayden, Dec 3, 2026; passed on by another session)

Status: IDEA ONLY. Not in v0.4.x. Weigh after the v0.4.1 counted test. Not approval for any public step.

**What:** the user writes 10-15 things that must never happen ("user A sees user B's data", "an API key ends up in
the frontend", "a payment goes through without the webhook check"). A fresh session either proves each is impossible,
citing exact files, or turns it into a test the user can run and watch fail when they break the feature on purpose.

**Why:** non-coders can't review code, so they audit behaviour. Reported as top advice in a 318-comment r/ClaudeCode
thread ("Non-dev here, about 1.8M lines of Claude Code output later. How do you audit code you can't read?").
UNVERIFIED by this session: the thread, its comment count, and "no existing skill does this" (a Dec 3 GitHub/web
search found none; closest are spec tools such as Addy Osmani's /spec and Pimzino/claude-code-spec-workflow).

**Fit:** close to the skill's Constraints + locked tests + fresh check before done. A never-list item = a standing
rule (already captured by the v0.4 hooks) turned into a locked, runnable test.

**Lead session's view (Dec 3):** good second demo and a real user need, but it is a different job from the skill's
goal (fewest tokens to a correct result). The council's lesson was "one measured thing beats ten unmeasured things",
so: do not add it before the v0.4.1 test result. If v0.4.1 wins or ties, prototype it as an on-demand command
(`check never "<sentence>"` -> generates a test) or a separate small skill, with its own blind test.

**Also:** the GitHub account JLFinance25 was renamed to BuiltByJL; the repo will be github.com/BuiltByJL/anti-sabotage.
This checkout's origin still says JLFinance25/straight-line (works via redirect); update it at the repo rename (step 7).
