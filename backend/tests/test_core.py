"""Core KenKen model: rules, validation, parsing, cost / fitness, verification, generator."""
import random

import pytest

from kenken_core import Cage, KenKenPuzzle, fitness_from_cost, generate_puzzle, strict_int
from presets import PDF_6x6_SOLUTION, pdf_example_6x6
from backtracking import BacktrackingSolver


# ---------------------------------------------------------------- verify()
def test_official_solution_verifies():
    ok, errs = pdf_example_6x6().verify(PDF_6x6_SOLUTION)
    assert ok and errs == []


def test_no_sudoku_subgrid_rule():
    # the official solution repeats 6 inside the top-left 2x3 box: KenKen has no box rule
    box = [PDF_6x6_SOLUTION[r][c] for r in range(2) for c in range(3)]
    assert len(set(box)) < 6
    assert pdf_example_6x6().verify(PDF_6x6_SOLUTION)[0]


def test_row_duplicate_detected():
    g = [row[:] for row in PDF_6x6_SOLUTION]
    g[0][0], g[0][1] = g[0][1], g[0][1]
    ok, errs = pdf_example_6x6().verify(g)
    assert not ok and any("Row 1" in e for e in errs)


def test_column_duplicate_detected():
    g = [row[:] for row in PDF_6x6_SOLUTION]
    g[0], g[1] = g[1], g[1][:]                        # rows stay permutations, columns break
    ok, errs = pdf_example_6x6().verify(g)
    assert not ok and any("Column" in e for e in errs)


@pytest.mark.parametrize("bad", [0, 7, -1, 2.5, "3", None, True])
def test_out_of_range_or_non_integer_value(bad):
    g = [row[:] for row in PDF_6x6_SOLUTION]
    g[2][2] = bad
    ok, errs = pdf_example_6x6().verify(g)
    assert not ok and any("must be 1..6" in e for e in errs)


def test_wrong_shape_and_empty():
    p = pdf_example_6x6()
    assert not p.verify(None)[0]
    assert not p.verify([[1, 2], [2, 1]])[0]


# ---------------------------------------------------------------- cage arithmetic
@pytest.mark.parametrize("op,vals,target,ok", [
    ("+", [1, 2, 3], 6, True), ("+", [1, 2, 3], 7, False),
    ("-", [2, 5], 3, True), ("-", [5, 2], 3, True), ("-", [5, 2], 2, False),
    ("x", [2, 3, 4], 24, True), ("x", [2, 3], 5, False),
    ("/", [2, 6], 3, True), ("/", [6, 2], 3, True), ("/", [3, 2], 1, False),
    ("/", [4, 6], 1, False),                          # 6/4 is not an integer -> never satisfied
    ("=", [4], 4, True), ("=", [4], 3, False),
])
def test_cage_operations(op, vals, target, ok):
    cells = [(0, i) for i in range(len(vals))]
    assert Cage(cells, op, target).is_satisfied(vals) is ok


def test_division_is_exact():
    cg = Cage([(0, 0), (0, 1)], "/", 1)
    assert cg.evaluate([3, 2]) is None              # 3/2 is not exact -> undefined, not 1
    assert cg.error([3, 2]) == 2.0


def test_repeated_digits_inside_a_cage_are_allowed():
    # L-shaped cage (0,0),(0,1),(1,1) holding 1,2,1: the two 1s share neither row nor column
    cages = [Cage([(0, 0), (0, 1), (1, 1)], "+", 4), Cage([(1, 0)], "=", 2)]
    p = KenKenPuzzle(2, cages)
    assert p.validate() == []
    assert p.verify([[1, 2], [2, 1]])[0]


def test_unknown_op_label_does_not_crash():
    assert Cage([(0, 0)], "^", 3).label() == "3?^"


# ---------------------------------------------------------------- validate()
def _two():
    return [Cage([(0, 0), (0, 1)], "+", 3), Cage([(1, 0), (1, 1)], "+", 3)]


def test_valid_puzzle_has_no_problems():
    assert KenKenPuzzle(2, _two()).validate() == []
    assert pdf_example_6x6().validate() == []


def test_unsupported_op_with_other_error_no_keyerror():
    # regression: an unsupported op + a disconnected cage used to raise KeyError in label()
    p = KenKenPuzzle(2, [Cage([(0, 0), (1, 1)], "^", 3), Cage([(0, 1), (1, 0)], "+", 3)])
    probs = p.validate()
    assert any("unsupported operation" in s for s in probs)
    assert any("not connected" in s for s in probs)


