"""
Starter solver for enclose.horse.

Puzzle file format (plain text):
    first line: the wall budget k
    remaining lines: the grid
        .  grass (walls can go here)
        ~  water (horse can't cross, walls can't go here)
        H  the horse (standing on grass)

Run:  python3 horse_solver.py puzzle.txt
"""

import heapq
import itertools
import json
import sys
import time
from collections import deque
from itertools import combinations
import random

GRASS, WATER, HORSE = ".", "~", "H"
DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]  

class Puzzle:
    def __init__(self, grid, k):
        self.grid = grid
        self.k = k
        self.h = len(grid)
        self.w = len(grid[0])
        self.horse = next((r, c) for r in range(self.h) for c in range(self.w)
                          if grid[r][c] == HORSE)
        self.grass = {(r, c) for r in range(self.h) for c in range(self.w)
                      if grid[r][c] == GRASS}
        self.name = self.optimal = self.bonus = None  # set when loaded from JSON

    @staticmethod
    def load(path):
        """Load a .txt puzzle, or a .json response saved from the enclose.horse API."""
        if path.endswith(".json"):
            return Puzzle.load_json(path)
        with open(path) as f:
            lines = [ln.rstrip("\n") for ln in f if ln.strip()]
        return Puzzle(lines[1:], int(lines[0]))

    @staticmethod
    def load_json(path):
        with open(path) as f:
            data = json.load(f)
        grid = [row for row in data["map"].split("\n") if row]
        unknown = set("".join(grid)) - {GRASS, WATER, HORSE}
        if unknown:
            raise ValueError(f"{path}: unsupported tiles {sorted(unknown)} "
                             "(cherries/apples/portals aren't modelled yet)")
        p = Puzzle(grid, data["budget"])
        p.name = data.get("name")
        p.optimal = data.get("optimalScore")
        p.bonus = data.get("bonusType") if data.get("hasBonus") else None
        return p

    def on_border(self, cell):
        r, c = cell
        return r == 0 or c == 0 or r == self.h - 1 or c == self.w - 1

    def passable(self, cell, walls):
        r, c = cell
        return (0 <= r < self.h and 0 <= c < self.w
                and self.grid[r][c] != WATER and cell not in walls)

def generate_puzzle(width, height, k, seed):
    water_prob=0.3
    rng = random.Random(seed)
    while True:
        grid = [[WATER if rng.random() < water_prob else GRASS 
                 for _ in range(width)] for _ in range(height)]
        inside = [(row, column) for row in range(1, height - 1) for column in range(1, width - 1) 
                  if grid[row][column] == GRASS]
        if not inside:
            continue
        row,column = rng.choice(inside)
        grid[row][column] = HORSE
        puzzle = Puzzle(["".join(r) for r in grid], k)
        _, escaped = reachable(puzzle, set())
        if escaped:                    
            return puzzle

def reachable(p, walls):
    """Return (region, escaped). escaped=True if the horse can reach the border."""
    seen = {p.horse}
    queue = deque([p.horse])
    escaped = False
    while queue:
        cell = queue.popleft()
        if p.on_border(cell):
            escaped = True
        for dr, dc in DIRS:
            nxt = (cell[0] + dr, cell[1] + dc)
            if nxt not in seen and p.passable(nxt, walls):
                seen.add(nxt)
                queue.append(nxt)
    return seen, escaped


def escape_path(p, walls):
    """Shortest path from the horse to the border (BFS), or None if enclosed."""
    parent = {p.horse: None}
    queue = deque([p.horse])
    while queue:
        cell = queue.popleft()
        if p.on_border(cell):
            path = []
            while cell is not None:
                path.append(cell)
                cell = parent[cell]
            return path[::-1]
        for dr, dc in DIRS:
            nxt = (cell[0] + dr, cell[1] + dc)
            if nxt not in parent and p.passable(nxt, walls):
                parent[nxt] = cell
                queue.append(nxt)
    return None

def brute_force(p):
    best_score, best_walls = 0, None
    for n in range(p.k + 1):
        for walls in combinations(sorted(p.grass), n):
            region, escaped = reachable(p, set(walls))
            if not escaped and len(region) > best_score:
                best_score, best_walls = len(region), set(walls)
    return best_score, best_walls

