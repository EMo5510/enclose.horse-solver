"""
Figures for the report, from the CSVs that run_experiments.py writes to results/.

    python3 make_figures.py   -> figures/nodes_scatter.png      (min-cut vs plain B&B, per puzzle)
                                 figures/fast_speedup.png       (fast B&B vs B&B + min-cut, per puzzle)
                                 figures/runtime_scaling.png    (time vs board size, all algorithms)
                                 figures/nodes_scaling.png      (states expanded vs board size)
                                 figures/real_puzzles.png       (time on the real enclose.horse puzzles)
                                 figures/real_scores.png        (best score found vs the site's optimal)
                                 figures/approx_quality.png     (exact on small boards, approximate on large)
"""

import csv
import os
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
YELLOW, MAGENTA, GREEN = "#f2a600", "#ee7fac", "#008a17"
VIOLET, RED, GRAY = "#6a4ce2", "#ec4647", "#4d4d4d"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True,
})

# One fixed colour + marker per algorithm, used in every figure.
# (key in the CSVs, label, colour, marker). The palette has eight hues; greedy is a
# neutral grey baseline. "Beam + fast B&B" appears only in the summary tables.
ALGOS = [
    ("bf", "Brute force", AQUA, "s"),
    ("dfs", "DFS", YELLOW, "v"),
    ("bnb", "Branch and bound", BLUE, "o"),
    ("bnb_mincut", "B&B + min-cut", ORANGE, "D"),
    ("ucs", "UCS", MAGENTA, "^"),
    ("astar", "A*", GREEN, "P"),
    ("bnb_fast", "Fast B&B", VIOLET, "*"),
    ("beam", "Beam search (w=50)", RED, "X"),
    ("greedy", "Greedy", GRAY, "x"),
]
STYLE = {key: (label, color, marker) for key, label, color, marker in ALGOS}
SIZE = {"*": 150, "X": 85}             # scatter areas for markers that render small
MS = {"*": 13, "X": 9}                 # line-marker sizes for the same


def title(ax, text):
    ax.set_title(text, loc="left", color=TEXT, fontsize=11, fontweight="bold")


def is_true(v):
    return v == "True"


def read(name):
    path = os.path.join("results", name)
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


rows = read("scaling.csv")
real = read("real_puzzles.csv")
appr = read("approx.csv")
os.makedirs("figures", exist_ok=True)
sizes = sorted({int(r["size"]) for r in rows})
ks = {int(r["size"]): int(r["k"]) for r in rows}
size_labels = [f"{s}x{s}\nk={ks[s]}" for s in sizes]
# algorithms present in scaling.csv, in ALGOS order (greedy left out: keeps lines readable)
scal_keys = ["bf"] + [k for k, *_ in ALGOS[1:] if f"{k}_time" in rows[0] and k != "greedy"]


def spread(keys, step):
    """Small horizontal offsets so markers at the same x don't sit on top of each other."""
    mid = (len(keys) - 1) / 2
    return {k: (i - mid) * step for i, k in enumerate(keys)}


def quartiles(data, col, size, key="size"):
    vals = sorted(float(r[col]) for r in data if int(r[key]) == size and r[col] != "")
    if len(vals) < 2:
        return None
    q = statistics.quantiles(vals, n=4)
    return q[1], q[0], q[2]


def line_with_iqr(ax, data, xs_all, col, key, offset):
    label, color, marker = STYLE[key]
    pts = [(s, quartiles(data, col, s)) for s in xs_all if quartiles(data, col, s)]
    xs = [s + offset for s, _ in pts]
    med = [m[0] for _, m in pts]
    ax.errorbar(xs, med, yerr=[[m[0] - m[1] for _, m in pts], [m[2] - m[0] for _, m in pts]],
                color=color, linewidth=2, marker=marker, markersize=MS.get(marker, 8),
                markeredgecolor="white",
                markeredgewidth=1.2, capsize=0, elinewidth=1.2, zorder=3, label=label)


def size_axis(ax):
    ax.set_yscale("log")
    ax.set_xticks(sizes)
    ax.set_xticklabels(size_labels)
    ax.set_xlim(sizes[0] - 0.5, sizes[-1] + 0.5)
    n = statistics.median(sum(1 for r in rows if int(r["size"]) == s) for s in sizes)
    ax.set_xlabel(f"Board size and wall budget ({n:g} generated puzzles each)")


