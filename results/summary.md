# Experiment results (2026-12-18)

Python 3.14.7 on Darwin arm64, 4 runs in parallel (one per process). Times are wall-clock seconds from a single run, so expect some noise. "Nodes" = states expanded. Total experiment time: 9.3 min.

Limits: generated boards in sections 1-2 stop after 1,000,000 nodes or 30 s; real puzzles after 60 s; section 4 gives fast B&B 20 s per board.

Algorithms: DFS, B&B, B&B + min-cut, UCS and A* are the original exact searches. Fast B&B adds duplicate-free branching, forbidden cells in the min cut, the region-minus-border bound and integer arrays. Beam (w=50) is approximate: it keeps the 50 best partial wall sets per depth, scoring each by completing it with the largest-region minimum cut. Greedy is beam with width 1. Beam + fast B&B seeds the exact search with the beam answer.

## 1. Correctness against brute force

Number of puzzles where each algorithm found the same score as brute force. Greedy and beam are approximate, so misses there are expected.

| Board | k | Puzzles | DFS | B&B | B&B + min-cut | UCS | A* | Fast B&B | Beam + fast B&B | Greedy | Beam (w=50) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 5x5 | 2 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 |
| 6x6 | 3 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 |
| 6x6 | 4 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 37 | 50 |
| 7x7 | 3 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 46 | 50 |

## 2. Scaling (mean over seeds)

Brute force is skipped when it would test more than 200,000 wall sets; its mean covers only the boards it ran on.

### Time (seconds)

| Board | k | Puzzles | Grass | Brute force | DFS | B&B | B&B + min-cut | UCS | A* | Fast B&B | Greedy | Beam (w=50) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6x6 | 3 | 20 | 23.4 | 0.0311 (20 run) | 0.0002 | 0.0002 | 0.0005 | 0.0004 | 0.0004 | 0.0002 | 0.0002 | 0.0002 |
| 7x7 | 3 | 20 | 32.8 | 0.1155 (20 run) | 0.0003 | 0.0003 | 0.0006 | 0.0006 | 0.0006 | 0.0002 | 0.0003 | 0.0003 |
| 8x8 | 4 | 20 | 43.7 | 3.1942 (16 run) | 0.0029 | 0.0029 | 0.0043 | 0.0053 | 0.0054 | 0.0009 | 0.0006 | 0.0016 |
| 9x9 | 5 | 20 | 55.2 | skipped | 0.0239 | 0.0220 | 0.0355 | 0.0393 | 0.0374 | 0.0054 | 0.0010 | 0.0082 |
| 10x10 | 6 | 20 | 68.0 | skipped | 0.1241 | 0.1205 | 0.1631 | 0.2121 | 0.2014 | 0.0229 | 0.0014 | 0.0179 |

### States expanded

| Board | k | Puzzles | Grass | DFS | B&B | B&B + min-cut | UCS | A* | Fast B&B | Greedy | Beam (w=50) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6x6 | 3 | 20 | 23.4 | 14 | 14 | 10 | 11 | 11 | 10 | 6 | 10 |
| 7x7 | 3 | 20 | 32.8 | 18 | 18 | 15 | 14 | 13 | 14 | 7 | 14 |
| 8x8 | 4 | 20 | 43.7 | 128 | 128 | 100 | 88 | 78 | 76 | 14 | 90 |
| 9x9 | 5 | 20 | 55.2 | 968 | 928 | 795 | 527 | 459 | 471 | 20 | 369 |
| 10x10 | 6 | 20 | 68.0 | 4,793 | 4,549 | 3,827 | 2,500 | 2,003 | 1,899 | 24 | 559 |

All exact algorithms found the same score on 100 of 100 scaling boards (a run that hit a limit counts as a disagreement).

Greedy found the optimal score on 71 of 100 scaling boards.

Beam (w=50) found the optimal score on 98 of 100 scaling boards.

## 3. Real enclose.horse puzzles

Every algorithm gets 60 s per puzzle. When an exact search hits the limit, Score is the best enclosure it had found by then ("none" if it had found none), marked "limit". % of optimal compares that score with the site's optimal.