@pytest.mark.parametrize("target", [0, -3, 2.5, True, "3"])
def test_invalid_targets(target):
    cages = _two()
    cages[0].target = target
    assert KenKenPuzzle(2, cages).validate()


def test_disconnected_cage():
    p = KenKenPuzzle(2, [Cage([(0, 0), (1, 1)], "+", 3), Cage([(0, 1), (1, 0)], "+", 3)])
    assert any("not connected" in s for s in p.validate())


def test_overlapping_cages():
    p = KenKenPuzzle(2, [Cage([(0, 0), (0, 1)], "+", 3), Cage([(0, 1), (1, 1)], "+", 3),
                         Cage([(1, 0)], "=", 2)])
    assert any("more than one cage" in s for s in p.validate())


def test_missing_cells():
    p = KenKenPuzzle(2, [Cage([(0, 0), (0, 1)], "+", 3)])
    assert any("not covered" in s for s in p.validate())


def test_duplicate_cell_in_one_cage_and_out_of_grid():
    p = KenKenPuzzle(2, [Cage([(0, 0), (0, 0)], "+", 2), Cage([(5, 5)], "=", 1)])
    probs = " ".join(p.validate())
    assert "listed twice" in probs and "outside the grid" in probs


@pytest.mark.parametrize("op,k,target", [("-", 3, 1), ("/", 3, 2), ("=", 2, 1), ("+", 1, 1), ("x", 1, 2)])
def test_wrong_cage_size_for_operation(op, k, target):
    cells = [(0, i) for i in range(k)]
    rest = [Cage([(r, c)], "=", 1) for r in range(3) for c in range(3) if (r, c) not in cells]
    assert KenKenPuzzle(3, [Cage(cells, op, target)] + rest).validate()


@pytest.mark.parametrize("op,target", [("-", 4), ("/", 5), ("/", 1), ("+", 9), ("+", 1), ("x", 17)])
def test_unreachable_targets_rejected(op, target):
    cells = [(0, 0), (0, 1)]
    rest = [Cage([(r, c)], "=", 1) for r in range(4) for c in range(4) if (r, c) not in cells]
    probs = KenKenPuzzle(4, [Cage(cells, op, target)] + rest).validate()
    assert any("Cage 1" in s for s in probs)


@pytest.mark.parametrize("n", [1, 10, 0])
def test_board_size_limits(n):
    assert KenKenPuzzle(n, []).validate()


# ---------------------------------------------------------------- parsing
def test_strict_int():
    assert strict_int(6) == 6 and strict_int(6.0) == 6 and strict_int("6") == 6
    for bad in (6.5, "6.5", True, None, float("nan"), "abc", [6]):
        with pytest.raises(ValueError):
            strict_int(bad)


def test_from_dict_roundtrip_and_strictness():
    d = pdf_example_6x6().to_dict()
    assert KenKenPuzzle.from_dict(d).to_dict()["cages"] == d["cages"]
    bad = dict(d, size=6.5)
    with pytest.raises(ValueError):
        KenKenPuzzle.from_dict(bad)
    for broken in ({}, {"size": 6}, {"size": 6, "cages": "x"},
                   {"size": 6, "cages": [{"cells": [[0]], "op": "+", "target": 1}]},
                   {"size": 6, "cages": [{"cells": [[0, 0]], "op": "+", "target": 2.5}]}, [1, 2]):
        with pytest.raises(ValueError):
            KenKenPuzzle.from_dict(broken)


def test_from_dict_accepts_display_symbols():
    p = KenKenPuzzle.from_dict({"size": 2, "cages": [
        {"cells": [[0, 0], [0, 1]], "op": "×", "target": 2},
        {"cells": [[1, 0], [1, 1]], "op": "÷", "target": 2}]})
    assert [c.op for c in p.cages] == ["x", "/"]


# ---------------------------------------------------------------- cost / fitness
def test_cost_zero_for_solution():
    assert pdf_example_6x6().cost(PDF_6x6_SOLUTION) == (0.0, 0)
    assert fitness_from_cost(0.0) == 1.0


