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

def branch_and_bound(p, use_mincut=True, max_nodes=None, time_limit=None):
    """
    Key ideas:
      * Adding a wall can only shrink the horse's region, so the current region size
        is an upper bound on any completion -> prune if it can't beat the best so far.
      * Any valid solution must block EVERY escape route, so it must put a wall on
        this particular shortest escape path. Branching only on those cells is
        complete and keeps the branching factor small.
    """
    best = {"score": 0, "walls": None}
    visited = set()
    budget = Budget(max_nodes, time_limit)

    def search(walls):
        key = frozenset(walls)
        if key in visited:
            return
        visited.add(key)
        budget.tick(best["score"])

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
    return best["score"], best["walls"], budget.nodes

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


# ---------- Search limits (shared by every search) ----------

class SearchLimit(Exception):
    """Raised when a search runs past its node or time limit.
    args = (states expanded, best score found so far or None)."""


class Budget:
    """Counts expanded states and raises SearchLimit past max_nodes or time_limit (s)."""

    def __init__(self, max_nodes=None, time_limit=None):
        self.nodes = 0
        self.max_nodes = max_nodes
        self.deadline = time.perf_counter() + time_limit if time_limit else None

    def tick(self, best_score=None):
        self.nodes += 1
        if self.max_nodes and self.nodes > self.max_nodes:
            raise SearchLimit(self.nodes, best_score or None)
        if self.deadline and not self.nodes & 63 and time.perf_counter() > self.deadline:
            raise SearchLimit(self.nodes, best_score or None)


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

BIG = 1 << 30