by_puzzle = defaultdict(dict)
for r in real:
    by_puzzle[r["name"]][r["algorithm"]] = r


def both_finished(a, b):
    """(a, b) rows of real puzzles where both algorithms finished."""
    return [(algs[a], algs[b]) for algs in by_puzzle.values()
            if a in algs and b in algs and is_true(algs[a]["finished"])
            and is_true(algs[b]["finished"])]


def diagonal_scatter(ax, x, y, real_pts, lo, xlabel, ylabel):
    ax.scatter(x, y, s=28, color=BLUE, edgecolor="white", linewidth=1, zorder=3,
               label=f"Generated puzzles ({sizes[0]}x{sizes[0]} to {sizes[-1]}x{sizes[-1]})")
    if real_pts:
        ax.scatter(*zip(*real_pts), s=60, marker="D", color=ORANGE, edgecolor="white",
                   linewidth=1, zorder=4, label=f"Real puzzles solved by both ({len(real_pts)})")
    hi = max(x + y + [v for p in real_pts for v in p]) * 2
    ax.plot([lo, hi], [lo, hi], color=TEXT2, linewidth=1, linestyle="--", zorder=2)
    ax.text(hi / 3, hi / 1.6, "no change", color=TEXT2, fontsize=9, ha="right", rotation=45,
            rotation_mode="anchor")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.legend(frameon=False, loc="upper left", fontsize=9)


written = []

# ---- Figure 1: nodes expanded, per puzzle, with vs without min-cut pruning ----
fig, ax = plt.subplots(figsize=(5.2, 4.6))
x = [int(r["bnb_nodes"]) for r in rows]
y = [int(r["bnb_mincut_nodes"]) for r in rows]
real_pts = [(int(a["nodes"]), int(b["nodes"])) for a, b in both_finished("bnb", "bnb_mincut")]
diagonal_scatter(ax, x, y, real_pts, 0.7, "Nodes expanded, branch and bound",
                 "Nodes expanded, with min-cut pruning")
cuts = [1 - m / b for b, m in zip(x, y) if b >= 50] + [1 - m / b for b, m in real_pts]
title(ax, f"Min-cut pruning removes a median {statistics.median(cuts):.0%} of nodes")
fig.tight_layout()
fig.savefig("figures/nodes_scatter.png", dpi=200)
written.append("nodes_scatter")

# ---- Figure 1b: runtime, per puzzle, fast B&B vs B&B + min-cut ----
if "bnb_fast_time" in rows[0]:
    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    x = [float(r["bnb_mincut_time"]) for r in rows]
    y = [float(r["bnb_fast_time"]) for r in rows]
    real_pts = [(float(a["time"]), float(b["time"]))
                for a, b in both_finished("bnb_mincut", "bnb_fast")]
    diagonal_scatter(ax, x, y, real_pts, min(x + y) / 2, "Runtime, B&B + min-cut (s)",
                     "Runtime, fast B&B (s)")
    speedups = [a / b for a, b in zip(x, y) if a >= 0.01] + [a / b for a, b in real_pts]
    title(ax, f"Fast B&B is a median {statistics.median(speedups):.1f}x faster")
    ax.text(0.99, 0.02, "speedup median over puzzles where B&B + min-cut takes >= 0.01 s",
            transform=ax.transAxes, ha="right", va="bottom", color=TEXT2, fontsize=7.5)
    fig.tight_layout()
    fig.savefig("figures/fast_speedup.png", dpi=200)
    written.append("fast_speedup")

# ---- Figure 2: runtime vs board size (median, bars = 25th-75th percentile) ----
offsets = spread(scal_keys, 0.07)
fig, ax = plt.subplots(figsize=(7.8, 4.6))
for key in scal_keys:
    line_with_iqr(ax, rows, sizes, f"{key}_time", key, offsets[key])
