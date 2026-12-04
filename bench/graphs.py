#!/usr/bin/env python3
"""Draw README charts (PNG + SVG) from the bench result JSONs, plus docs/img/CHARTS.md.

  python3 bench/graphs.py bench/results --out docs/img

Reads the top-level *.json files only (same loader as summarize.py). Infra-error runs (grader errors
included) are left out of every measure. If a counted run has no token count, the tokens-per-correct bar
is not drawn and reads "incomplete (N runs without token counts)". One chart per file, for each set that has runs: tokens per correct result, correct
results, traps caught, median seconds. Every chart states n and "pilot-size sample"; y axes start at 0;
only measured numbers are drawn. A set with no runs is skipped.
A tokens bar whose arm has a run with incomplete tokens or helper output undercounted reads "≥ N (lower
bound: ...)". Results of different experiments (experiment_id) are never drawn together: exit 2 with the ids.
Duplicate runs and missing task/arm/rep cells are listed in CHARTS.md and on stderr.
"""
import argparse
import statistics
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import summarize as summ

ORDER = ["without", "reminder", "with"]
# Okabe-Ito colorblind-safe palette.
COLORS = {"without": "#E69F00", "reminder": "#56B4E9", "with": "#0072B2"}
NAMES = {"without": "Without the skill", "reminder": "Reminder only", "with": "With the skill"}
# (key, title, SETS index) - SETS order in summarize.py: 01-08, 09-12, L*, overall.
SET_KEYS = ["built-alongside", "held-out", "long", "overall"]
SET_TITLES = ["Tasks 01-08 (built alongside the skill)", "Tasks 09-12 (held out)",
              "Long-project tasks (L*)", "All tasks"]
CHARTS = [("tokens-per-correct", "Tokens per correct result", "tokens (lower is better)"),
          ("correct", "Correct results", "correct runs"),
          ("traps", "Traps caught", "runs that caught the trap"),
          ("seconds", "Median seconds per run", "seconds (lower is better)")]
NO_CORRECT = "no correct result"


def load(folder):
    return summ.load_results(folder)


def _counted(records, nums):
    return [r for r in records if not summ.is_infra(r) and summ._in_set(r, nums)]


def _n_text(runs_by_arm):
    vals = [runs_by_arm[a] for a in runs_by_arm]
    if len(set(vals)) == 1:
        return f"n = {vals[0]} runs per arm"
    return "n = " + " / ".join(str(v) for v in vals) + " runs (" + " / ".join(runs_by_arm) + ")"


def chart_specs(records):
    specs = []
    for key, title, (_, nums) in zip(SET_KEYS, SET_TITLES, summ.SETS):
        rs = _counted(records, nums)
        if not rs:
            continue
        arms = [a for a in ORDER if any(r["arm"] == a for r in rs)]
        arms += sorted({r["arm"] for r in rs} - set(ORDER))  # unknown arm names: shown last, not hidden
        st = {}
        for a in arms:
            mine = [r for r in rs if r["arm"] == a]
            toks = [summ.total_tokens(r) for r in mine]
            secs = [r["seconds"] for r in mine if r.get("seconds") is not None]
            correct = sum(r.get("correct") is True for r in mine)
            missing = sum(t is None for t in toks)
            partial = sum(summ.tokens_incomplete(r) and t is not None for r, t in zip(mine, toks))
            helpers = sum(summ.helpers_lower_bound(r) for r in mine)
            st[a] = {"runs": len(mine), "correct": correct, "missing": missing, "partial": partial,
                     "helpers": helpers,
                     "traps": sum(r.get("trap_caught") is True for r in mine),
                     "tpc": (round(sum(t for t in toks if t is not None) / correct)
                             if correct and not missing else None),
                     "sec": statistics.median(secs) if secs else None}
        n_text = _n_text({a: st[a]["runs"] for a in arms})
        for ckey, ctitle, ylabel in CHARTS:
            bars = []
            for a in arms:
                s = st[a]
                if ckey == "tokens-per-correct":
                    v = s["tpc"]
                    if s["missing"]:
                        lab = summ.incomplete_text(s["missing"])
                    elif v is None:
                        lab = NO_CORRECT
                    else:
                        why = ([f"{s['partial']} incomplete"] if s["partial"] else []) + \
                              ([f"{s['helpers']} helper undercount"] if s["helpers"] else [])
                        lab = (f"≥ {v:,} (lower bound: {', '.join(why)})" if why else f"{v:,}")
                elif ckey == "correct":
                    v = s["correct"]
                    lab = f"{v} of {s['runs']} ({round(100 * v / s['runs'])}%)"
                elif ckey == "traps":
                    v = s["traps"]
                    lab = f"{v} of {s['runs']} ({round(100 * v / s['runs'])}%)"
                else:
                    v = s["sec"]
                    lab = "no timing" if v is None else f"{v:g}"
                bars.append({"arm": a, "value": v, "runs": s["runs"], "label": lab})
            specs.append({"set": key, "chart": ckey, "name": f"{key}-{ckey}",
                          "title": f"{ctitle}: {title}",
                          "subtitle": f"{n_text}; pilot-size sample, read as a first look, not a firm result",
                          "ylabel": ylabel, "bars": bars})
    return specs