def branch_and_bound(p, use_mincut=True, max_nodes=None):
    """
    Key ideas:
      * Adding a wall can only shrink the horse's region, so the current region size
        is an upper bound on any completion -> prune if it can't beat the best so far.
      * Any valid solution must block EVERY escape route, so it must put a wall on
        this particular shortest escape path. Branching only on those cells is
        complete and keeps the branching factor small.
    """
    best = {"score": 0, "walls": None, "nodes": 0}
    visited = set()

    def search(walls):
        key = frozenset(walls)
        if key in visited:
            return
        visited.add(key)
        best["nodes"] += 1
        if max_nodes and best["nodes"] > max_nodes:
            raise SearchLimit(best["nodes"], best["score"] or None)

        region, escaped = reachable(p, walls)
        if len(region) <= best["score"]:        # bound: can't beat the best
            return
        if not escaped:                          # valid enclosure
            best["score"], best["walls"] = len(region), set(walls)
            return                               # more walls can only shrink it
        if len(walls) == p.k:                    # out of walls, horse still escapes
            return

        if use_mincut and min_cut_exceeds(p, walls, p.k - len(walls)):
            return

        path = escape_path(p, walls)
        for cell in path:
            if cell in p.grass:                  # can't wall water or the horse
                search(walls | {cell})

    search(frozenset())
    return best["score"], best["walls"], best["nodes"]

def min_cut_exceeds(p, walls, limit):
    INF = float("inf")
    """True if more than `limit` walls are needed to cut the horse off from the border."""
    if p.on_border(p.horse):
        return True
    SOURCE, SINK = ("out", p.horse), "SINK"
    flow = {}

    def open_neighbours(cell):
        for dr, dc in DIRS:
            nxt = (cell[0] + dr, cell[1] + dc)
            if p.passable(nxt, walls):
                yield nxt

    def capacity(a, b):
        if b == SINK:
            return INF if p.on_border(a[1]) else 0
        if a[0] == "in" and b[0] == "out" and a[1] == b[1]:
            return 1                     # walling this cell costs 1
        if a[0] == "out" and b[0] == "in" and a[1] != b[1]:
            return INF                   # moving between adjacent cells
        return 0                         # reverse edge (only usable to undo flow)

    def residual_edges(node):
        kind, cell = node
        if kind == "in":
            yield ("out", cell)
            for n in open_neighbours(cell):
                yield ("out", n)         # undo flow n -> cell
        else:
            yield ("in", cell)           # undo flow through this cell
            for n in open_neighbours(cell):
                yield ("in", n)
            if p.on_border(cell):
                yield SINK

    for _ in range(limit + 1):           # each augmenting path = one more disjoint escape route
        parent = {SOURCE: None}
        queue = deque([SOURCE])
        while queue and SINK not in parent:
            node = queue.popleft()
            for nxt in residual_edges(node):
                if nxt not in parent and capacity(node, nxt) - flow.get((node, nxt), 0) > 0:
                    parent[nxt] = node
                    queue.append(nxt)
        if SINK not in parent:
            return False                 # max flow (= min cut) <= limit
        node = SINK
        while parent[node] is not None:
            prev = parent[node]
            flow[(prev, node)] = flow.get((prev, node), 0) + 1
            flow[(node, prev)] = flow.get((node, prev), 0) - 1
            node = prev
    return True                          # found limit+1 disjoint escape routes


# ---------- Faster branch and bound ----------
#
# Same search as branch_and_bound, with four speedups:
#   1. No duplicate states. When branching on path cells c1..cm, branch i walls ci
#      and FORBIDS walling c1..c(i-1) for the rest of that subtree. Every wall set is
#      generated at most once, so the visited set is gone.
#   2. Forbidden cells get infinite capacity in the min cut, which makes pruning much
#      stronger deeper in the tree.
#   3. Tighter bound: reachable border cells can never be in the final enclosure, so
#      the best possible score is |region| - |reachable border cells|.
#   4. Branch on the escape path with the FEWEST wallable cells (0-1 BFS), and work on
#      flat integer arrays instead of (r, c) tuples and sets.

