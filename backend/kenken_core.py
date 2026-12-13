"""
kenken_core.py - the KenKen puzzle model used by all three algorithms.

    Cage             one outlined region: its cells, an operation and a target number
    KenKenPuzzle     the N x N board: validation, cost / fitness (for GA/MA) and verification
    SolveResult      the result object every solver returns
    generate_puzzle  random puzzle generator

Operations: "+"  "-"  "x"  "/"  and  "="  ("=" is a single-cell cage).
Cells are (row, column) pairs counted from 0.

Cost and fitness (the same idea as the course notes, fitness = 1 / (1 + cost)):
    cost(grid)    number of broken rules, MINIMISED by the GA / MA (0 = solved)
    fitness(cost) = 1 / (1 + cost), MAXIMISED (1 = solved); used by roulette-wheel selection
"""
import random

OPERATIONS = ("+", "-", "x", "/", "=")
SYMBOL = {"+": "+", "-": "-", "x": "×", "/": "÷", "=": ""}


class SolveStopped(Exception):
    """Raised inside a solver when the user presses Stop."""


def strict_int(value, what="value"):
    """Convert value to an int without silently cutting decimals.
    Accepts 6, 6.0 and "6".  Rejects 6.5, "6.5", True, None, NaN."""
    if isinstance(value, bool):
        raise ValueError(f"{what} must be an integer, not a boolean.")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        digits = text[1:] if text.startswith("-") else text
        if digits.isdecimal():
            return int(text)
    raise ValueError(f"{what} must be an integer (got {value!r}).")