size_axis(ax)
ax.set_ylabel("Runtime per puzzle (s, log scale)\nmedian; bars = 25th-75th percentile")
title(ax, "Runtime as boards grow")
count = {s: sum(1 for r in rows if int(r["size"]) == s) for s in sizes}
skipped = {s: sum(1 for r in rows if int(r["size"]) == s and r["bf_time"] == "") for s in sizes}
note = ", ".join(f"{n}/{count[s]} at {s}x{s}" for s, n in skipped.items() if n)
ax.legend(frameon=False, loc="upper left", fontsize=8.5, bbox_to_anchor=(1.01, 1))
if note:
    ax.text(0.99, 0.02, f"Brute force skipped above 200,000 wall sets ({note})",
            transform=ax.transAxes, ha="right", va="bottom", color=TEXT2, fontsize=8)
fig.tight_layout()
fig.savefig("figures/runtime_scaling.png", dpi=200)
written.append("runtime_scaling")

# ---- Figure 3: states expanded vs board size ----
fig, ax = plt.subplots(figsize=(7.8, 4.6))
for key in scal_keys:
    col = "bf_sets" if key == "bf" else f"{key}_nodes"
    line_with_iqr(ax, rows, sizes, col, key, offsets[key])
size_axis(ax)
ax.set_ylabel("States expanded per puzzle (log scale)\nmedian; bars = 25th-75th percentile")
title(ax, "Search effort as boards grow")
ax.legend(frameon=False, loc="upper left", fontsize=8.5, bbox_to_anchor=(1.01, 1))
ax.text(0.99, 0.02, "Brute force: wall sets it would test (computed, incl. skipped boards). "
        "Beam: partial wall sets scored.", transform=ax.transAxes, ha="right", va="bottom",
        color=TEXT2, fontsize=7.5)
fig.tight_layout()
fig.savefig("figures/nodes_scaling.png", dpi=200)
written.append("nodes_scaling")


def puzzle_axis(ax, puzzles):
    ax.set_yticks(range(len(puzzles)))
    ax.set_yticklabels([f'{name}\n{next(iter(a.values()))["grass"]} grass, '
                        f'k={next(iter(a.values()))["k"]}' for name, a in puzzles], fontsize=9)
    ax.grid(axis="y", visible=False)


def legend_with_hollow(ax, keys, hollow_text):
    handles = [Line2D([], [], linestyle="", marker=STYLE[k][2], markersize=MS.get(STYLE[k][2], 8),
                      markerfacecolor=STYLE[k][1], markeredgecolor=STYLE[k][1]
                      if STYLE[k][2] == "x" else "white", label=STYLE[k][0]) for k in keys]
    handles.append(Line2D([], [], linestyle="", marker="o", markersize=8, markerfacecolor="white",
                          markeredgecolor=TEXT2, label=hollow_text))
    ax.legend(handles=handles, frameon=False, fontsize=8.5, loc="upper left",
              bbox_to_anchor=(1.01, 1))


def dot(ax, x, y, key, done):
    label, color, marker = STYLE[key]
    if marker == "x":                       # unfilled marker: always drawn as a line
        ax.scatter(x, y, s=60, marker=marker, color=color, linewidth=1.8, zorder=3)
    else:
        ax.scatter(x, y, s=SIZE.get(marker, 55), marker=marker, zorder=3, linewidth=1.5,
                   facecolor=color if done else "white", edgecolor="white" if done else color)