class FastGrid:
    """The puzzle as flat arrays: cell (r, c) is index r * w + c. Wall and forbid
    sets are bytearrays of length n (1 = walled / must stay open)."""

    def __init__(self, p):
        h, w = p.h, p.w
        self.w = w
        self.n = n = h * w
        self.horse = p.horse[0] * w + p.horse[1]
        self.open = open_ = [p.grid[i // w][i % w] != WATER for i in range(n)]
        self.grass = [p.grid[i // w][i % w] == GRASS for i in range(n)]
        self.border = [p.on_border(divmod(i, w)) for i in range(n)]
        self.nbrs = []
        for i in range(n):
            r, c = divmod(i, w)
            self.nbrs.append([(r + dr) * w + (c + dc) for dr, dc in DIRS
                              if 0 <= r + dr < h and 0 <= c + dc < w
                              and open_[(r + dr) * w + (c + dc)]])

    def cells(self, wall):
        return {divmod(i, self.w) for i in range(self.n) if wall[i]}

    def flood(self, wall):
        """(region size, number of border cells reached)."""
        nbrs, border = self.nbrs, self.border
        seen = bytearray(self.n)
        seen[self.horse] = 1
        stack = [self.horse]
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

    def cheapest_path(self, wall, forbid):
        """Wallable cells on an escape path using as few wallable cells as possible
        (0-1 BFS). Returned nearest-the-border first; [] if there is no such path."""
        grass, border, nbrs = self.grass, self.border, self.nbrs
        dist = [BIG] * self.n
        parent = [-1] * self.n
        dist[self.horse] = 0
        dq = deque([self.horse])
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

    def cut_exceeds(self, wall, forbid, limit):
        """True if more than `limit` walls are needed to separate horse from border."""
        return self.max_flow(wall, forbid, limit) is None

    def max_flow(self, wall, forbid, limit):
        """Max flow from the horse to the border, where each wallable cell has capacity
        1 and every other cell is uncuttable. Returns None if the flow (= the fewest
        walls that enclose the horse) exceeds `limit`, else (node_flow, edge_flow).
        Node-split graph: node 2i = in, 2i+1 = out, sink = 2n."""
        grass, border, nbrs, n = self.grass, self.border, self.nbrs, self.n
        if border[self.horse]:
            return None
        node_flow = [0] * n
        edge_flow = {}            # (i, j) -> flow on out_i -> in_j
        sink = 2 * n
        src = 2 * self.horse + 1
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
                    cap = 1 if (grass[i] and not forbid[i]) else BIG
                    if node_flow[i] < cap and (u + 1) not in parent:
                        parent[u + 1] = u
                        q.append(u + 1)
                    for j in nbrs[i]:
                        v = 2 * j + 1
                        if v not in parent and edge_flow.get((j, i), 0) > 0:
                            parent[v] = u                    # undo flow out_j -> in_i
                            q.append(v)
            if not found:
                return node_flow, edge_flow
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
        return None

    def far_cut(self, wall, forbid, flows):
        """Given a max flow, the minimum cut that leaves the horse the LARGEST region:
        cut just in front of every node that can still reach the border in the
        residual graph. Returns the cells to wall."""
        grass, border, nbrs, n = self.grass, self.border, self.nbrs, self.n
        node_flow, edge_flow = flows
        reach = bytearray(2 * n)          # can reach the sink in the residual graph
        stack = []
        for i in range(n):
            if border[i] and self.open[i] and not wall[i]:
                reach[2 * i + 1] = 1
                stack.append(2 * i + 1)
        while stack:
            v = stack.pop()
            i = v >> 1
            if v & 1:                                        # into out_i
                cap = 1 if (grass[i] and not forbid[i]) else BIG
                if node_flow[i] < cap and not reach[v - 1]:
                    reach[v - 1] = 1
                    stack.append(v - 1)
                for j in nbrs[i]:
                    if not wall[j] and edge_flow.get((i, j), 0) > 0 and not reach[2 * j]:
                        reach[2 * j] = 1
                        stack.append(2 * j)
            else:                                            # into in_i
                if node_flow[i] > 0 and not reach[v + 1]:
                    reach[v + 1] = 1
                    stack.append(v + 1)
                for j in nbrs[i]:
                    if not wall[j] and not reach[2 * j + 1]:
                        reach[2 * j + 1] = 1
                        stack.append(2 * j + 1)
        return [i for i in range(n)
                if not wall[i] and reach[2 * i + 1] and not reach[2 * i]]


def branch_and_bound_fast(p, max_nodes=None, time_limit=None, incumbent=None):
    """Exact. On hitting max_nodes or time_limit it raises SearchLimit carrying the
    best score found so far, so it doubles as an anytime solver. `incumbent` is an
    optional (score, walls) already known, e.g. from beam search: the search then
    only looks for strictly better enclosures, which lets the bound prune earlier."""
    g = FastGrid(p)
    wall = bytearray(g.n)
    forbid = bytearray(g.n)
    best = {"score": 0, "walls": None}
    if incumbent and incumbent[1] is not None:
        best["score"], best["walls"] = incumbent[0], set(incumbent[1])
    budget = Budget(max_nodes, time_limit)

    def search(walls_used):
        budget.tick(best["score"])
        size, nb = g.flood(wall)
        if size - nb <= best["score"]:                       # bound
            return
        if nb == 0:                                          # enclosed
            best["score"], best["walls"] = size, g.cells(wall)
            return
        remaining = p.k - walls_used
        if remaining == 0 or g.cut_exceeds(wall, forbid, remaining):
            return
        newly_forbidden = []
        for i in g.cheapest_path(wall, forbid):
            wall[i] = 1
            search(walls_used + 1)
            wall[i] = 0
            forbid[i] = 1                                    # later siblings keep i open
            newly_forbidden.append(i)
        for i in newly_forbidden:
            forbid[i] = 0

    search(0)
    return best["score"], best["walls"], budget.nodes


# ---------- Approximate: beam search (greedy = width 1) ----------
#
# Builds wall sets one wall at a time like the exact searches, but keeps only the
# `width` most promising partial wall sets at each depth. A partial wall set is scored
# by COMPLETING it: run max flow with the walls that are left and wall the minimum cut
# that leaves the horse the largest region (FastGrid.far_cut). That completion is a
# real enclosure, so every scored state is also a candidate answer. States whose min
# cut needs more walls than remain, or whose bound can't beat the best, are dropped.
# At most k levels of at most width * (path length) children, so it runs in
# polynomial time but can miss the optimum.

def beam_search(p, width=50, max_nodes=None, time_limit=None):
    g = FastGrid(p)
    no_forbid = bytearray(g.n)
    best = [0, None]
    nodes = 0

    def complete(wall, remaining):
        """Size of the largest-region min-cut completion (recorded as a candidate),
        or None if `remaining` walls can't enclose the horse."""
        flows = g.max_flow(wall, no_forbid, remaining)
        if flows is None:
            return None
        cut = g.far_cut(wall, no_forbid, flows)
        for i in cut:
            wall[i] = 1
        size, nb = g.flood(wall)
        if nb == 0 and size > best[0]:
            best[0], best[1] = size, g.cells(wall)
        for i in cut:
            wall[i] = 0
        return size

    if complete(bytearray(g.n), p.k) is None:
        return 0, None, 1
    beam = [frozenset()]
    for depth in range(p.k):
        children = {}
        for walls in beam:
            wall = bytearray(g.n)
            for i in walls:
                wall[i] = 1
            for i in g.cheapest_path(wall, no_forbid):
                child = walls | {i}
                if child in children:
                    continue
                wall[i] = 1
                size, nb = g.flood(wall)
                nodes += 1
                if nb == 0:
                    if size > best[0]:
                        best[0], best[1] = size, g.cells(wall)
                elif size - nb > best[0] and depth + 1 < p.k:
                    done = complete(wall, p.k - depth - 1)
                    if done is not None:
                        children[child] = (done, size - nb, -len(children))
                wall[i] = 0
        beam = heapq.nlargest(width, children, key=children.get)
        if not beam:
            break
    return best[0], best[1], nodes


def beam_then_bnb(p, max_nodes=None, time_limit=None, width=50):
    """Hybrid: beam search for a good enclosure fast, then exact B&B starting from it.
    Still exact when it finishes; when it hits a limit it is never worse than beam."""
    start = time.perf_counter()
    score, walls, beam_nodes = beam_search(p, width)
    rest = None
    if time_limit:
        rest = max(time_limit - (time.perf_counter() - start), 1e-3)
    try:
        s, w, nodes = branch_and_bound_fast(p, max_nodes, rest, incumbent=(score, walls))
    except SearchLimit as e:
        raise SearchLimit(beam_nodes + e.args[0], max(e.args[1] or 0, score) or None)
    return s, w, beam_nodes + nodes


def greedy(p, max_nodes=None, time_limit=None):
    """Beam search with width 1: always keep the single best-looking wall set."""
    return beam_search(p, width=1)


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

def successors(p, walls):
    path = escape_path(p, walls)
    return [walls | {cell} for cell in path if cell in p.grass]


def dfs(p, max_nodes=None, time_limit=None):
    """Exhaustive depth-first search keeping the best enclosure (no bound, unlike B&B)."""
    best_score, best_walls = 0, None
    budget = Budget(max_nodes, time_limit)
    start = frozenset()
    stack, seen = [start], {start}
    while stack:
        walls = stack.pop()
        budget.tick(best_score)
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
    return best_score, best_walls, budget.nodes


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


def best_first(p, heuristic, max_nodes=None, time_limit=None):
    """A* with f = g + h. With h_zero this is uniform cost search."""
    start = frozenset()
    region, escaped = reachable(p, start)
    total = len(region)
    tie = itertools.count()                      # FIFO among equal f values
    frontier = [(heuristic(p, region, escaped), next(tie), start)]
    seen = {start}               # g depends only on the state, so dedupe on generation
    budget = Budget(max_nodes, time_limit)
    while frontier:
        _, _, walls = heapq.heappop(frontier)
        budget.tick(None)                        # no enclosure found yet
        region, escaped = reachable(p, walls)
        if not escaped:                          # goal test on pop -> optimal
            return len(region), set(walls), budget.nodes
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
    return 0, None, budget.nodes                 # no enclosure possible


def ucs(p, max_nodes=None, time_limit=None):
    return best_first(p, h_zero, max_nodes, time_limit)


def astar(p, max_nodes=None, time_limit=None):
    return best_first(p, h_border, max_nodes, time_limit)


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
