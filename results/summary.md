# Experiment results (2026-12-11)

Python 3.14.7 on Darwin arm64. Times are wall-clock seconds from a single run.

## 1. Correctness against brute force

| Board | k | Puzzles | B&B matches | B&B + min-cut matches |
|---|---|---|---|---|
| 5x5 | 2 | 50 | 50 | 50 |
| 6x6 | 3 | 50 | 50 | 50 |
| 6x6 | 4 | 50 | 50 | 50 |
| 7x7 | 3 | 50 | 50 | 50 |

## 2. Scaling (mean over seeds)

Brute force is skipped when it would test more than 200,000 wall sets.

| Board | k | Puzzles | Grass | Brute force s | B&B s | B&B + min-cut s | B&B nodes | B&B + min-cut nodes | Scores agree |
|---|---|---|---|---|---|---|---|---|---|
| 6x6 | 3 | 20 | 23.4 | 0.0234 (20 run) | 0.0002 | 0.0003 | 14 | 10 | 20 |
| 7x7 | 3 | 20 | 32.8 | 0.0937 (20 run) | 0.0003 | 0.0005 | 18 | 15 | 20 |
| 8x8 | 4 | 20 | 43.7 | 2.5724 (16 run) | 0.0024 | 0.0035 | 128 | 100 | 20 |
| 9x9 | 5 | 20 | 55.2 | skipped | 0.0181 | 0.0270 | 928 | 795 | 20 |
| 10x10 | 6 | 20 | 68.0 | skipped | 0.1185 | 0.1588 | 4,549 | 3,827 | 20 |

## 3. Real enclose.horse puzzles

| Puzzle | Size | Grass | k | Bonus | Site optimal | B&B score | B&B s | B&B nodes | Min-cut score | Min-cut s | Min-cut nodes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mini Tetrominos III | 11x10 | 69 | 8 | costlywalls | 28 | 28 | 33.12 | 1,323,508 | 28 | 41.88 | 1,192,405 |
