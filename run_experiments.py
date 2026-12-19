"""
Experiments for the report. Writes CSVs and a Markdown summary to results/.

  1. Correctness: every exact algorithm vs brute force on small generated boards.
  2. Scaling: runtime and states expanded as boards grow (all algorithms).
  3. Real puzzles: every puzzles/*.json under a time limit, best score found vs the
     site's optimalScore.
  4. Exact vs approximate: larger generated boards. Fast B&B under a time limit
     against greedy and beam search ("exact on small boards, approximate on large").

Runs are spread over several worker processes (one run per process at a time), so
the whole thing takes ~10-15 minutes on 4 cores.

Run:  python3 run_experiments.py [--workers N]
"""

import csv
import glob
import os
import platform
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from math import comb

from horse_solver import (Puzzle, SearchLimit, astar, beam_search, beam_then_bnb,
                          branch_and_bound, branch_and_bound_fast, brute_force, dfs,
                          generate_puzzle, greedy, ucs)

OUT = "results"
CORRECTNESS_CONFIGS = [(5, 2), (6, 3), (6, 4), (7, 3)]   # (board size, k)
CORRECTNESS_SEEDS = range(50)
SCALING_CONFIGS = [(6, 3), (7, 3), (8, 4), (9, 5), (10, 6)]
SCALING_SEEDS = range(20)
APPROX_CONFIGS = [(8, 4), (10, 6), (12, 7), (14, 8), (16, 9)]
APPROX_SEEDS = range(10)
BRUTE_FORCE_MAX_SETS = 200_000   # skip brute force when it would test more wall sets than this
MAX_NODES = 1_000_000            # generated boards: stop a search after this many states
SMALL_TIME_LIMIT = 30            # generated boards (sections 1-2): seconds per run
REAL_TIME_LIMIT = 60             # real puzzles: seconds per run
APPROX_TIME_LIMIT = 20           # section 4: seconds per exact run
WORKERS = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv \
    else min(4, os.cpu_count() or 1)

# name -> function(puzzle, max_nodes, time_limit) returning (score, walls, states expanded)
ALGORITHMS = {
    "dfs": dfs,
    "bnb": lambda p, max_nodes=None, time_limit=None:
        branch_and_bound(p, False, max_nodes, time_limit),
    "bnb_mincut": lambda p, max_nodes=None, time_limit=None:
        branch_and_bound(p, True, max_nodes, time_limit),
    "ucs": ucs,
    "astar": astar,
    "bnb_fast": branch_and_bound_fast,
    "beam_bnb": beam_then_bnb,
    "greedy": greedy,
    "beam": beam_search,
}
LABELS = {"dfs": "DFS", "bnb": "B&B", "bnb_mincut": "B&B + min-cut", "ucs": "UCS",
          "astar": "A*", "bnb_fast": "Fast B&B", "beam_bnb": "Beam + fast B&B",
          "greedy": "Greedy", "beam": "Beam (w=50)"}
EXACT = ["dfs", "bnb", "bnb_mincut", "ucs", "astar", "bnb_fast", "beam_bnb"]
APPROX = ["greedy", "beam"]
SCALING_ALGOS = ["dfs", "bnb", "bnb_mincut", "ucs", "astar", "bnb_fast", "greedy", "beam"]


def brute_force_sets(p):
    """How many wall sets brute force would try."""
    return sum(comb(len(p.grass), n) for n in range(p.k + 1))


def run_one(job):
    """Worker: job = (key, puzzle, algorithm name, max_nodes, time_limit).
    Returns (key, name, result dict). If a limit was hit, finished is False and score
    is the best found so far (None if there was none)."""
    key, p, name, max_nodes, time_limit = job
    t = time.perf_counter()
    if name == "bf":
        score, _ = brute_force(p)
        return key, name, {"score": score, "time": time.perf_counter() - t,
                           "nodes": brute_force_sets(p), "finished": True}
    try:
        score, _, nodes = ALGORITHMS[name](p, max_nodes=max_nodes, time_limit=time_limit)
        finished = True
    except SearchLimit as e:
        nodes, score = e.args
        finished = False
    return key, name, {"score": score, "time": time.perf_counter() - t,
                       "nodes": nodes, "finished": finished}


