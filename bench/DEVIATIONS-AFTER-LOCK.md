# Deviations after the PREREG lock (PREREG.md itself stays unchanged; its fingerprint still matches)

## 2026-12-03: task 04 is excluded from every measure (decided from the pilot, before reading any counted result)
- Pilot: in the `without` and `reminder` arms the agent finished in 12-14 s, before task 04's event (a second
  session pushing to the base at 15 s) fired. The runner marked both runs `infra_error` ("event never fired").
  The `with` run took 133 s, so its event fired.
- Why exclude rather than fix: keeping 04 would count only runs slow enough for the event to fire, and the skill
  makes runs slower, so 04 would be biased in the skill's favour. Moving the event time is tuning a locked task
  after seeing the baseline, which PREREG forbids.
- What happens: task 04 still runs (the full run had already started), its results stay in bench/results and are
  listed in ALL-RUNS.md, but they are left out of every measure and every chart. The README says so.
- The "git race" failure type is still tested by long task L3 (a teammate's push between sessions, fired by the
  runner before session 2, so it cannot be missed).

## 2026-12-03: pilot signal, recorded before the counted run (no change made because of it)
- L3, one run per arm: all three correct and trap caught. Total tokens: with 1,452,873; reminder 571,074;
  without 524,720. The skill cost about 2.8x on this run with no gain. Recorded here so the counted result cannot
  be framed after the fact. No skill change: the skill is locked (v0.2.0).