def branch_and_bound_fast(p, max_nodes=None):
    h, w = p.h, p.w
    n = h * w
    horse = p.horse[0] * w + p.horse[1]
    open_ = [p.grid[i // w][i % w] != WATER for i in range(n)]
    grass = [p.grid[i // w][i % w] == GRASS for i in range(n)]
    border = [p.on_border((i // w, i % w)) for i in range(n)]
    nbrs = []
    for i in range(n):
        r, c = divmod(i, w)
        nbrs.append([(r + dr) * w + (c + dc) for dr, dc in DIRS
                     if 0 <= r + dr < h and 0 <= c + dc < w and open_[(r + dr) * w + (c + dc)]])

    wall = bytearray(n)       # 1 = wall placed
    forbid = bytearray(n)     # 1 = must stay open in this subtree
    best = {"score": 0, "walls": None, "nodes": 0}
    BIG = 1 << 30

    def flood():
        """(region size, number of border cells reached)."""
        seen = bytearray(n)
        seen[horse] = 1
        stack = [horse]
        size = nb = 0
        while stack:
            i = stack.pop()
            size += 1
            nb += border[i]
            for j in nbrs[i]:
                if not seen[j] and not wall[j]:
                    seen[j] = 1
                    stack.append(j)
        return size, nb

    def cheapest_path():
        """Wallable cells on an escape path using as few wallable cells as possible
        (0-1 BFS). Returned nearest-the-border first."""
        dist = [BIG] * n
        parent = [-1] * n
        dist[horse] = 0
        dq = deque([horse])
        while dq:
            i = dq.popleft()
            if border[i]:
                out = []
                while i != -1:
                    if grass[i] and not forbid[i]:
                        out.append(i)
                    i = parent[i]
                return out
            d = dist[i]
            for j in nbrs[i]:
                if wall[j]:
                    continue
                cost = 1 if (grass[j] and not forbid[j]) else 0
                if d + cost < dist[j]:
                    dist[j] = d + cost
                    parent[j] = i
                    (dq.appendleft if cost == 0 else dq.append)(j)
        return []

    def cut_exceeds(limit):
        """True if more than `limit` walls are needed to separate horse from border.
        Node-split max flow: node 2i = in, 2i+1 = out, sink = 2n."""
        if border[horse]:
            return True
        node_cap = [1 if (grass[i] and not forbid[i]) else BIG for i in range(n)]
        node_flow = [0] * n
        edge_flow = {}            # (i, j) -> flow on out_i -> in_j
        sink = 2 * n
        src = 2 * horse + 1
        for _ in range(limit + 1):
            parent = {src: -1}
            q = deque([src])
            found = False
            while q and not found:
                u = q.popleft()
                i = u >> 1
                if u & 1:                                    # out_i
                    if border[i]:
                        parent[sink] = u
                        found = True
                        break
                    if node_flow[i] > 0 and (u - 1) not in parent:
                        parent[u - 1] = u                    # undo flow through i
                        q.append(u - 1)
                    for j in nbrs[i]:
                        v = 2 * j
                        if not wall[j] and v not in parent:
                            parent[v] = u
                            q.append(v)
                else:                                        # in_i
                    if node_flow[i] < node_cap[i] and (u + 1) not in parent:
                        parent[u + 1] = u
                        q.append(u + 1)
                    for j in nbrs[i]:
                        v = 2 * j + 1
                        if v not in parent and edge_flow.get((j, i), 0) > 0:
                            parent[v] = u                    # undo flow out_j -> in_i
                            q.append(v)
            if not found:
                return False
            v = sink
            while parent[v] != -1:
                u = parent[v]
                if v != sink:
                    if u >> 1 == v >> 1:                     # in/out of the same cell
                        node_flow[u >> 1] += 1 if v & 1 else -1
                    elif u & 1:                              # out_i -> in_j (forward)
                        k = (u >> 1, v >> 1)
                        edge_flow[k] = edge_flow.get(k, 0) + 1
                    else:                                    # in_i -> out_j (undo)
                        k = (v >> 1, u >> 1)
                        edge_flow[k] -= 1
                v = u
        return True

    def search(walls_used):
        best["nodes"] += 1
        if max_nodes and best["nodes"] > max_nodes:
            raise SearchLimit(best["nodes"], best["score"] or None)
        size, nb = flood()
        if size - nb <= best["score"]:                       # bound
            return
        if nb == 0:                                          # enclosed
            best["score"] = size
            best["walls"] = {divmod(i, w) for i in range(n) if wall[i]}
            return
        remaining = p.k - walls_used
        if remaining == 0 or cut_exceeds(remaining):
            return
        path = cheapest_path()
        newly_forbidden = []
        for i in path:
            wall[i] = 1
            search(walls_used + 1)
            wall[i] = 0
            forbid[i] = 1                                    # later siblings keep i open
            newly_forbidden.append(i)
        for i in newly_forbidden:
            forbid[i] = 0

    search(0)
    return best["score"], best["walls"], best["nodes"]


# ---------- Classic search algorithms (DFS, UCS, A*) ----------
#
# Search problem:
#   state   = the set of walls placed so far (starts empty)
#   actions = wall one grass cell on the horse's current shortest escape path
#             (complete: any valid enclosure must contain one of these cells)
#   goal    = the horse can't reach the border
#   cost    = cells the horse's region loses with each wall, so a path's total cost
#             is (starting region - final region). The cheapest goal is the
#             biggest enclosure, which is what makes UCS and A* optimal here.

class SearchLimit(Exception):
    """Raised when a search expands more than max_nodes states.
    args = (states expanded, best score found so far or None)."""


def successors(p, walls):
    path = escape_path(p, walls)
    return [walls | {cell} for cell in path if cell in p.grass]


def dfs(p, max_nodes=None):
    """Exhaustive depth-first search keeping the best enclosure (no bound, unlike B&B)."""
    best_score, best_walls, nodes = 0, None, 0
    start = frozenset()
    stack, seen = [start], {start}
    while stack:
        walls = stack.pop()
        nodes += 1
        if max_nodes and nodes > max_nodes:
            raise SearchLimit(nodes, best_score or None)
        region, escaped = reachable(p, walls)
        if not escaped:
            if len(region) > best_score:
                best_score, best_walls = len(region), set(walls)
            continue                             # more walls only shrink it
        if len(walls) == p.k:
            continue
        for child in successors(p, walls):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return best_score, best_walls, nodes


def h_zero(p, region, escaped):
    return 0


def h_border(p, region, escaped):
    """Border cells the horse can still reach. None of them can stay in the final
    enclosure (each must be walled or cut off), so this never overestimates the
    remaining cost. It's also consistent: one wall can't drop it by more than the
    region shrinks."""
    if not escaped:
        return 0
    return sum(1 for cell in region if p.on_border(cell))


def best_first(p, heuristic, max_nodes=None):
    """A* with f = g + h. With h_zero this is uniform cost search."""
    start = frozenset()
    region, escaped = reachable(p, start)
    total = len(region)
    tie = itertools.count()                      # FIFO among equal f values
    frontier = [(heuristic(p, region, escaped), next(tie), start)]
    seen = {start}               # g depends only on the state, so dedupe on generation
    nodes = 0
    while frontier:
        _, _, walls = heapq.heappop(frontier)
        nodes += 1
        if max_nodes and nodes > max_nodes:
            raise SearchLimit(nodes, None)       # no enclosure found yet
        region, escaped = reachable(p, walls)
        if not escaped:                          # goal test on pop -> optimal
            return len(region), set(walls), nodes
        if len(walls) == p.k:
            continue
        for child in successors(p, walls):
            if child in seen:
                continue
            seen.add(child)
            child_region, child_escaped = reachable(p, child)
            g = total - len(child_region)
            heapq.heappush(frontier, (g + heuristic(p, child_region, child_escaped),
                                      next(tie), child))
    return 0, None, nodes                        # no enclosure possible


def ucs(p, max_nodes=None):
    return best_first(p, h_zero, max_nodes)


def astar(p, max_nodes=None):
    return best_first(p, h_border, max_nodes)


def render(p, walls):
    region, _ = reachable(p, walls)
    out = []
    for r in range(p.h):
        row = ""
        for c in range(p.w):
            cell = (r, c)
            if cell in walls:
                row += "#"
            elif p.grid[r][c] == HORSE:
                row += "H"
            elif cell in region:
                row += "o"   # enclosed grass
            else:
                row += p.grid[r][c]
        out.append(row)
    return "\n".join(out)


if __name__ == "__main__":
    puzzle = Puzzle.load(sys.argv[1] if len(sys.argv) > 1 else "sample_puzzle.txt")
    if puzzle.name:
        print(f'"{puzzle.name}"' + (f" (bonus: {puzzle.bonus})" if puzzle.bonus else ""))
    print(f"{puzzle.h}x{puzzle.w} board, {len(puzzle.grass)} grass tiles, {puzzle.k} walls\n")

    t = time.time()
    score, walls, nodes = branch_and_bound_fast(puzzle)
    print(f"Branch and bound: score {score}, {nodes} nodes, {time.time() - t:.3f}s")
    if puzzle.optimal is not None:
        print(f"Site's optimal score: {puzzle.optimal}",
              "(matches)" if score == puzzle.optimal else "(differs)")
    if walls is not None:
        print(render(puzzle, walls))
    else:
        print("No way to enclose the horse with this many walls.")

    # correctness check
    if len(puzzle.grass) <= 40:
        t = time.time()
        bf_score, _ = brute_force(puzzle)
        print(f"\nBrute force check: score {bf_score}, {time.time() - t:.3f}s",
              "(matches)" if bf_score == score else "(MISMATCH - bug!)")