def test_cost_worked_example():
    """Swap two cells of row 0 of the official solution: (0,0)=5 <-> (0,1)=6.
    Columns 0 and 1 then each contain a repeated digit -> 2.
    Cage 11+ {(0,0),(1,0)} = 6+6 = 12 -> 1 + |12-11|/11 = 1.0909...
    Cage 2/  {(0,1),(0,2)} = 5,3 -> 5/3 inexact -> 2.
    cost = 2 + 1.0909 + 2 = 5.0909, violations = 2 + 2 = 4, fitness = 1/(1+5.0909) = 0.1642."""
    g = [row[:] for row in PDF_6x6_SOLUTION]
    g[0][0], g[0][1] = g[0][1], g[0][0]
    cost, viol = pdf_example_6x6().cost(g)
    assert viol == 4
    assert cost == pytest.approx(2 + 1 + 1 / 11 + 2)
    assert fitness_from_cost(cost) == pytest.approx(0.16418, abs=1e-4)


def test_cost_zero_iff_verified_on_random_grids():
    rng = random.Random(0)
    p = pdf_example_6x6()
    for _ in range(3000):
        g = []
        for _r in range(6):
            row = list(range(1, 7))
            rng.shuffle(row)
            g.append(row)
        cost, viol = p.cost(g)
        ok = p.verify(g)[0]
        assert (cost == 0) == (viol == 0) == ok
        assert cost >= viol >= 0
        assert 0 < fitness_from_cost(cost) <= 1


def test_cost_penalises_invalid_values():
    g = [row[:] for row in PDF_6x6_SOLUTION]
    g[0][0] = 9
    cost, viol = pdf_example_6x6().cost(g)
    assert cost > 0 and viol > 0


def test_fitness_is_decreasing_in_cost():
    costs = [0, 0.5, 1, 2, 5, 10]
    fits = [fitness_from_cost(c) for c in costs]
    assert all(a > b for a, b in zip(fits, fits[1:]))   # same ranking as "lower cost is better"


# ---------------------------------------------------------------- generator
@pytest.mark.parametrize("N", [3, 4, 5, 6, 7])
def test_generator_produces_valid_unique_puzzles(N):
    p, hidden = generate_puzzle(N, seed=100 + N)
    assert p.validate() == []
    assert p.verify(hidden)[0]                       # targets computed correctly
    assert p.meta["uniqueness"] == "unique"
    a = BacktrackingSolver(p).analyze()
    assert a["status"] == "unique" and a["complete"]
    assert a["first_solution"] == hidden


@pytest.mark.parametrize("N", [8, 9])
def test_generator_large_sizes_are_valid(N):
    p, hidden = generate_puzzle(N, seed=5, unique=False)
    assert p.validate() == [] and p.verify(hidden)[0]
    assert p.meta["uniqueness"] == "not_checked"


def test_generator_gives_different_puzzles():
    shapes = {str(generate_puzzle(5, seed=s)[0].to_dict()["cages"]) for s in range(6)}
    assert len(shapes) == 6


def test_official_cage_layout_matches_the_pdf_picture():
    """Cell-by-cell layout of the 15 cages, read from the picture on p. 25 of the project PDF."""
    expected = {
        ("+", 11): {(0, 0), (1, 0)}, ("/", 2): {(0, 1), (0, 2)}, ("x", 20): {(0, 3), (1, 3)},
        ("x", 6): None, ("-", 3): {(1, 1), (1, 2)}, ("/", 3): {(1, 4), (2, 4)},
        ("x", 240): {(2, 0), (2, 1), (3, 0), (3, 1)}, ("+", 7): {(3, 3), (4, 3), (4, 4)},
        ("x", 30): {(3, 4), (3, 5)}, ("+", 9): {(4, 5), (5, 5)}, ("+", 8): {(5, 0), (5, 1), (5, 2)},
    }
    six_x = sorted(sorted(cg.cells) for cg in pdf_example_6x6().cages if (cg.op, cg.target) == ("x", 6))
    assert six_x == sorted([[(0, 4), (0, 5), (1, 5), (2, 5)], [(2, 2), (2, 3)], [(3, 2), (4, 2)], [(4, 0), (4, 1)]])
    two_div = sorted(sorted(cg.cells) for cg in pdf_example_6x6().cages if (cg.op, cg.target) == ("/", 2))
    assert two_div == [[(0, 1), (0, 2)], [(5, 3), (5, 4)]]
    for cg in pdf_example_6x6().cages:
        exp = expected.get((cg.op, cg.target))
        if exp is not None and (cg.op, cg.target) != ("/", 2):
            assert set(cg.cells) == exp, (cg.op, cg.target)
    assert len(pdf_example_6x6().cages) == 15
