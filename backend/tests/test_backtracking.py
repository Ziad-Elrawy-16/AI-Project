"""Backtracking search: correctness, pruning soundness, analysis statuses, limits, restoration."""
import random
import threading

import pytest

from backtracking import BacktrackingSolver
from kenken_core import Cage, KenKenPuzzle, SolveStopped, assign_operations, random_partition, generate_puzzle
from presets import PDF_6x6_SOLUTION, PRESET_NAMES, get_preset, pdf_example_6x6
from helpers import all_latin_squares, brute_force_solutions, row_cage_puzzle, unsatisfiable_puzzle


def test_official_6x6():
    r = BacktrackingSolver(pdf_example_6x6()).solve()
    assert r.solved and r.correct and r.grid == PDF_6x6_SOLUTION
    m = r.metrics
    assert m["status"] == "solved"
    assert m["recursive_calls"] >= 37 and m["assignments"] >= 36
    assert m["recursive_calls"] == m["assignments"] + 1      # every placement = one recursive call
    assert r.time >= 0


@pytest.mark.parametrize("name", PRESET_NAMES)
@pytest.mark.parametrize("mrv", [True, False])
def test_all_presets(name, mrv):
    p = get_preset(name)
    r = BacktrackingSolver(p, use_mrv=mrv).solve()
    assert r.solved and r.correct


def test_custom_puzzle_from_json():
    d = {"size": 3, "cages": [
        {"cells": [[0, 0], [0, 1]], "op": "-", "target": 1},
        {"cells": [[0, 2], [1, 2]], "op": "x", "target": 3},
        {"cells": [[1, 0], [2, 0]], "op": "+", "target": 5},
        {"cells": [[1, 1], [2, 1]], "op": "/", "target": 3},
        {"cells": [[2, 2]], "op": "=", "target": 2}]}
    p = KenKenPuzzle.from_dict(d)
    assert p.validate() == []
    r = BacktrackingSolver(p).solve()
    assert r.correct


@pytest.mark.parametrize("seed", range(5))
def test_random_generated(seed):
    p, hidden = generate_puzzle(6, seed=1000 + seed)
    r = BacktrackingSolver(p).solve()
    assert r.correct and r.grid == hidden          # unique puzzle -> must be the hidden grid


def test_unsatisfiable():
    s = BacktrackingSolver(unsatisfiable_puzzle())
    r = s.solve()
    assert not r.solved and r.grid is None and not r.correct
    assert r.metrics["status"] == "no_solution"
    a = BacktrackingSolver(unsatisfiable_puzzle()).analyze()
    assert a["status"] == "none" and a["complete"]


def test_multiple_and_unique():
    assert BacktrackingSolver(row_cage_puzzle(4)).analyze()["status"] == "multiple"
    assert BacktrackingSolver(pdf_example_6x6()).analyze()["status"] == "unique"


def test_node_limit_gives_unknown_not_unique():
    # regression: a capped search that found 1 solution used to be reported as "unique"
    s = BacktrackingSolver(row_cage_puzzle(4), max_nodes=20)
    a = s.analyze()
    assert a["solutions_found"] == 1 and a["status"] == "unknown" and not a["complete"]
    r = BacktrackingSolver(row_cage_puzzle(5, 15), max_nodes=3).solve()
    assert r.metrics["status"] == "node_limit" and not r.solved


def test_count_matches_brute_force_on_many_puzzles():
    """Pruning soundness: the number of solutions found by backtracking must equal the number
    found by checking EVERY Latin square (3x3: 12 squares, 4x4: 576 squares)."""
    rng = random.Random(7)
    checked = 0
    for N in (3, 4):
        squares = all_latin_squares(N)
        for _ in range(60):
            sol = rng.choice(squares)
            cages = assign_operations(sol, random_partition(N, rng, 4), rng)
            p = KenKenPuzzle(N, cages)
            truth = brute_force_solutions(p)
            found = BacktrackingSolver(p).count_solutions(limit=10 ** 6)
            assert sorted(map(str, found)) == sorted(map(str, truth))
            nomrv = BacktrackingSolver(p, use_mrv=False).count_solutions(limit=10 ** 6)
            assert len(nomrv) == len(truth)
            checked += 1
    assert checked == 120


def test_state_restored_after_full_search():
    s = BacktrackingSolver(row_cage_puzzle(4))
    s.count_solutions(limit=10 ** 6)                 # explores the whole tree
    assert all(v == 0 for row in s.grid for v in row)
    assert all(len(u) == 0 for u in s.row_used + s.col_used)
    assert all(v == [] for v in s.cage_values)
    assert s.backtracks == s.assignments            # every placement was undone


def test_stop_event_raises():
    ev = threading.Event()
    ev.set()
    with pytest.raises(SolveStopped):
        BacktrackingSolver(pdf_example_6x6(), stop_event=ev).solve()


def test_partial_ok_never_rejects_a_completable_assignment():
    """Direct check of Cage.partial_ok against exhaustive completion for small cages."""
    import itertools
    N = 4
    for op, k in (("+", 2), ("+", 3), ("x", 2), ("x", 3), ("-", 2), ("/", 2)):
        targets = range(1, 4 * N * N + 1)
        for t in targets:
            cg = Cage([(0, i) for i in range(k)], op, t)
            for m in range(1, k + 1):
                for prefix in itertools.product(range(1, N + 1), repeat=m):
                    completable = any(cg.is_satisfied(list(prefix) + list(rest))
                                      for rest in itertools.product(range(1, N + 1), repeat=k - m))
                    if completable:
                        assert cg.partial_ok(list(prefix), k - m, N), (op, k, t, prefix)