# ---- Figure 4: runtime on the real puzzles (hollow = stopped at the limit) ----
if real:
    limit = min(float(r["time"]) for r in real if not is_true(r["finished"])) \
        if any(not is_true(r["finished"]) for r in real) else None
    puzzles = sorted(by_puzzle.items(), key=lambda kv: int(next(iter(kv[1].values()))["grass"]))
    keys = [a[0] for a in ALGOS if a[0] != "bf" and any(a[0] in v for v in by_puzzle.values())]
    off = spread(keys, 0.09)
    fig, ax = plt.subplots(figsize=(7.4, 1.0 + 0.85 * len(puzzles)))
    for i, (name, algs) in enumerate(puzzles):
        for key in keys:
            if key in algs:
                r = algs[key]
                dot(ax, float(r["time"]), i + off[key], key, is_true(r["finished"]))
    puzzle_axis(ax, puzzles)
    ax.set_xscale("log")
    ax.set_xlabel("Runtime (s, log scale)")
    title(ax, "Real enclose.horse puzzles: runtime")
    legend_with_hollow(ax, keys, "hollow = stopped at\ntime limit")
    fig.tight_layout()
    fig.savefig("figures/real_puzzles.png", dpi=200)
    written.append("real_puzzles")

    # ---- Figure 5: best score found vs the site's optimal ----
    keys = [k for k in ["bnb_mincut", "bnb_fast", "beam", "greedy"]
            if any(k in v for v in by_puzzle.values())]
    off = spread(keys, 0.16)
    fig, ax = plt.subplots(figsize=(7.4, 1.0 + 0.85 * len(puzzles)))
    ax.axvline(100, color=TEXT2, linewidth=1, linestyle="--", zorder=2)
    for i, (name, algs) in enumerate(puzzles):
        for key in keys:
            if key in algs:
                r = algs[key]
                pct = 100 * float(r["score"] or 0) / float(r["optimal"])
                dot(ax, pct, i + off[key], key, is_true(r["finished"]))
    puzzle_axis(ax, puzzles)
    ax.set_xlim(-3, 108)
    ax.set_xlabel("Best score found, % of the site's optimal score")
    secs = f"{limit:.0f} s" if limit else "the time limit"
    title(ax, f"Real puzzles: best enclosure found within {secs}")
    legend_with_hollow(ax, keys, "hollow = stopped at\nlimit (best so far)")
    fig.tight_layout()
    fig.savefig("figures/real_scores.png", dpi=200)
    written.append("real_scores")

# ---- Figure 6: exact on small boards, approximate on large ones ----
if appr:
    asizes = sorted({int(r["size"]) for r in appr})
    aks = {int(r["size"]): int(r["k"]) for r in appr}
    proven = {s: (sum(is_true(r["best_is_optimal"]) for r in appr if int(r["size"]) == s),
                  sum(1 for r in appr if int(r["size"]) == s)) for s in asizes}
    labels = [f"{s}x{s}, k={aks[s]}\n{proven[s][0]}/{proven[s][1]} proven" for s in asizes]
    keys = ["bnb_fast", "beam", "greedy"]
    off = spread(keys, 0.12)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))
    for key in keys:
        label, color, marker = STYLE[key]
        means = [statistics.mean(float(r[f"{key}_ratio"]) for r in appr if int(r["size"]) == s)
                 for s in asizes]
        ax1.plot([s + off[key] for s in asizes], means, color=color, linewidth=2, marker=marker,
                 markersize=MS.get(marker, 8), markeredgecolor=color if marker == "x" else "white",
                 markeredgewidth=1.8 if marker == "x" else 1.2, zorder=3, label=label)
        line_with_iqr(ax2, appr, asizes, f"{key}_time", key, off[key])
    limit = max(float(r["bnb_fast_time"]) for r in appr)
    for ax in (ax1, ax2):
        ax.set_xticks(asizes)
        ax.set_xticklabels(labels, fontsize=8.5)
        ax.set_xlim(asizes[0] - 1, asizes[-1] + 1)
    ax1.set_ylim(0, 1.05)
    ax1.set_ylabel("Mean score / best known score")
    ax1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    title(ax1, "Solution quality")
    ax2.set_yscale("log")
    ax2.set_ylabel("Runtime per board (s, log scale)\nmedian; bars = 25th-75th percentile")
    title(ax2, "Runtime")
    ax2.axhline(limit, color=TEXT2, linewidth=1, linestyle="--", zorder=2)
    ax2.text(asizes[0] - 0.8, limit * 1.15, f"{limit:.0f} s limit for fast B&B", color=TEXT2,
             fontsize=8)
    ax1.legend(frameon=False, loc="lower left", fontsize=9)
    n = proven[asizes[0]][1]
    fig.text(0.01, 0.01, f"{n} generated boards per size. \"Proven\" = fast B&B finished, so the "
             "best known score is optimal; elsewhere it is the best any method found.",
             color=TEXT2, fontsize=8)
    fig.suptitle("Exact on small boards, approximate on large ones", x=0.01, ha="left",
                 fontweight="bold", color=TEXT, fontsize=12)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig("figures/approx_quality.png", dpi=200)
    written.append("approx_quality")

print("wrote " + ", ".join(f"figures/{n}.png" for n in written))