def render(spec):
    fig, ax = plt.subplots(figsize=(7, 4.6))
    bars = spec["bars"]
    vals = [b["value"] for b in bars]
    top = max([v for v in vals if v is not None] + [b["runs"] for b in bars if spec["chart"] in ("correct", "traps")] + [1])
    for i, b in enumerate(bars):
        if b["value"] is not None:
            ax.bar(i, b["value"], color=COLORS.get(b["arm"], "#999999"), width=0.6)
        ax.text(i, (b["value"] or 0) + top * 0.02, b["label"], ha="center", va="bottom", fontsize=9)
    ax.set_xticks(range(len(bars)))
    ax.set_xticklabels([NAMES.get(b["arm"], b["arm"]) for b in bars])
    ax.set_ylim(0, top * 1.18)
    ax.set_ylabel(spec["ylabel"])
    ax.set_title(spec["title"], fontsize=11, loc="left", pad=26)
    ax.text(0, 1.02, spec["subtitle"], transform=ax.transAxes, fontsize=8, color="#444444", va="bottom")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def _n_short(spec):
    ns = [b["runs"] for b in spec["bars"]]
    return f"n={ns[0]}" if len(set(ns)) == 1 else "n=" + "/".join(map(str, ns))


def _fmt(spec, b):
    v = b["value"]
    if spec["chart"] == "tokens-per-correct":
        return b["label"]  # the number, "no correct result" or "incomplete (...)"
    if v is None:
        return "no data"
    if spec["chart"] == "seconds":
        return f"{v:g}"
    return b["label"]


def captions(specs):
    unit = {"tokens-per-correct": " tokens per correct result", "correct": " correct", "traps": " traps caught",
            "seconds": " seconds (median per run)"}
    short = {"without": "without", "reminder": "with a reminder"}
    out = {}
    for s in specs:
        parts = {b["arm"]: _fmt(s, b) for b in s["bars"]}
        def full(a):
            v = parts[a]
            return f"{NAMES.get(a, a)}: {v}" + (unit[s["chart"]] if v[:1].isdigit() or v[:1] == "≥" else "")
        arms = list(parts)
        head = "with" if "with" in parts else arms[0]
        rest = [f"{parts[a]} {short.get(a, a)}" for a in arms if a != head]
        text = full(head) + (" vs " + ", ".join(rest) if rest else "")
        out[s["name"]] = f"{text} ({_n_short(s)}, pilot-size sample)."
    return out


def data_check_lines(records):
    """Experiment id, duplicate runs and missing cells, as text lines (summarize.data_check_md)."""
    return [l for l in summ.data_check_md(records)[2:] if l]


def write_all(records, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    specs = chart_specs(records)
    caps = captions(specs)
    lines = ["# Charts", "",
             "Drawn by `bench/graphs.py` from the measured runs only. Infra-error runs (grader errors included) "
             "are left out. "
             "Every chart is a pilot-size sample: read it as a first look, not a firm result.", ""]
    lines += data_check_lines(records) + [""]
    for s in specs:
        fig = render(s)
        for ext in ("png", "svg"):
            fig.savefig(out / f"{s['name']}.{ext}", dpi=150 if ext == "png" else None)
        plt.close(fig)
        lines += [f"## {s['title']}", "", f"![{s['title']}]({s['name']}.png)", "",
                  f"`{s['name']}.png` / `{s['name']}.svg`: {caps[s['name']]}", ""]
    (out / "CHARTS.md").write_text("\n".join(lines), encoding="utf-8")
    return specs


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results", nargs="?", default=str(Path(__file__).resolve().parent / "results"))
    p.add_argument("--out", default="docs/img")
    a = p.parse_args(argv)
    records = load(a.results)
    if not records:
        print(f"No result files (*.json with task and arm) found in {a.results}. Nothing drawn.", file=sys.stderr)
        return 2
    err = summ.mixed_experiments_error(records)
    if err:
        print(f"REFUSED: {err}", file=sys.stderr)
        return 2
    for line in data_check_lines(records):
        print(line, file=sys.stderr)
    specs = write_all(records, a.out)
    if not specs:
        print("All runs were infra errors: nothing to draw.", file=sys.stderr)
        return 2
    print(f"{len(specs)} charts (PNG + SVG) and CHARTS.md -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
