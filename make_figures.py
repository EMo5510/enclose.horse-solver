"""
Figures for the report, from results/scaling.csv and results/real_puzzles.csv.

    python3 make_figures.py   -> figures/nodes_scatter.png      (min-cut vs plain B&B, per puzzle)
                                 figures/runtime_scaling.png    (time vs board size, all algorithms)
                                 figures/nodes_scaling.png      (states expanded vs board size)
                                 figures/real_puzzles.png       (time on the real enclose.horse puzzles)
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
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True,
})

# One fixed colour + marker per algorithm, used in every figure.
# (key in the CSVs, label, colour, marker)
ALGOS = [
    ("bf", "Brute force", AQUA, "s"),
    ("dfs", "DFS", YELLOW, "v"),
    ("bnb", "Branch and bound", BLUE, "o"),
    ("bnb_mincut", "B&B + min-cut", ORANGE, "D"),
    ("ucs", "UCS", MAGENTA, "^"),
    ("astar", "A*", GREEN, "P"),
]
STYLE = {key: (label, color, marker) for key, label, color, marker in ALGOS}


def title(ax, text):
    ax.set_title(text, loc="left", color=TEXT, fontsize=11, fontweight="bold")


rows = list(csv.DictReader(open("results/scaling.csv")))
real = list(csv.DictReader(open("results/real_puzzles.csv"))) \
    if os.path.exists("results/real_puzzles.csv") else []
os.makedirs("figures", exist_ok=True)
sizes = sorted({int(r["size"]) for r in rows})
ks = {int(r["size"]): int(r["k"]) for r in rows}
size_labels = [f"{s}x{s}\nk={ks[s]}" for s in sizes]


def quartiles(col, size):
    vals = sorted(float(r[col]) for r in rows if int(r["size"]) == size and r[col] != "")
    if len(vals) < 2:
        return None
    q = statistics.quantiles(vals, n=4)
    return q[1], q[0], q[2]


def line_with_iqr(ax, col, key, offset):
    label, color, marker = STYLE[key]
    pts = [(s, quartiles(col, s)) for s in sizes if quartiles(col, s)]
    xs = [s + offset for s, _ in pts]
    med = [m[0] for _, m in pts]
    ax.errorbar(xs, med, yerr=[[m[0] - m[1] for _, m in pts], [m[2] - m[0] for _, m in pts]],
                color=color, linewidth=2, marker=marker, markersize=7, markeredgecolor="white",
                markeredgewidth=1.2, capsize=0, elinewidth=1.2, zorder=3, label=label)


def size_axis(ax):
    ax.set_yscale("log")
    ax.set_xticks(sizes)
    ax.set_xticklabels(size_labels)
    ax.set_xlim(sizes[0] - 0.5, sizes[-1] + 0.5)
    n = statistics.median(sum(1 for r in rows if int(r["size"]) == s) for s in sizes)
    ax.set_xlabel(f"Board size and wall budget ({n:g} generated puzzles each)")


# ---- Figure 1: nodes expanded, per puzzle, with vs without min-cut pruning ----
fig, ax = plt.subplots(figsize=(5.2, 4.6))
x = [int(r["bnb_nodes"]) for r in rows]
y = [int(r["bnb_mincut_nodes"]) for r in rows]
ax.scatter(x, y, s=28, color=BLUE, edgecolor="white", linewidth=1, zorder=3,
           label=f"Generated puzzles ({sizes[0]}x{sizes[0]} to {sizes[-1]}x{sizes[-1]})")
by_puzzle = defaultdict(dict)
for r in real:
    by_puzzle[r["name"]][r["algorithm"]] = r
real_pts = [(int(a["bnb"]["nodes"]), int(a["bnb_mincut"]["nodes"]))
            for a in by_puzzle.values()
            if a["bnb"]["finished"] == "True" and a["bnb_mincut"]["finished"] == "True"]
if real_pts:
    ax.scatter(*zip(*real_pts), s=60, marker="D", color=ORANGE, edgecolor="white",
               linewidth=1, zorder=4, label=f"Real puzzles solved by both ({len(real_pts)})")
hi = max(x + [p[0] for p in real_pts]) * 2
ax.plot([0.7, hi], [0.7, hi], color=TEXT2, linewidth=1, linestyle="--", zorder=2)
ax.text(hi / 3, hi / 1.6, "no change", color=TEXT2, fontsize=9, ha="right", rotation=45,
        rotation_mode="anchor")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(0.7, hi); ax.set_ylim(0.7, hi)
ax.set_xlabel("Nodes expanded, branch and bound")
ax.set_ylabel("Nodes expanded, with min-cut pruning")
cuts = [1 - m / b for b, m in zip(x, y) if b >= 50] + [1 - m / b for b, m in real_pts]
title(ax, f"Min-cut pruning removes a median {statistics.median(cuts):.0%} of nodes")
ax.legend(frameon=False, loc="upper left", fontsize=9)
fig.tight_layout()
fig.savefig("figures/nodes_scatter.png", dpi=200)

# ---- Figure 2: runtime vs board size (median, bars = 25th-75th percentile) ----
offsets = dict(zip([a[0] for a in ALGOS], [-0.2, -0.12, -0.04, 0.04, 0.12, 0.2]))
fig, ax = plt.subplots(figsize=(7.6, 4.6))
for key, *_ in ALGOS:
    line_with_iqr(ax, f"{key}_time", key, offsets[key])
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

# ---- Figure 3: states expanded vs board size ----
fig, ax = plt.subplots(figsize=(7.6, 4.6))
for key, *_ in ALGOS:
    col = "bf_sets" if key == "bf" else f"{key}_nodes"
    line_with_iqr(ax, col, key, offsets[key])
size_axis(ax)
ax.set_ylabel("States expanded per puzzle (log scale)\nmedian; bars = 25th-75th percentile")
title(ax, "Search effort as boards grow")
ax.legend(frameon=False, loc="upper left", fontsize=8.5, bbox_to_anchor=(1.01, 1))
ax.text(0.99, 0.02, "Brute force: wall sets it would test (computed, incl. skipped boards)",
        transform=ax.transAxes, ha="right", va="bottom", color=TEXT2, fontsize=8)
fig.tight_layout()
fig.savefig("figures/nodes_scaling.png", dpi=200)

# ---- Figure 4: runtime on the real puzzles (hollow = stopped at the node limit) ----
written = ["nodes_scatter", "runtime_scaling", "nodes_scaling"]
if real:
    puzzles = sorted(by_puzzle.items(), key=lambda kv: int(next(iter(kv[1].values()))["grass"]))
    keys = [a[0] for a in ALGOS if a[0] != "bf"]
    fig, ax = plt.subplots(figsize=(7.2, 0.9 + 0.75 * len(puzzles)))
    for i, (name, algs) in enumerate(puzzles):
        for j, key in enumerate(keys):
            if key not in algs:
                continue
            r = algs[key]
            label, color, marker = STYLE[key]
            done = r["finished"] == "True"
            ax.scatter(float(r["time"]), i + (j - (len(keys) - 1) / 2) * 0.12, s=55,
                       marker=marker, zorder=3, linewidth=1.5,
                       facecolor=color if done else "white", edgecolor=color if not done else "white")
    ax.set_yticks(range(len(puzzles)))
    ax.set_yticklabels([f'{name}\n{next(iter(a.values()))["grass"]} grass, '
                        f'k={next(iter(a.values()))["k"]}' for name, a in puzzles], fontsize=9)
    ax.set_xscale("log")
    ax.set_xlabel("Runtime (s, log scale)")
    ax.grid(axis="y", visible=False)
    title(ax, "Real enclose.horse puzzles")
    handles = [Line2D([], [], linestyle="", marker=STYLE[k][2], markersize=7,
                      markerfacecolor=STYLE[k][1], markeredgecolor="white", label=STYLE[k][0])
               for k in keys]
    handles.append(Line2D([], [], linestyle="", marker="o", markersize=7, markerfacecolor="white",
                          markeredgecolor=TEXT2, label="hollow = stopped at\nstate limit"))
    ax.legend(handles=handles, frameon=False, fontsize=8.5, loc="upper left",
              bbox_to_anchor=(1.01, 1))
    fig.tight_layout()
    fig.savefig("figures/real_puzzles.png", dpi=200)
    written.append("real_puzzles")

print("wrote " + ", ".join(f"figures/{n}.png" for n in written))