# ============================================================================ Cage
class Cage:
    def __init__(self, cells, op, target):
        self.cells = cells          # list of (row, col)
        self.op = op                # "+", "-", "x", "/" or "="
        self.target = target        # the number written in the cage

    def label(self):
        """Text drawn in the cage, e.g. "12x".  An unknown op is shown as "?op" (never crashes)."""
        return f"{self.target}{SYMBOL.get(self.op, '?' + str(self.op))}"

    def evaluate(self, values):
        """Result of applying the cage operation to its digits (None for an inexact division)."""
        if self.op == "=":
            return values[0]
        if self.op == "+":
            return sum(values)
        if self.op == "x":
            product = 1
            for v in values:
                product *= v
            return product
        largest_first = sorted(values, reverse=True)
        if self.op == "-":
            return largest_first[0] - sum(largest_first[1:])
        if self.op == "/":
            divisor = 1
            for v in largest_first[1:]:
                divisor *= v
            if largest_first[0] % divisor == 0:       # only an exact quotient counts
                return largest_first[0] // divisor
            return None
        raise ValueError(f"Unknown operation {self.op!r}")

    def is_satisfied(self, values):
        return self.evaluate(values) == self.target

    def error(self, values):
        """Cage part of the cost:
           0                                   if the cage is satisfied
           2                                   if the result is undefined (inexact division)
           1 + min(1, |result - target| / target)   otherwise  (a value between 1 and 2)"""
        result = self.evaluate(values)
        if result == self.target:
            return 0.0
        if result is None:
            return 2.0
        return 1.0 + min(1.0, abs(result - self.target) / max(self.target, 1))

    def partial_ok(self, values, remaining, N):
        """Backtracking pruning: can the digits placed so far (`values`) still reach the target
        when `remaining` more digits (each 1..N) are added?  Only necessary conditions are
        checked, so a real solution is never cut off."""
        t = self.target
        if remaining == 0:                               # cage is full: exact check
            return self.is_satisfied(values)
        if self.op == "+":
            s = sum(values)
            return s + remaining <= t <= s + remaining * N
        if self.op == "x":
            product = 1
            for v in values:
                product *= v
            return t % product == 0 and t // product <= N ** remaining
        if len(self.cells) == 2 and len(values) == 1:   # two-cell "-" or "/" with one digit placed
            a = values[0]
            if self.op == "-":
                return a + t <= N or a - t >= 1
            if self.op == "/":
                return a * t <= N or (a % t == 0 and a // t >= 1)
        return True


def fitness_from_cost(cost):
    """Course formula: fitness = 1 / (1 + cost).  cost 0 -> fitness 1 (solved)."""
    return 1.0 / (1.0 + cost)


def is_connected(cells):
    """True if all cells form one piece (neighbours share a side)."""
    cell_set = set(cells)
    if not cell_set:
        return False
    start = next(iter(cell_set))
    seen = {start}
    stack = [start]
    while stack:
        r, c = stack.pop()
        for neighbour in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if neighbour in cell_set and neighbour not in seen:
                seen.add(neighbour)
                stack.append(neighbour)
    return len(seen) == len(cell_set)


# ============================================================================ Puzzle
class KenKenPuzzle:
    def __init__(self, N, cages, name=""):
        self.N = N
        self.cages = list(cages)
        self.name = name
        self.meta = {}                     # generator info, e.g. {"uniqueness": "unique"}
        self.cage_index = {}               # (row, col) -> index of the cage that owns the cell
        for i, cage in enumerate(self.cages):
            for cell in cage.cells:
                self.cage_index[tuple(cell)] = i

    # ------------------------------------------------------------------ validation
    def validate(self):
        """Return a list of problems in human words (empty list = valid puzzle)."""
        N = self.N
        if not isinstance(N, int) or isinstance(N, bool) or not 2 <= N <= 9:
            return [f"Grid size must be an integer between 2 and 9 (got {N!r})."]
        problems = []
        owner = {}                                      # cell -> cage index
        for i, cage in enumerate(self.cages):
            name = f"Cage {i + 1}"
            op_ok = cage.op in OPERATIONS
            if op_ok:
                name = f"Cage {i + 1} ({cage.label()})"
            else:
                problems.append(f"{name}: unsupported operation {cage.op!r} (use + - x / =).")

            if isinstance(cage.target, bool) or not isinstance(cage.target, int):
                problems.append(f"{name}: target must be an integer.")
                continue
            if cage.target < 1:
                problems.append(f"{name}: target must be a positive integer.")
            if not cage.cells:
                problems.append(f"{name}: has no cells.")
                continue

            # cells: inside the grid, no duplicates, no overlap with another cage, connected
            k = len(cage.cells)
            if len(set(cage.cells)) != k:
                problems.append(f"{name}: the same cell is listed twice.")
            all_inside = True
            for (r, c) in cage.cells:
                if not (isinstance(r, int) and isinstance(c, int) and 0 <= r < N and 0 <= c < N):
                    problems.append(f"{name}: cell {(r, c)} is outside the grid.")
                    all_inside = False
                    continue
                if (r, c) in owner and owner[(r, c)] != i:
                    problems.append(f"Cell {(r + 1, c + 1)} belongs to more than one cage (overlap).")
                owner[(r, c)] = i
            if all_inside and not is_connected(cage.cells):
                problems.append(f"{name}: cells are not connected.")
            if not op_ok:
                continue

            # cage size must fit the operation
            if cage.op == "=" and k != 1:
                problems.append(f"{name}: '=' cages must have exactly one cell.")
            if cage.op in ("-", "/") and k != 2:
                problems.append(f"{name}: subtraction/division cages need exactly 2 cells.")
            if cage.op in ("+", "x") and k < 2:
                problems.append(f"{name}: '+'/'x' cages need at least 2 cells (use '=' for one cell).")

            # the target must be reachable at all (e.g. "5-" is impossible in a 4x4)
            t = cage.target
            if t < 1:
                continue
            if cage.op == "=" and k == 1 and t > N:
                problems.append(f"{name}: a single cell can only hold 1..{N}.")
            elif cage.op == "-" and k == 2 and t > N - 1:
                problems.append(f"{name}: the difference of two digits 1..{N} is at most {N - 1}.")
            elif cage.op == "/" and k == 2 and not 2 <= t <= N:
                problems.append(f"{name}: the quotient of two different digits 1..{N} must be 2..{N}.")
            elif cage.op == "+" and k >= 2 and not k <= t <= k * N:
                problems.append(f"{name}: a sum of {k} digits must be between {k} and {k * N}.")
            elif cage.op == "x" and k >= 2 and t > N ** k:
                problems.append(f"{name}: a product of {k} digits cannot exceed {N ** k}.")

        uncovered = [(r, c) for r in range(N) for c in range(N) if (r, c) not in owner]
        if uncovered:
            problems.append(f"{len(uncovered)} cell(s) are not covered by any cage.")
        return problems

    # ------------------------------------------------------------------ cost / fitness (GA / MA)
    def cost(self, grid):
        """Return (cost, violations) of a full grid.  Lower is better; cost 0 means solved.

            cost       = repeated digits in rows + repeated digits in columns + sum of cage errors
            violations = repeated digits in rows + repeated digits in columns + number of wrong cages
        "Repeated digits" of a line = N - (number of different digits in it).
        With the GA encoding every row is a permutation, so the row part is always 0.
        A cell value outside 1..N adds 1 to both (never happens with the GA encoding)."""
        N = self.N
        cost = 0.0
        violations = 0
        for r in range(N):                                   # rows
            repeated = N - len(set(grid[r]))
            cost += repeated
            violations += repeated
        for c in range(N):                                   # columns
            repeated = N - len({grid[r][c] for r in range(N)})
            cost += repeated
            violations += repeated
        for cage in self.cages:                              # cages
            error = cage.error([grid[r][c] for r, c in cage.cells])
            if error > 0:
                cost += error
                violations += 1
        for row in grid:                                     # digits outside 1..N
            for v in row:
                if not (isinstance(v, int) and 1 <= v <= N):
                    cost += 1
                    violations += 1
        return cost, violations

    # ------------------------------------------------------------------ verification
    def verify(self, grid):
        """Independent check of a finished grid against every KenKen rule.
        Returns (ok, list of errors)."""
        if not grid:
            return False, ["No grid."]
        N = self.N
        if len(grid) != N or any(len(row) != N for row in grid):
            return False, ["Grid has the wrong shape."]
        errors = []
        bad_value = False
        for r in range(N):
            for c in range(N):
                v = grid[r][c]
                if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= N:
                    errors.append(f"Cell {(r + 1, c + 1)} holds {v} (must be 1..{N}).")
                    bad_value = True
        for r in range(N):
            if len(set(grid[r])) != N:
                errors.append(f"Row {r + 1} has repeated digits.")
        for c in range(N):
            if len({grid[r][c] for r in range(N)}) != N:
                errors.append(f"Column {c + 1} has repeated digits.")
        if bad_value:
            return False, errors                 # cage arithmetic means nothing with bad values
        covered = set()
        for i, cage in enumerate(self.cages):
            covered.update(tuple(cell) for cell in cage.cells)
            values = [grid[r][c] for r, c in cage.cells]
            if cage.op not in OPERATIONS or not cage.is_satisfied(values):
                errors.append(f"Cage {i + 1} ({cage.label()}) is violated: digits {values}.")
        if len(covered) != N * N:
            errors.append("The cages do not cover the whole grid.")
        return len(errors) == 0, errors

    def violated_cells(self, grid):
        """Cells with a repeated digit in their row/column, or inside a wrong full cage
        (shown in red by the interface).  0 means an empty cell."""
        N = self.N
        bad = set()
        for r in range(N):
            for c in range(N):
                v = grid[r][c]
                if v == 0:
                    continue
                column = [grid[i][c] for i in range(N)]
                if grid[r].count(v) > 1 or column.count(v) > 1:
                    bad.add((r, c))
        for cage in self.cages:
            values = [grid[r][c] for r, c in cage.cells]
            if 0 not in values and not cage.is_satisfied(values):
                bad.update(cage.cells)
        return bad

    # ------------------------------------------------------------------ JSON
    def to_dict(self):
        cages = [{"cells": [list(cell) for cell in cage.cells], "op": cage.op, "target": cage.target}
                 for cage in self.cages]
        return {"name": self.name, "size": self.N, "cages": cages}

    @staticmethod
    def from_dict(data):
        """Build a puzzle from JSON data.  Bad input raises ValueError with a clear message."""
        if not isinstance(data, dict):
            raise ValueError("puzzle must be a JSON object.")
        if "size" not in data or "cages" not in data:
            raise ValueError("puzzle needs the fields 'size' and 'cages'.")
        N = strict_int(data["size"], "size")
        if not isinstance(data["cages"], list):
            raise ValueError("'cages' must be a list.")
        cages = []
        for i, cage in enumerate(data["cages"]):
            if not isinstance(cage, dict) or not {"cells", "op", "target"} <= set(cage):
                raise ValueError(f"cage {i + 1} needs 'cells', 'op' and 'target'.")
            if not isinstance(cage["cells"], list):
                raise ValueError(f"cage {i + 1}: 'cells' must be a list of [row, col] pairs.")
            cells = []
            for cell in cage["cells"]:
                if not isinstance(cell, (list, tuple)) or len(cell) != 2:
                    raise ValueError(f"cage {i + 1}: every cell must be a [row, col] pair.")
                cells.append((strict_int(cell[0], "row"), strict_int(cell[1], "column")))
            op = cage["op"]
            if not isinstance(op, str):
                raise ValueError(f"cage {i + 1}: 'op' must be a string.")
            op = {"*": "x", "×": "x", "÷": "/", "−": "-"}.get(op, op)   # accept * × ÷ −
            cages.append(Cage(cells, op, strict_int(cage["target"], f"cage {i + 1} target")))
        name = data.get("name", "")
        if not isinstance(name, str):
            name = ""
        return KenKenPuzzle(N, cages, name)


# ============================================================================ result
class SolveResult:
    """What every solver returns."""

    def __init__(self, algorithm, solved, grid, time, correct, metrics=None, history=None):
        self.algorithm = algorithm      # "Backtracking", "Genetic Algorithm" or "Memetic Algorithm"
        self.solved = solved            # the solver found a full solution
        self.grid = grid                # best grid found (may still have violations for GA/MA)
        self.time = time                # seconds
        self.correct = correct          # independent check with KenKenPuzzle.verify
        self.metrics = metrics or {}
        self.history = history or {}    # cost per generation (GA / MA)


# ============================================================================ generator
def random_latin_square(N, rng):
    """A random N x N grid where every row and column holds 1..N once."""
    base = [[(r + c) % N + 1 for c in range(N)] for r in range(N)]
    rows = list(range(N))
    rng.shuffle(rows)
    cols = list(range(N))
    rng.shuffle(cols)
    symbols = list(range(1, N + 1))
    rng.shuffle(symbols)
    return [[symbols[base[rows[r]][cols[c]] - 1] for c in range(N)] for r in range(N)]


def random_partition(N, rng, max_cage):
    """Split the grid into connected cages of 1..max_cage cells (mostly 2 or 3)."""
    owner = {}
    cages = []
    order = [(r, c) for r in range(N) for c in range(N)]
    rng.shuffle(order)
    for start in order:
        if start in owner:
            continue
        wanted_size = min(rng.choices([1, 2, 3, 4], [0.08, 0.55, 0.27, 0.10])[0], max_cage)
        cells = [start]
        owner[start] = len(cages)
        while len(cells) < wanted_size:
            free_neighbours = []
            for (r, c) in cells:
                for (nr, nc) in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if 0 <= nr < N and 0 <= nc < N and (nr, nc) not in owner:
                        free_neighbours.append((nr, nc))
            if not free_neighbours:
                break
            next_cell = rng.choice(free_neighbours)
            owner[next_cell] = len(cages)
            cells.append(next_cell)
        cages.append(cells)
    return cages


def assign_operations(solution, partition, rng):
    """Give every cage an operation, and compute its target from the hidden solution."""
    cages = []
    for cells in partition:
        values = [solution[r][c] for r, c in cells]
        if len(cells) == 1:
            cages.append(Cage(cells, "=", values[0]))
            continue
        options = ["+", "x"]
        if len(cells) == 2:
            high, low = max(values), min(values)
            if high != low:
                options.append("-")
            if high != low and high % low == 0:
                options.append("/")
            options += [o for o in options if o in ("-", "/")]     # make - and / a bit more likely
        cage = Cage(cells, rng.choice(options), 0)
        cage.target = cage.evaluate(values)
        cages.append(cage)
    return cages


def generate_puzzle(N, seed=None, max_cage=4, unique=True, max_tries=400, node_cap=200000):
    """Return (puzzle, hidden_solution).  The hidden solution is only used to compute the
    targets; it is never given to a solver.  With unique=True the generator retries until a
    complete backtracking search proves exactly one solution.
    puzzle.meta["uniqueness"] is "unique", "not_checked" or "unverified" (could not be proven)."""
    from backtracking import BacktrackingSolver        # imported here to avoid a circular import

    rng = random.Random(seed)
    tries = max_tries if unique else 1
    for attempt in range(1, tries + 1):
        solution = random_latin_square(N, rng)
        partition = random_partition(N, rng, max_cage)
        puzzle = KenKenPuzzle(N, assign_operations(solution, partition, rng), name=f"Random {N}x{N}")
        if not unique:
            puzzle.meta = {"uniqueness": "not_checked", "attempts": attempt}
            return puzzle, solution
        status = BacktrackingSolver(puzzle, max_nodes=node_cap).analyze()["status"]
        if status == "unique":
            puzzle.meta = {"uniqueness": "unique", "attempts": attempt}
            return puzzle, solution
    puzzle.meta = {"uniqueness": "unverified", "attempts": max_tries}
    return puzzle, solution