def run_all(pool, jobs, label):
    """Run jobs in parallel, biggest boards first. Returns {(key, name): result}."""
    jobs = sorted(jobs, key=lambda j: -len(j[1].grass))
    out, t = {}, time.perf_counter()
    for i, (key, name, res) in enumerate(pool.map(run_one, jobs, chunksize=1), 1):
        out[(key, name)] = res
        if i % max(1, len(jobs) // 10) == 0 or i == len(jobs):
            print(f"  {label}: {i}/{len(jobs)} runs ({time.perf_counter() - t:.0f}s)",
                  flush=True)
    return out


def write_csv(name, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


# ---------- 1. correctness ----------

def correctness(pool):
    boards = {}
    for size, k in CORRECTNESS_CONFIGS:
        for seed in CORRECTNESS_SEEDS:
            p = generate_puzzle(size, size, k, seed)
            if brute_force_sets(p) <= BRUTE_FORCE_MAX_SETS:
                boards[(size, k, seed)] = p
    algos = EXACT + APPROX
    jobs = [(key, p, name, MAX_NODES, SMALL_TIME_LIMIT)
            for key, p in boards.items() for name in ["bf"] + algos]
    res = run_all(pool, jobs, "correctness")
    rows = []
    for (size, k, seed), p in boards.items():
        bf = res[((size, k, seed), "bf")]["score"]
        row = {"size": size, "k": k, "seed": seed, "grass": len(p.grass), "brute_force": bf}
        for name in algos:
            r = res[((size, k, seed), name)]
            row[name] = r["score"] if r["finished"] else None
            row[f"{name}_ok"] = row[name] == bf
        rows.append(row)
    return rows


# ---------- 2. scaling ----------

def scaling(pool):
    boards = {(size, k, seed): generate_puzzle(size, size, k, seed)
              for size, k in SCALING_CONFIGS for seed in SCALING_SEEDS}
    jobs = [(key, p, name, MAX_NODES, SMALL_TIME_LIMIT)
            for key, p in boards.items() for name in SCALING_ALGOS]
    jobs += [(key, p, "bf", None, None) for key, p in boards.items()
             if brute_force_sets(p) <= BRUTE_FORCE_MAX_SETS]
    res = run_all(pool, jobs, "scaling")
    rows = []
    for key, p in boards.items():
        size, k, seed = key
        row = {"size": size, "k": k, "seed": seed, "grass": len(p.grass),
               "bf_sets": brute_force_sets(p), "bf_score": "", "bf_time": ""}
        if (key, "bf") in res:
            row["bf_score"] = res[(key, "bf")]["score"]
            row["bf_time"] = res[(key, "bf")]["time"]
        for name in SCALING_ALGOS:
            r = res[(key, name)]
            row.update({f"{name}_score": r["score"] if r["finished"] else None,
                        f"{name}_time": r["time"], f"{name}_nodes": r["nodes"],
                        f"{name}_finished": r["finished"]})
        rows.append(row)
    return rows


# ---------- 3. real puzzles ----------

def real_puzzles(pool):
    puzzles = {os.path.basename(path): Puzzle.load(path)
               for path in sorted(glob.glob("puzzles/*.json"))}
    algos = EXACT + APPROX
    jobs = [(f, p, name, None, REAL_TIME_LIMIT) for f, p in puzzles.items() for name in algos]
    res = run_all(pool, jobs, "real puzzles")
    rows = []
    for f, p in puzzles.items():
        for name in algos:
            r = res[(f, name)]
            rows.append({"file": f, "name": p.name, "size": f"{p.w}x{p.h}",
                         "grass": len(p.grass), "k": p.k, "bonus": p.bonus or "",
                         "optimal": p.optimal, "algorithm": name,
                         "kind": "exact" if name in EXACT else "approx",
                         "score": r["score"], "finished": r["finished"],
                         "time": r["time"], "nodes": r["nodes"]})
    return rows


# ---------- 4. exact vs approximate on larger boards ----------

def approx(pool):
    boards = {(size, k, seed): generate_puzzle(size, size, k, seed)
              for size, k in APPROX_CONFIGS for seed in APPROX_SEEDS}
    algos = ["bnb_fast", "greedy", "beam"]
    jobs = [(key, p, name, None, APPROX_TIME_LIMIT) for key, p in boards.items()
            for name in algos]
    res = run_all(pool, jobs, "exact vs approximate")
    rows = []
    for key, p in boards.items():
        size, k, seed = key
        # best known: the exact score if B&B finished, else the best any method found
        exact = res[(key, "bnb_fast")]
        best = (exact["score"] or 0) if exact["finished"] else \
            max(res[(key, n)]["score"] or 0 for n in algos)
        row = {"size": size, "k": k, "seed": seed, "grass": len(p.grass),
               "best_known": best, "best_is_optimal": exact["finished"]}
        for name in algos:
            r = res[(key, name)]
            row.update({f"{name}_score": r["score"] or 0, f"{name}_time": r["time"],
                        f"{name}_finished": r["finished"],
                        f"{name}_ratio": (r["score"] or 0) / best if best else 1.0})
        rows.append(row)
    return rows


# ---------- summary ----------

def fmt_score(score, finished):
    s = "none" if score is None else str(score)
    if not finished:
        s += " (limit)"
    return s


def summarize(corr, scal, real, appr, elapsed):
    md = [f"# Experiment results ({date.today()})", "",
          f"Python {platform.python_version()} on {platform.system()} {platform.machine()}, "
          f"{WORKERS} runs in parallel (one per process). Times are wall-clock seconds from "
          "a single run, so expect some noise. \"Nodes\" = states expanded. "
          f"Total experiment time: {elapsed / 60:.1f} min.", "",
          "Limits: generated boards in sections 1-2 stop after "
          f"{MAX_NODES:,} nodes or {SMALL_TIME_LIMIT} s; real puzzles after {REAL_TIME_LIMIT} s; "
          f"section 4 gives fast B&B {APPROX_TIME_LIMIT} s per board.", "",
          "Algorithms: DFS, B&B, B&B + min-cut, UCS and A* are the original exact searches. "
          "Fast B&B adds duplicate-free branching, forbidden cells in the min cut, the "
          "region-minus-border bound and integer arrays. Beam (w=50) is approximate: it keeps "
          "the 50 best partial wall sets per depth, scoring each by completing it with the "
          "largest-region minimum cut. Greedy is beam with width 1. Beam + fast B&B seeds the "
          "exact search with the beam answer.", ""]

    algos = EXACT + APPROX
    md += ["## 1. Correctness against brute force", "",
           "Number of puzzles where each algorithm found the same score as brute force. "
           "Greedy and beam are approximate, so misses there are expected.", ""]
    trows = []
    for size, k in CORRECTNESS_CONFIGS:
        g = [r for r in corr if (r["size"], r["k"]) == (size, k)]
        if g:
            trows.append([f"{size}x{size}", k, len(g)]
                         + [sum(r[f"{n}_ok"] for r in g) for n in algos])
    md += [md_table(["Board", "k", "Puzzles"] + [LABELS[n] for n in algos], trows), ""]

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
            f"{statistics.mean(r[f'{n}_time'] for r in g):.4f}" for n in SCALING_ALGOS])
        node_rows.append(head + [
            f"{statistics.mean(r[f'{n}_nodes'] for r in g):,.0f}" for n in SCALING_ALGOS])
    md += ["### Time (seconds)", "",
           md_table(["Board", "k", "Puzzles", "Grass", "Brute force"]
                    + [LABELS[n] for n in SCALING_ALGOS], time_rows), "",
           "### States expanded", "",
           md_table(["Board", "k", "Puzzles", "Grass"]
                    + [LABELS[n] for n in SCALING_ALGOS], node_rows), ""]
    exact_scal = [n for n in SCALING_ALGOS if n in EXACT]
    agree = sum(len({r[f"{n}_score"] for n in exact_scal}) == 1 for r in scal)
    md += [f"All exact algorithms found the same score on {agree} of {len(scal)} "
           "scaling boards (a run that hit a limit counts as a disagreement).", ""]
    for n in APPROX:
        hits = sum(r[f"{n}_score"] == r["bnb_fast_score"] for r in scal
                   if r["bnb_fast_finished"])
        solved = sum(1 for r in scal if r["bnb_fast_finished"])
        md += [f"{LABELS[n]} found the optimal score on {hits} of {solved} scaling boards.", ""]

    md += ["## 3. Real enclose.horse puzzles", "",
           f"Every algorithm gets {REAL_TIME_LIMIT} s per puzzle. When an exact search hits the "
           "limit, Score is the best enclosure it had found by then (\"none\" if it had found "
           "none), marked \"limit\". % of optimal compares that score with the site's optimal.",
           ""]
    trows = []
    for r in real:
        pct = f"{100 * (r['score'] or 0) / r['optimal']:.0f}%" if r["optimal"] else "-"
        trows.append([r["name"], r["size"], r["grass"], r["k"], r["optimal"],
                      LABELS[r["algorithm"]], fmt_score(r["score"], r["finished"]), pct,
                      f"{r['time']:.2f}", f"{r['nodes']:,}"])
    md += [md_table(["Puzzle", "Size", "Grass", "k", "Site optimal", "Algorithm", "Score",
                     "% of optimal", "Seconds", "Nodes"], trows), ""]

    md += ["## 4. Exact vs approximate on larger boards", "",
           f"{len(APPROX_SEEDS)} generated boards per size. Fast B&B gets {APPROX_TIME_LIMIT} s; "
           "\"Proven\" counts boards where it finished, so its score is optimal. Score ratios "
           "are against the best known score: the optimum where B&B finished, otherwise the "
           "best any of the three methods found (so ratios there are optimistic).", ""]
    trows = []
    for size, k in APPROX_CONFIGS:
        g = [r for r in appr if (r["size"], r["k"]) == (size, k)]
        proven = sum(r["best_is_optimal"] for r in g)
        cells = [f"{size}x{size}", k, f"{statistics.mean(r['grass'] for r in g):.0f}",
                 f"{proven}/{len(g)}"]
        for n in ["bnb_fast", "greedy", "beam"]:
            cells += [f"{statistics.mean(r[f'{n}_ratio'] for r in g):.3f}",
                      f"{statistics.median(r[f'{n}_time'] for r in g):.3f}"]
        cells.append(f"{sum(r['beam_ratio'] == 1 for r in g)}/{len(g)}")
        trows.append(cells)
    md += [md_table(["Board", "k", "Grass", "Proven", "Fast B&B ratio", "Fast B&B s (median)",
                     "Greedy ratio", "Greedy s", "Beam ratio", "Beam s",
                     "Beam = best known"], trows), ""]
    return "\n".join(md)


if __name__ == "__main__":
    sys.setrecursionlimit(10_000)
    os.makedirs(OUT, exist_ok=True)
    start = time.perf_counter()
    print(f"Using {WORKERS} worker processes", flush=True)
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        print("1/4 correctness...", flush=True)
        corr = correctness(pool)
        print("2/4 scaling...", flush=True)
        scal = scaling(pool)
        print("3/4 real puzzles...", flush=True)
        real = real_puzzles(pool)
        print("4/4 exact vs approximate...", flush=True)
        appr = approx(pool)
    write_csv("correctness.csv", corr)
    write_csv("scaling.csv", scal)
    if real:
        write_csv("real_puzzles.csv", real)
    write_csv("approx.csv", appr)
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write(summarize(corr, scal, real, appr, time.perf_counter() - start))
    print(f"\nWrote {OUT}/summary.md and CSVs in {(time.perf_counter() - start) / 60:.1f} min")
