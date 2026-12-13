"""Memetic Algorithm: local search correctness, limits, metrics, control experiment."""
import random

import pytest

from genetic import GeneticSolver
from memetic import MemeticSolver
from presets import PRESET_NAMES, get_preset, pdf_example_6x6
from helpers import is_row_permutation_grid

P6 = pdf_example_6x6()


def old_delta_cost(puzzle, grid, r, a, b):
    """The 'delta evaluation' of the previous version: only the two columns and the (at most
    two) cages touched by a swap in row r.  Kept here only to prove the simplification is safe."""
    N = puzzle.N
    cost = 0.0
    for c in (a, b):
        cost += N - len({grid[i][c] for i in range(N)})
    cages = {puzzle.cage_index[(r, a)], puzzle.cage_index[(r, b)]}
    for i in cages:
        cage = puzzle.cages[i]
        cost += cage.error([grid[x][y] for x, y in cage.cells])
    return cost


def test_full_cost_change_equals_old_delta_change():
    """Replacing delta evaluation by a full cost evaluation does not change any accept/reject
    decision: a swap in one row changes the full cost by exactly the delta-cost change."""
    ma = MemeticSolver(P6, seed=0)
    rng = random.Random(1)
    for _ in range(3000):
        g = ma.random_individual().grid
        r, a, b = rng.randrange(6), *rng.sample(range(6), 2)
        full_before = P6.cost(g)[0]
        local_before = old_delta_cost(P6, g, r, a, b)
        g[r][a], g[r][b] = g[r][b], g[r][a]
        full_change = P6.cost(g)[0] - full_before
        assert full_change == pytest.approx(old_delta_cost(P6, g, r, a, b) - local_before)


def test_local_search_never_worsens_and_keeps_permutations():
    ma = MemeticSolver(P6, seed=2)
    for _ in range(200):
        ind = ma.random_individual()
        before = ind.cost
        ma.local_search(ind)
        assert ind.cost <= before
        assert is_row_permutation_grid(ind.grid, 6)
        assert (ind.cost, ind.violations) == P6.cost(ind.grid)


def test_local_search_usually_improves_a_random_grid():
    ma = MemeticSolver(P6, seed=6)
    improved = 0
    for _ in range(50):
        ind = ma.random_individual()
        before = ind.cost
        ma.local_search(ind)
        improved += ind.cost < before
    assert improved >= 45 and ma.ls_accepted_moves > 0


def test_local_search_reaches_a_local_optimum():
    ma = MemeticSolver(P6, seed=3, ls_passes=50)
    ind = ma.random_individual()
    ma.local_search(ind)
    for (r, a, b) in ma.moves:                      # no single swap can lower the cost any more
        ind.grid[r][a], ind.grid[r][b] = ind.grid[r][b], ind.grid[r][a]
        after = P6.cost(ind.grid)[0]
        ind.grid[r][a], ind.grid[r][b] = ind.grid[r][b], ind.grid[r][a]
        assert after >= ind.cost


def test_ls_passes_limit_the_number_of_tried_moves():
    moves_per_pass = 6 * 15                          # 6 rows x C(6,2) swaps
    for passes in (1, 2, 3):
        ma = MemeticSolver(P6, seed=4, ls_passes=passes)
        ind = ma.random_individual()
        ma.local_search(ind)
        assert ma.ls_tried_moves <= passes * moves_per_pass
        assert ma.ls_tried_moves % moves_per_pass == 0   # whole passes only
        assert ma.ls_applications == 1


def test_neighbourhood_is_all_in_row_swaps():
    ma = MemeticSolver(P6, seed=0)
    assert len(ma.moves) == 6 * 15
    assert all(0 <= r < 6 and 0 <= a < b < 6 for r, a, b in ma.moves)


def test_metrics_reported():
    r = MemeticSolver(P6, seed=5).run()
    m = r.metrics
    for k in ("ls_rate", "ls_passes", "ls_applications", "ls_tried_moves", "ls_accepted_moves", "ls_time"):
        assert k in m
    assert m["ls_applications"] > 0 and m["ls_tried_moves"] >= m["ls_accepted_moves"] > 0


def test_ls_rate_zero_is_exactly_the_ga():
    """Controlled comparison: with the same seed and parameters and p_ls = 0, the MA must
    reproduce the GA run exactly -> any difference in experiments comes from local search."""
    kw = dict(population_size=40, generations=40, mutation_rate=0.25, seed=21)
    ga = GeneticSolver(P6, **kw).run()
    ma = MemeticSolver(P6, ls_rate=0.0, **kw).run()
    assert ga.history["best"] == ma.history["best"] and ga.grid == ma.grid
    assert ga.metrics["evaluations"] == ma.metrics["evaluations"]
    assert ma.metrics["ls_applications"] == 0


def test_ls_rate_one_applies_local_search_to_every_new_individual():
    r = MemeticSolver(P6, population_size=10, generations=3, seed=2, ls_rate=1.0, elitism=2,
                      stagnation_limit=0).run()
    generations = r.metrics["generations_run"]
    assert r.metrics["ls_applications"] == 10 + generations * 8


def test_same_initial_population_with_and_without_ls():
    kw = dict(population_size=30, generations=0, seed=8)
    ga = GeneticSolver(P6, **kw)
    ma = MemeticSolver(P6, ls_rate=0.0, **kw)
    a = [ga.random_individual().grid for _ in range(30)]
    b = [ma.random_individual().grid for _ in range(30)]
    assert a == b


@pytest.mark.parametrize("name", [n for n in PRESET_NAMES if "9x9" not in n])
def test_ma_solves_presets(name):
    p = get_preset(name)
    solved = [MemeticSolver(p, seed=s).run().correct for s in range(3)]
    assert any(solved)                                # stochastic: not claimed for every seed


def test_ma_final_generation_and_operators():
    r = MemeticSolver(P6, population_size=10, generations=4, seed=1, ls_rate=0.0,
                      selection="roulette", crossover="one_point", mutation="random_swap",
                      survivor="mu_plus_lambda", stagnation_limit=0).run()
    assert r.history["generation"] == list(range(r.metrics["generations_run"] + 1))
    assert P6.cost(r.grid)[0] == pytest.approx(r.history["best_so_far"][-1])
    assert is_row_permutation_grid(r.grid, 6)


def test_ma_seed_reproducibility():
    a = MemeticSolver(P6, population_size=20, generations=10, seed=9).run()
    b = MemeticSolver(P6, population_size=20, generations=10, seed=9).run()
    assert a.grid == b.grid and a.history["best"] == b.history["best"]
    assert a.metrics["ls_tried_moves"] == b.metrics["ls_tried_moves"]


@pytest.mark.parametrize("kw", [dict(ls_rate=2), dict(ls_rate=-0.1), dict(ls_passes=0),
                                dict(ls_passes=1.5), dict(ls_rate=True)])
def test_invalid_ls_parameters(kw):
    with pytest.raises(ValueError):
        MemeticSolver(P6, **kw)
