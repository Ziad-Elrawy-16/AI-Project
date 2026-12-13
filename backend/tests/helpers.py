"""Small shared helpers for the tests (not a test module)."""
import itertools

from kenken_core import Cage, KenKenPuzzle


def all_latin_squares(N):
    """Every N x N Latin square (brute force, only for N <= 4)."""
    perms = list(itertools.permutations(range(1, N + 1)))
    out = []

    def rec(rows):
        if len(rows) == N:
            out.append([list(r) for r in rows])
            return
        for p in perms:
            if all(p[c] != r[c] for r in rows for c in range(N)):
                rec(rows + [p])

    rec([])
    return out


def brute_force_solutions(puzzle):
    return [g for g in all_latin_squares(puzzle.N) if puzzle.verify(g)[0]]


def row_cage_puzzle(N=4, target=None):
    """Each row is one '+' cage -> very many solutions."""
    t = target if target is not None else N * (N + 1) // 2
    return KenKenPuzzle(N, [Cage([(r, c) for c in range(N)], "+", t) for r in range(N)], "rows")


def unsatisfiable_puzzle():
    """Structurally valid but impossible: two '=1' cells in the same row."""
    return KenKenPuzzle(2, [Cage([(0, 0)], "=", 1), Cage([(0, 1)], "=", 1),
                            Cage([(1, 0), (1, 1)], "+", 3)], "impossible")


def is_row_permutation_grid(grid, N):
    return len(grid) == N and all(sorted(row) == list(range(1, N + 1)) for row in grid)