| Puzzle | Size | Grass | k | Site optimal | Algorithm | Score | % of optimal | Seconds | Nodes |
|---|---|---|---|---|---|---|---|---|---|
| Inspiration | 19x15 | 170 | 10 | 68 | DFS | 1 (limit) | 1% | 60.19 | 369,728 |
| Inspiration | 19x15 | 170 | 10 | 68 | B&B | 36 (limit) | 53% | 60.00 | 540,608 |
| Inspiration | 19x15 | 170 | 10 | 68 | B&B + min-cut | 36 (limit) | 53% | 60.00 | 468,544 |
| Inspiration | 19x15 | 170 | 10 | 68 | UCS | none (limit) | 0% | 60.17 | 40,000 |
| Inspiration | 19x15 | 170 | 10 | 68 | A* | none (limit) | 0% | 60.18 | 40,960 |
| Inspiration | 19x15 | 170 | 10 | 68 | Fast B&B | 52 (limit) | 76% | 60.00 | 935,616 |
| Inspiration | 19x15 | 170 | 10 | 68 | Beam + fast B&B | 68 (limit) | 100% | 60.00 | 899,759 |
| Inspiration | 19x15 | 170 | 10 | 68 | Greedy | 1 | 1% | 0.05 | 103 |
| Inspiration | 19x15 | 170 | 10 | 68 | Beam (w=50) | 68 | 100% | 1.51 | 4,399 |
| Classic | 16x18 | 171 | 11 | 91 | DFS | 10 (limit) | 11% | 60.39 | 381,888 |
| Classic | 16x18 | 171 | 11 | 91 | B&B | 61 (limit) | 67% | 60.00 | 683,648 |
| Classic | 16x18 | 171 | 11 | 91 | B&B + min-cut | 61 (limit) | 67% | 60.00 | 557,824 |
| Classic | 16x18 | 171 | 11 | 91 | UCS | none (limit) | 0% | 60.31 | 37,312 |
| Classic | 16x18 | 171 | 11 | 91 | A* | none (limit) | 0% | 60.20 | 32,768 |
| Classic | 16x18 | 171 | 11 | 91 | Fast B&B | 68 (limit) | 75% | 60.00 | 681,024 |
| Classic | 16x18 | 171 | 11 | 91 | Beam + fast B&B | 73 (limit) | 80% | 60.00 | 661,935 |
| Classic | 16x18 | 171 | 11 | 91 | Greedy | 48 | 53% | 0.06 | 123 |
| Classic | 16x18 | 171 | 11 | 91 | Beam (w=50) | 73 | 80% | 2.08 | 5,551 |
| Classic II | 16x16 | 147 | 10 | 87 | DFS | 66 (limit) | 76% | 60.21 | 419,136 |
| Classic II | 16x16 | 147 | 10 | 87 | B&B | 39 (limit) | 45% | 60.00 | 695,744 |
| Classic II | 16x16 | 147 | 10 | 87 | B&B + min-cut | 39 (limit) | 45% | 60.00 | 572,544 |
| Classic II | 16x16 | 147 | 10 | 87 | UCS | none (limit) | 0% | 60.16 | 35,648 |
| Classic II | 16x16 | 147 | 10 | 87 | A* | none (limit) | 0% | 60.16 | 38,848 |
| Classic II | 16x16 | 147 | 10 | 87 | Fast B&B | 75 (limit) | 86% | 60.00 | 864,896 |
| Classic II | 16x16 | 147 | 10 | 87 | Beam + fast B&B | 75 (limit) | 86% | 60.01 | 840,374 |
| Classic II | 16x16 | 147 | 10 | 87 | Greedy | 56 | 64% | 0.04 | 117 |
| Classic II | 16x16 | 147 | 10 | 87 | Beam (w=50) | 70 | 80% | 1.53 | 5,046 |
| Squiggly | 12x12 | 81 | 9 | 46 | DFS | 46 (limit) | 100% | 62.11 | 1,822,720 |
| Squiggly | 12x12 | 81 | 9 | 46 | B&B | 45 (limit) | 98% | 60.01 | 1,487,680 |
| Squiggly | 12x12 | 81 | 9 | 46 | B&B + min-cut | 43 (limit) | 93% | 60.01 | 939,264 |
| Squiggly | 12x12 | 81 | 9 | 46 | UCS | none (limit) | 0% | 60.81 | 223,936 |
| Squiggly | 12x12 | 81 | 9 | 46 | A* | 46 | 100% | 46.90 | 156,224 |
| Squiggly | 12x12 | 81 | 9 | 46 | Fast B&B | 46 | 100% | 3.45 | 205,821 |
| Squiggly | 12x12 | 81 | 9 | 46 | Beam + fast B&B | 46 | 100% | 3.43 | 202,483 |
| Squiggly | 12x12 | 81 | 9 | 46 | Greedy | 25 | 54% | 0.01 | 68 |
| Squiggly | 12x12 | 81 | 9 | 46 | Beam (w=50) | 45 | 98% | 0.12 | 2,234 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | DFS | 28 | 100% | 51.32 | 1,360,438 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | B&B | 28 | 100% | 49.06 | 1,323,508 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | B&B + min-cut | 28 | 100% | 59.50 | 1,192,405 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | UCS | none (limit) | 0% | 60.40 | 419,072 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | A* | none (limit) | 0% | 60.39 | 403,968 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | Fast B&B | 28 | 100% | 7.85 | 653,639 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | Beam + fast B&B | 28 | 100% | 7.98 | 655,815 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | Greedy | 16 | 57% | 0.01 | 56 |
| Mini Tetrominos III | 11x10 | 69 | 8 | 28 | Beam (w=50) | 27 | 96% | 0.14 | 2,525 |

## 4. Exact vs approximate on larger boards

10 generated boards per size. Fast B&B gets 20 s; "Proven" counts boards where it finished, so its score is optimal. Score ratios are against the best known score: the optimum where B&B finished, otherwise the best any of the three methods found (so ratios there are optimistic).

| Board | k | Grass | Proven | Fast B&B ratio | Fast B&B s (median) | Greedy ratio | Greedy s | Beam ratio | Beam s | Beam = best known |
|---|---|---|---|---|---|---|---|---|---|---|
| 8x8 | 4 | 44 | 10/10 | 1.000 | 0.001 | 0.961 | 0.001 | 1.000 | 0.001 | 10/10 |
| 10x10 | 6 | 70 | 10/10 | 1.000 | 0.015 | 0.717 | 0.002 | 1.000 | 0.024 | 10/10 |
| 12x12 | 7 | 99 | 10/10 | 1.000 | 0.302 | 0.653 | 0.004 | 0.945 | 0.128 | 5/10 |
| 14x14 | 8 | 135 | 9/10 | 1.000 | 0.165 | 0.803 | 0.005 | 0.920 | 0.166 | 6/10 |
| 16x16 | 9 | 177 | 5/10 | 0.997 | 17.267 | 0.569 | 0.017 | 0.824 | 0.494 | 3/10 |
