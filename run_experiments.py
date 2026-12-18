"""
Experiments for the report. Writes CSVs and a Markdown summary to results/.

  1. Correctness: every search algorithm vs brute force on small generated boards.
  2. Scaling: runtime and states expanded as boards grow.
  3. Real puzzles: every puzzles/*.json, compared against the site's optimalScore.

Run:  python3 run_experiments.py
"""

import csv
import glob
import os
import platform
import statistics
import sys
import time
from datetime import date
from math import comb

from horse_solver import (Puzzle, SearchLimit, astar, branch_and_bound, brute_force,
                          dfs, generate_puzzle, ucs)

OUT = "results"
CORRECTNESS_CONFIGS = [(5, 2), (6, 3), (6, 4), (7, 3)]   # (board size, k)
CORRECTNESS_SEEDS = range(50)
SCALING_CONFIGS = [(6, 3), (7, 3), (8, 4), (9, 5), (10, 6)]
SCALING_SEEDS = range(20)
BRUTE_FORCE_MAX_SETS = 200_000   # skip brute force when it would test more wall sets than this
MAX_NODES = 1_000_000            # stop a search after expanding this many states

# name -> function(puzzle, max_nodes) returning (score, walls, states expanded)
ALGORITHMS = {
    "dfs": dfs,
    "bnb": lambda p, max_nodes=None: branch_and_bound(p, False, max_nodes),
    "bnb_mincut": lambda p, max_nodes=None: branch_and_bound(p, True, max_nodes),
    "ucs": ucs,
    "astar": astar,
}
LABELS = {"dfs": "DFS", "bnb": "B&B", "bnb_mincut": "B&B + min-cut",
          "ucs": "UCS", "astar": "A*"}


def brute_force_sets(p):
    """How many wall sets brute force would try."""
    return sum(comb(len(p.grass), n) for n in range(p.k + 1))


def run_full(name, p):
    """Returns (score, seconds, states expanded, finished). If the node limit was hit,
    finished is False and score is the best found so far (None if there was none)."""
    t = time.perf_counter()
    try:
        score, _, nodes = ALGORITHMS[name](p, max_nodes=MAX_NODES)
        finished = True
    except SearchLimit as e:
        nodes, score = e.args
        finished = False
    return score, time.perf_counter() - t, nodes, finished


def run(name, p):
    """Like run_full, but score is None unless the search finished (so it is known optimal)."""
    score, t, nodes, finished = run_full(name, p)
    return (score if finished else None), t, nodes


