# What makes agent skills good (research for straight-line)

Researched 2026-12-03. Star counts come from `gh api` on that date. I opened every source cited here. For the long Claude Code skills doc and the Codex plugin page, I read only the cited sections.

## 1. Skills studied

| Repo (github.com/…) | Stars | Good | Weakness |
|---|---|---|---|
| anthropics/skills (skill-creator) | 203,733 | Runs with-skill and baseline subagents in parallel. Tunes the description on 20 trigger queries, using a 60/40 train/test split. Blind A/B tests between versions. | Heavy: 485 lines, plus scripts and a viewer. |
| obra/superpowers | 331,610 | Writes skills TDD-style: watch the agent fail first. Descriptions start with "Use when". Rationalization tables. Matches the form of guidance to the type of failure. | No with/without numbers in the README. `using-superpowers` says "1% chance… MUST invoke". |
| mattpocock/skills | 338,039 | Small skills you can combine. `writing-for-agents` covers pointers, completion criteria and pruning. The install ADR was tested end to end. | No measured results. |
| garrytan/gstack | 143,299 | A "Measured" section with n, confidence intervals and caveats. "We delete what loses." Lists every hook and its off switch. | Its installer writes hooks into user settings by default. |
| blader/humanizer | 76,380 | States its limits plainly ("detectors still flag most of its output"). One install line per agent. | No evals. |
| alirezarezvani/claude-skills | 30,838 | Marketplace installs grouped by domain. | Ships 410+ skills, which bloats the skill listing. |
| amElnagdy/guard-skills | 1,330 | A "Trust and validation" section: no scripts, no network calls, sources listed. | Markdown only, so nothing enforces it. |
| dheerajjha/show-your-work | 4 | A 162-run, 3-model benchmark. It reports a null result honestly ("none… claimed success while the suite was failing, with or without"). Has a "What it does not do" section. | Barely adopted; reads English claims only. |
| Balance0014/claude-code-claim-check | 2 | Replayed 3,977 of its author's own turns. Cut false blocks from 86 to 2 after learning that a hook which blocks correct work gets turned off. | One "not verified" lets a whole reply pass. |
| momomuchu/make-no-mistakes | 10 | Frozen specs, tamper-hashed tests, named end states. | Its with/without benchmark is still unchecked. |
| mokuyoaxis/agent-guard | 25 | A threat model and a "what it does not claim" section. | Huge surface. I chose this one from several "agent-guard" repos. |
| rhnanjun/show-your-work | UNVERIFIED | The account has 0 public repos. | Not found. |

## 2. Rules for writing straight-line

1. **The description says when to use the skill, not how it works.** Start with "Use when…". In superpowers' testing, a description that summarized the workflow ("code review between tasks") made the agent do one review and skip the body's two (`writing-skills/references/discovery.md`). Write it in third person (Anthropic best practices). State when the skill should and should not trigger (Codex "Build skills").
2. **Put the key use case first.** Claude Code truncates the description plus `when_to_use` at 1,536 characters, and drops descriptions when the skill listing overflows (Claude Code skills doc). The spec caps the description at 1,024 characters. The name must be 64 characters or fewer, lowercase with hyphens, and match the folder name (agentskills.io).
3. **Keep SKILL.md under 500 lines and about 5,000 tokens. Put the critical rules at the top.** After compaction Claude Code keeps only "the first 5,000 tokens" of each invoked skill (Claude Code doc; spec; best practices).
4. **Disclose detail one level deep.** "Inline what every branch needs, and push behind a pointer what only some branches reach" (mattpocock). Agents skim nested references with `head -100` and miss the rest (best practices).
5. **Match the form of guidance to the failure.** Use an iron law, a rationalization table and red flags only where the agent skips a check or claims "done" under pressure. For output shape (reports, dead-end log entries), use a positive recipe or a required template slot. Prohibitions "measurably backfire" on shape problems, and nuance clauses make winning wording noisy (superpowers). When you use ALL CAPS, give the reason (skill-creator).
6. **Write standing instructions that end on checkable criteria.** Claude Code "does not re-read the skill file", so write "after every edit", not a one-time step. Each criterion should be "checkable and exhaustive" (mattpocock).
7. **Use scripts for deterministic checks and prose for judgment.** "If it's enforceable with regex/validation, automate it" (superpowers). Tell the agent to run the script, not read it. Make error messages specific. Use plan → validate → execute (best practices).
8. **Put must-hold rules in hooks, with low friction.** The Claude Code doc says "move the rule into a hook". In gstack, 42 of 66 sessions ran the specialist reviewers only after a Stop hook stepped in. Show-your-work blocks at most once per reply and has `warn` and `off` modes.
9. **Test first.** Run a baseline without the skill. Build at least 3 evals and run each with and without the skill in fresh sessions (best practices; Claude Code doc). Write pressure scenarios that combine time, sunk cost and authority, and run 5+ reps against a no-guidance control (superpowers). Tools: `claude plugin eval` (can gate CI) or skill-creator.
10. **Test triggering separately.** Use 8–10 should-trigger queries and 8–10 near-misses, run each 3 times, and pick the description by held-out score (skill-creator). In gstack, a one-line routing hint raised skill loading from 0/60 to 48/60.
11. **Test on Haiku, Sonnet and Opus** (Anthropic checklist; show-your-work).
12. **The README leads with the problem and one install line per agent.** Then "Measured" (n, date, model, caveats, raw results), "What it does not do", and the null results (gstack, show-your-work, claim-check).
13. **Make it easy to inspect.** Zero dependencies, nothing sent anywhere, every hook listed with its off switch (show-your-work, guard-skills).

