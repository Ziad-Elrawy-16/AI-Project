"""
backtracking.py - exact Backtracking search for KenKen.

1. Pick an empty cell (MRV: the cell with the fewest legal digits; or simply the next cell).
2. A digit is legal if it is not yet in the cell's row or column and the cell's cage can
   still reach its target (Cage.partial_ok).
3. Place a legal digit and continue with the next cell (recursion).
4. If a cell has no legal digit left, undo the last placement and try its next digit
   (this undo is the "backtrack").

Status of a run:  "solved" | "no_solution" (whole tree searched) | "node_limit" (search was
cut by max_nodes, so nothing can be concluded).
"""
import time

from kenken_core import SolveResult, SolveStopped


class NodeLimitReached(Exception):
    """Raised when the search has used max_nodes recursive calls."""


class BacktrackingSolver:
    name = "Backtracking"

    def __init__(self, puzzle, use_mrv=True, callback=None, delay=0.0, stop_event=None, max_nodes=None):
        self.puzzle = puzzle
        self.N = puzzle.N
        self.use_mrv = use_mrv            # Minimum Remaining Values cell ordering
        self.callback = callback          # function(grid, text) for the live animation
        self.delay = delay                # seconds to wait after each placement (animation only)
        self.stop_event = stop_event      # set by the Stop button
        self.max_nodes = max_nodes        # optional limit on recursive calls
        self.cells = [(r, c) for r in range(self.N) for c in range(self.N)]
        self.reset()

    def reset(self):
        """Empty grid and zero counters before a new search."""
        N = self.N
        self.grid = [[0] * N for _ in range(N)]
        self.row_used = [set() for _ in range(N)]                # digits already in each row
        self.col_used = [set() for _ in range(N)]                # digits already in each column
        self.cage_values = [[] for _ in self.puzzle.cages]       # digits already in each cage
        self.assignments = 0
        self.backtracks = 0
        self.nodes = 0
        self.max_depth = 0
        self.solutions = []
        self.solutions_wanted = 1
        self.slept = 0.0                  # animation delay, not counted as solving time
        self.limit_reached = False

    def candidates(self, r, c):
        """Digits that can legally go into the empty cell (r, c)."""
        cage_id = self.puzzle.cage_index[(r, c)]
        cage = self.puzzle.cages[cage_id]
        values = self.cage_values[cage_id]
        remaining = len(cage.cells) - len(values) - 1          # cage cells still empty after this one
        legal = []
        for v in range(1, self.N + 1):
            if v in self.row_used[r] or v in self.col_used[c]:
                continue
            values.append(v)                                    # try v inside the cage ...
            ok = cage.partial_ok(values, remaining, self.N)
            values.pop()                                        # ... and take it out again
            if ok:
                legal.append(v)
        return legal

    def pick_cell(self):
        """Return (cell, its legal digits) for the next cell to fill."""
        best_cell, best_digits = None, None
        for (r, c) in self.cells:
            if self.grid[r][c] != 0:
                continue
            digits = self.candidates(r, c)
            if not self.use_mrv:
                return (r, c), digits                           # plain order: first empty cell
            if best_digits is None or len(digits) < len(best_digits):
                best_cell, best_digits = (r, c), digits
                if len(digits) <= 1:                            # cannot get better than this
                    break
        return best_cell, best_digits

    def search(self, depth):
        """Recursive depth-first search.  `depth` = number of filled cells.
        Returns True when enough solutions have been found."""
        self.nodes += 1
        self.max_depth = max(self.max_depth, depth)
        if self.stop_event is not None and self.stop_event.is_set():
            raise SolveStopped()
        if self.max_nodes is not None and self.nodes > self.max_nodes:
            raise NodeLimitReached()

        if depth == len(self.cells):                            # every cell is filled: a solution
            self.solutions.append([row[:] for row in self.grid])
            return len(self.solutions) >= self.solutions_wanted

        (r, c), digits = self.pick_cell()
        cage_id = self.puzzle.cage_index[(r, c)]
        for v in digits:
            # place v
            self.grid[r][c] = v
            self.row_used[r].add(v)
            self.col_used[c].add(v)
            self.cage_values[cage_id].append(v)
            self.assignments += 1
            if self.callback is not None:
                self.callback([row[:] for row in self.grid], f"placing {v} at ({r + 1},{c + 1}) | depth {depth + 1}")
                if self.delay:
                    start = time.perf_counter()
                    time.sleep(self.delay)
                    self.slept += time.perf_counter() - start

            if self.search(depth + 1):
                return True

            # undo v (backtrack) and try the next digit
            self.grid[r][c] = 0
            self.row_used[r].discard(v)
            self.col_used[c].discard(v)
            self.cage_values[cage_id].pop()
            self.backtracks += 1
        return False

    def solve(self):
        """Find one solution.  Returns a SolveResult."""
        self.reset()
        start = time.perf_counter()
        solved = False
        try:
            solved = self.search(0)
        except NodeLimitReached:
            self.limit_reached = True
        elapsed = max(0.0, time.perf_counter() - start - self.slept)

        if solved:
            status = "solved"
        elif self.limit_reached:
            status = "node_limit"
        else:
            status = "no_solution"
        grid = self.solutions[0] if self.solutions else None
        correct = bool(grid) and self.puzzle.verify(grid)[0]
        if self.callback is not None and grid:
            self.callback([row[:] for row in grid], "solution found")
        metrics = {
            "assignments": self.assignments,
            "backtracks": self.backtracks,
            "recursive_calls": self.nodes,
            "max_depth": self.max_depth,
            "mrv": self.use_mrv,
            "status": status,
            "node_limit": self.max_nodes,
        }
        return SolveResult(self.name, solved, grid, elapsed, correct, metrics)

    def count_solutions(self, limit=2):
        """Search for up to `limit` solutions and return them (used to test uniqueness)."""
        self.reset()
        self.solutions_wanted = limit
        try:
            self.search(0)
        except NodeLimitReached:
            self.limit_reached = True
        return self.solutions

    def analyze(self, limit=2):
        """How many solutions does the puzzle have?
        status "none" (0) | "unique" (1) | "multiple" (2 or more were found) |
               "unknown" (max_nodes was reached first, so nothing is claimed)."""
        solutions = self.count_solutions(max(2, limit))
        if len(solutions) >= 2:
            status = "multiple"
        elif self.limit_reached:
            status = "unknown"
        elif len(solutions) == 1:
            status = "unique"
        else:
            status = "none"
        return {
            "status": status,
            "solutions_found": len(solutions),
            "complete": not self.limit_reached,
            "nodes": self.nodes,
            "first_solution": solutions[0] if solutions else None,
        }