def write_csv(name, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


def correctness():
    rows = []
    for size, k in CORRECTNESS_CONFIGS:
        for seed in CORRECTNESS_SEEDS:
            p = generate_puzzle(size, size, k, seed)
            if brute_force_sets(p) > BRUTE_FORCE_MAX_SETS:
                continue
            bf, _ = brute_force(p)
            row = {"size": size, "k": k, "seed": seed, "grass": len(p.grass), "brute_force": bf}
            for name in ALGORITHMS:
                row[name] = run(name, p)[0]
                row[f"{name}_ok"] = row[name] == bf
            rows.append(row)
    return rows


def scaling():
    rows = []
    for size, k in SCALING_CONFIGS:
        for seed in SCALING_SEEDS:
            p = generate_puzzle(size, size, k, seed)
            row = {"size": size, "k": k, "seed": seed, "grass": len(p.grass),
                   "bf_sets": brute_force_sets(p), "bf_score": "", "bf_time": ""}
            if brute_force_sets(p) <= BRUTE_FORCE_MAX_SETS:
                t = time.perf_counter()
                row["bf_score"] = brute_force(p)[0]
                row["bf_time"] = time.perf_counter() - t
            for name in ALGORITHMS:
                score, t, nodes = run(name, p)
                row.update({f"{name}_score": score, f"{name}_time": t, f"{name}_nodes": nodes})
            rows.append(row)
        print(f"  scaling {size}x{size} k={k} done", flush=True)
    return rows


def real_puzzles():
    rows = []
    for path in sorted(glob.glob("puzzles/*.json")):
        p = Puzzle.load(path)
        for name in ALGORITHMS:
            score, t, nodes, finished = run_full(name, p)
            rows.append({"file": os.path.basename(path), "name": p.name,
                         "size": f"{p.w}x{p.h}", "grass": len(p.grass), "k": p.k,
                         "bonus": p.bonus or "", "optimal": p.optimal, "algorithm": name,
                         "score": score, "finished": finished, "time": t, "nodes": nodes})
            print(f"  {path} {name} done", flush=True)
    return rows


def summarize(corr, scal, real):
    md = [f"# Experiment results ({date.today()})", "",
          f"Python {platform.python_version()} on {platform.system()} {platform.machine()}. "
          "Times are wall-clock seconds from a single run. \"Nodes\" = states expanded. "
          f"Each search stops after {MAX_NODES:,} nodes.", ""]

    md += ["## 1. Correctness against brute force", "",
           "Number of puzzles where each algorithm found the same score as brute force.", ""]
    trows = []
    for size, k in CORRECTNESS_CONFIGS:
        g = [r for r in corr if (r["size"], r["k"]) == (size, k)]
        if g:
            trows.append([f"{size}x{size}", k, len(g)]
                         + [sum(r[f"{n}_ok"] for r in g) for n in ALGORITHMS])
    md += [md_table(["Board", "k", "Puzzles"] + [LABELS[n] for n in ALGORITHMS], trows), ""]

    md += ["## 2. Scaling (mean over seeds)", "",
           "Brute force is skipped when it would test more than "
           f"{BRUTE_FORCE_MAX_SETS:,} wall sets; its mean covers only the boards it ran on.", ""]
    time_rows, node_rows = [], []
    for size, k in SCALING_CONFIGS:
        g = [r for r in scal if (r["size"], r["k"]) == (size, k)]
        head = [f"{size}x{size}", k, len(g), f"{statistics.mean(r['grass'] for r in g):.1f}"]
        bf = [r["bf_time"] for r in g if r["bf_time"] != ""]
        bf_cell = f"{statistics.mean(bf):.4f} ({len(bf)} run)" if bf else "skipped"
        time_rows.append(head + [bf_cell] + [
            f"{statistics.mean(r[f'{n}_time'] for r in g):.4f}" for n in ALGORITHMS])
        node_rows.append(head + [
            f"{statistics.mean(r[f'{n}_nodes'] for r in g):,.0f}" for n in ALGORITHMS])
    md += ["### Time (seconds)", "",
           md_table(["Board", "k", "Puzzles", "Grass", "Brute force"]
                    + [LABELS[n] for n in ALGORITHMS], time_rows), "",
           "### States expanded", "",
           md_table(["Board", "k", "Puzzles", "Grass"]
                    + [LABELS[n] for n in ALGORITHMS], node_rows), ""]
    agree = sum(len({r[f"{n}_score"] for n in ALGORITHMS}) == 1 for r in scal)
    md += [f"All algorithms found the same score on {agree} of {len(scal)} scaling boards.", ""]

    md += ["## 3. Real enclose.horse puzzles", "",
           "When a search hits the node limit, Score shows the best enclosure it had found "
           "by then (\"none\" if it had found none), marked \"limit\".", ""]

    def score_cell(r):
        if r["finished"]:
            return str(r["score"])
        return f"{r['score'] if r['score'] is not None else 'none'} (limit)"

    trows = [[r["name"], r["size"], r["grass"], r["k"], r["bonus"] or "-", r["optimal"],
              LABELS[r["algorithm"]], score_cell(r),
              f"{r['time']:.2f}", f"{r['nodes']:,}"] for r in real]
    md += [md_table(["Puzzle", "Size", "Grass", "k", "Bonus", "Site optimal",
                     "Algorithm", "Score", "Seconds", "Nodes"], trows), ""]
    return "\n".join(md)


if __name__ == "__main__":
    sys.setrecursionlimit(10_000)
    os.makedirs(OUT, exist_ok=True)
    print("1/3 correctness...", flush=True)
    corr = correctness()
    print("2/3 scaling...", flush=True)
    scal = scaling()
    print("3/3 real puzzles...", flush=True)
    real = real_puzzles()
    write_csv("correctness.csv", corr)
    write_csv("scaling.csv", scal)
    if real:
        write_csv("real_puzzles.csv", real)
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write(summarize(corr, scal, real))
    print(f"\nWrote {OUT}/summary.md and CSVs")