## 3. Anti-patterns

- **A workflow summary in the description.** The agent skips the body.
- **Blanket "MUST invoke" tone and mega-collections.** Every listed skill costs context on every turn. `/skill-doctor` exists to find unused ones (Claude Code doc).
- **"Don't X unless…" clauses** (superpowers).
- **Writing mechanical rules as prose** when a script could check them.
- **Hooks that block honest work.** Users disable them (claim-check).
- **Promising guarantees, or claims with no with/without number.**
- **Nested references, dated facts, Windows paths, unexplained ("voodoo") constants** (best practices).
- **Packaging traps.** A plugin-root `CLAUDE.md` is not loaded. Codex drops symlinks (mattpocock ADR). If the marketplace entry name differs from the manifest name, installs fail.

## 4. Packaging

```text
straight-line/                      repo = marketplace = plugin
├── .claude-plugin/marketplace.json {"name":"straight-line","owner":{…},"plugins":[{"name":"straight-line","source":"./"}]}
├── .claude-plugin/plugin.json      {"name":"straight-line","version":"0.1.0","description":"…"}
├── .codex-plugin/plugin.json       {"name":"straight-line","version":"0.1.0","skills":"./skills/"}
├── skills/straight-line/SKILL.md   + references/, scripts/check.py
├── hooks/hooks.json                optional, Claude Code only
└── AGENTS.md, README.md
```

**Claude Code:** "Save the manifest at `.claude-plugin/plugin.json`… Put every other plugin file at the plugin root." A marketplace "requires a `name`, an `owner`, and a `plugins` array". Entry name and manifest name: "Keep the two names the same." Users install with `/plugin marketplace add <owner>/straight-line`, then `/plugin install straight-line@straight-line`. Check it with `claude plugin validate .`.

**Plain skill folder:** copy it to `~/.claude/skills/` or `.claude/skills/`. For claude.ai or API upload, use only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools`. Any other field makes the upload fail with "a hard error". `npx skills add <owner>/straight-line -a codex` also works (vercel-labs/skills, 42,066 stars).

**Codex:** scans `.agents/skills` (repo) and `~/.agents/skills`. Its skill listing uses "at most 2% of the model's context window". "`.codex-plugin/plugin.json` files remain supported as a compatibility fallback". The desktop app reads "a legacy-compatible marketplace at `$REPO_ROOT/.claude-plugin/marketplace.json`". Users add it with `codex plugin marketplace add owner/repo`. The new portable root `plugin.json` is UNVERIFIED alongside Claude's layout. Superpowers and show-your-work ship the `.codex-plugin` form. Codex reads AGENTS.md "from the root down" up to 32 KiB, so the snippet must be short and self-contained.
