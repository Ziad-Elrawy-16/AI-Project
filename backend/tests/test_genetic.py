"""Genetic Algorithm: encoding, operators, survivor selection, elitism, life-cycle, honesty."""
import random

import pytest

import backtracking
from genetic import (CROSSOVER_METHODS, MUTATION_METHODS, SELECTION_METHODS, SURVIVOR_METHODS,
                     GeneticSolver, Individual)
from presets import get_preset, pdf_example_6x6
from helpers import is_row_permutation_grid

P6 = pdf_example_6x6()


def _pop(ga, n=30):
    return [ga.random_individual() for _ in range(n)]


def test_initialisation_rows_are_permutations():
    ga = GeneticSolver(P6, population_size=40, seed=1)
    for ind in _pop(ga, 40):
        assert is_row_permutation_grid(ind.grid, 6)
        assert (ind.cost, ind.violations) == P6.cost(ind.grid)


def test_initial_rows_respect_single_cage_limits_when_possible():
    """Cell (0,1) is in the two-cell "2/" cage: only 1, 2, 3 (x2 <= 6) or 2, 4, 6 fit, never 5."""
    ga = GeneticSolver(P6, population_size=10, seed=1)
    assert 5 not in ga.allowed[(0, 1)]
    assert ga.allowed[(0, 0)] == [5, 6]           # "11+" two-cell cage: 5+6 is the only option
    counts = {v: 0 for v in range(1, 7)}
    for _ in range(300):
        counts[ga.random_row(0)[0]] += 1
    # (0,0) gets 5 or 6 unless both were already used by cells visited earlier in the row
    assert counts[5] + counts[6] > 0.75 * 300
    # a plain shuffle would give 5 or 6 only about 1/3 of the time


@pytest.mark.parametrize("sel", SELECTION_METHODS)
def test_selection_returns_population_members_and_prefers_fitter(sel):
    ga = GeneticSolver(P6, population_size=50, seed=2, selection=sel)
    pop = sorted(_pop(ga, 50), key=lambda i: i.cost)
    cumulative = ga.cumulative_probabilities(pop) if sel == "roulette" else None
    picks = [ga.select_parent(pop, cumulative) for _ in range(4000)]
    assert all(any(p is q for q in pop) for p in picks[:50])
    mean_pick = sum(p.cost for p in picks) / len(picks)
    mean_pop = sum(p.cost for p in pop) / len(pop)
    assert mean_pick < mean_pop                       # selection pressure towards low cost


def test_roulette_probabilities_use_course_fitness_formula():
    """p_i = f_i / sum(f) with f = 1/(1+cost): cost 0 gets the biggest slice, never infinite."""
    ga = GeneticSolver(P6, population_size=4, seed=0, selection="roulette", tournament_size=1)
    pop = [Individual([[1] * 6] * 6) for _ in range(4)]
    for ind, cost in zip(pop, (0.0, 1.0, 3.0, 9.0)):
        ind.cost = cost
    cumulative = ga.cumulative_probabilities(pop)
    f = [1.0, 0.5, 0.25, 0.1]
    expected = [sum(f[:i + 1]) / sum(f) for i in range(4)]
    assert cumulative == pytest.approx(expected)
    assert cumulative[-1] == pytest.approx(1.0)
    picks = [ga.select_parent(pop, cumulative) for _ in range(20000)]
    share = [sum(p is ind for p in picks) / len(picks) for ind in pop]
    assert share == pytest.approx([x / sum(f) for x in f], abs=0.02)   # matches the probabilities


def test_course_roulette_example_cumulative_probabilities():
    """Worked example of the section notes: fitness [10, 20, 30, 40] -> cumulative [0.1, 0.3, 0.6, 1.0]."""
    ga = GeneticSolver(P6, population_size=4, seed=0, selection="roulette", tournament_size=1)
    pop = [Individual([[1] * 6] * 6) for _ in range(4)]
    for ind, fit in zip(pop, (10, 20, 30, 40)):
        ind.cost = 1.0 / fit - 1.0                # chosen so that 1/(1+cost) = fit
    assert ga.cumulative_probabilities(pop) == pytest.approx([0.1, 0.3, 0.6, 1.0])


@pytest.mark.parametrize("cx", CROSSOVER_METHODS)
def test_crossover_preserves_permutations_and_inherits_whole_rows(cx):
    ga = GeneticSolver(P6, population_size=10, seed=3, crossover=cx, crossover_rate=1.0)
    for _ in range(300):
        a, b = ga.random_individual(), ga.random_individual()
        child = ga.crossover(a, b)
        assert is_row_permutation_grid(child, 6)
        for r in range(6):
            assert child[r] in (a.grid[r], b.grid[r])
            assert child[r] is not a.grid[r] and child[r] is not b.grid[r]   # copies


def test_one_point_structure():
    ga = GeneticSolver(P6, population_size=10, seed=4, crossover="one_point", crossover_rate=1.0)
    a = Individual([[1, 2, 3, 4, 5, 6]] * 6)
    b = Individual([[6, 5, 4, 3, 2, 1]] * 6)
    for _ in range(50):
        src = ["a" if row == a.grid[0] else "b" for row in ga.crossover(a, b)]
        k = src.index("b")
        assert 1 <= k <= 5 and src == ["a"] * k + ["b"] * (6 - k)


def test_crossover_rate_zero_copies_parent():
    ga = GeneticSolver(P6, population_size=10, seed=5, crossover_rate=0.0)
    a, b = ga.random_individual(), ga.random_individual()
    assert ga.crossover(a, b) == a.grid


@pytest.mark.parametrize("mut", MUTATION_METHODS)
def test_mutation_preserves_permutations(mut):
    ga = GeneticSolver(P6, population_size=10, seed=6, mutation=mut)
    for _ in range(300):
        g = ga.random_individual().grid
        ga.mutation_rate = 1.0
        ga.mutate(g)
        assert is_row_permutation_grid(g, 6)


def test_guided_mutation_touches_a_bad_cell():
    from presets import PDF_6x6_SOLUTION
    ga = GeneticSolver(P6, population_size=10, seed=7, mutation="guided_swap")
    for trial in range(200):
        g = [row[:] for row in PDF_6x6_SOLUTION]
        g[3][0], g[3][1] = g[3][1], g[3][0]          # break the grid in row 3 only
        bad = set(ga.bad_cells(g))
        before = [row[:] for row in g]
        triggers = iter([0.0] + [1.0] * 5)            # exactly ONE row triggers a mutation
        ga.rng = random.Random(trial)
        ga.rng.random = lambda: next(triggers)
        ga.mutation_rate = 0.5
        ga.mutate(g)
        changed = {(r, c) for r in range(6) for c in range(6) if g[r][c] != before[r][c]}
        assert len(changed) == 2 and len({r for r, _ in changed}) == 1
        assert changed & bad                          # the swap starts at a bad cell


def test_mutation_rate_zero_changes_nothing():
    ga = GeneticSolver(P6, population_size=10, seed=8, mutation_rate=0.0)
    g = ga.random_individual().grid
    before = [row[:] for row in g]
    ga.mutate(g)
    assert g == before


@pytest.mark.parametrize("surv", SURVIVOR_METHODS)
@pytest.mark.parametrize("elit", [0, 1, 5])
def test_population_size_constant_and_history_shapes(surv, elit):
    ga = GeneticSolver(P6, population_size=24, generations=15, seed=9, survivor=surv, elitism=elit,
                       stagnation_limit=0)
    r = ga.run()
    h = r.history
    n = r.metrics["generations_run"] + 1
    assert all(len(v) == n for v in h.values())
    assert h["generation"] == list(range(n))
    assert is_row_permutation_grid(r.grid, 6)


def test_elitism_and_mu_plus_lambda_never_lose_the_best():
    for kw in ({"elitism": 1}, {"elitism": 3}, {"survivor": "mu_plus_lambda", "elitism": 0}):
        r = GeneticSolver(P6, population_size=20, generations=40, seed=11, stagnation_limit=0, **kw).run()
        best = r.history["best"]
        assert all(b2 <= b1 + 1e-12 for b1, b2 in zip(best, best[1:])), kw


def test_no_elitism_can_lose_the_best_but_best_so_far_is_kept():
    r = GeneticSolver(P6, population_size=12, generations=60, seed=12, elitism=0,
                      mutation_rate=0.9, stagnation_limit=0).run()
    bsf = r.history["best_so_far"]
    assert all(b2 <= b1 + 1e-12 for b1, b2 in zip(bsf, bsf[1:]))
    assert r.metrics["best_cost"] == pytest.approx(min(r.history["best"]), abs=1e-3)


def test_seed_reproducibility():
    kw = dict(population_size=30, generations=30, mutation="random_swap", selection="roulette")
    a = GeneticSolver(P6, seed=42, **kw).run()
    b = GeneticSolver(P6, seed=42, **kw).run()
    c = GeneticSolver(P6, seed=43, **kw).run()
    assert a.grid == b.grid and a.history["best"] == b.history["best"]
    assert a.metrics["evaluations"] == b.metrics["evaluations"]
    assert a.history["avg"] != c.history["avg"]


def test_final_generation_is_evaluated_and_inspected():
    """Regression for the original life-cycle bug: the children of the last generation were
    evaluated but never compared with the best.  Every evaluated individual must now count."""
    seen = []
    ga = GeneticSolver(P6, population_size=20, generations=3, elitism=2, seed=1, stagnation_limit=0)
    orig = ga.evaluate

    def spy(ind):
        out = orig(ind)
        seen.append((out.cost, ga.current_generation))
        return out

    ga.evaluate = spy
    r = ga.run()
    assert r.metrics["generations_run"] == 3
    assert r.metrics["evaluations"] == 20 + 3 * 18 == len(seen)
    assert {g for _, g in seen} == {0, 1, 2, 3}
    assert r.history["generation"] == [0, 1, 2, 3]
    assert r.metrics["best_cost"] == pytest.approx(min(f for f, _ in seen), abs=1e-3)
    last_gen_best = min(f for f, g in seen if g == 3)
    assert r.history["best"][-1] <= last_gen_best + 1e-12


def test_best_so_far_monotone_and_returned_grid_matches():
    r = GeneticSolver(P6, population_size=30, generations=50, seed=13).run()
    assert P6.cost(r.grid)[0] == pytest.approx(r.history["best_so_far"][-1])


def test_valid_solution_detected_on_easy_puzzle():
    p = get_preset("Generated 4x4 (easy)")
    r = GeneticSolver(p, population_size=50, generations=200, seed=0).run()
    assert r.solved and r.correct and r.metrics["status"] == "solved"
    assert r.metrics["termination_reason"] == "solved"
    assert r.metrics["violations_left"] == 0
    assert r.metrics["solved_at_generation"] == r.metrics["generations_run"]


def test_unsuccessful_run_is_reported_honestly():
    r = GeneticSolver(P6, population_size=10, generations=5, seed=3).run()
    assert not r.solved and not r.correct
    m = r.metrics
    assert m["status"] == "not_solved" and m["termination_reason"] == "max_generations"
    assert m["violations_left"] > 0 and m["best_cost"] > 0 and m["solved_at_generation"] is None
    assert m["best_fitness"] < 1                     # fitness 1/(1+cost) reaches 1 only when solved
    assert not P6.verify(r.grid)[0]


def test_time_limit_termination():
    r = GeneticSolver(P6, population_size=20, generations=10 ** 6, seed=1, time_limit=0.2).run()
    assert r.metrics["termination_reason"] in ("time_limit", "solved") and r.time < 2


@pytest.mark.parametrize("kw", [dict(population_size=1), dict(elitism=30, population_size=30),
                                dict(tournament_size=0), dict(mutation_rate=1.5),
                                dict(crossover_rate=-0.1), dict(selection="best"),
                                dict(crossover="pmx"), dict(mutation="flip"), dict(survivor="x"),
                                dict(population_size=3.5), dict(stagnation_limit=-1),
                                dict(selection="rank"), dict(crossover="two_point"),
                                dict(time_limit=0), dict(mutation_rate=True)])
def test_invalid_parameters_rejected(kw):
    with pytest.raises(ValueError):
        GeneticSolver(P6, **kw)


def test_ga_never_calls_backtracking(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("Backtracking must not be used by the GA/MA")
    monkeypatch.setattr(backtracking.BacktrackingSolver, "solve", boom)
    monkeypatch.setattr(backtracking.BacktrackingSolver, "count_solutions", boom)
    monkeypatch.setattr(backtracking.BacktrackingSolver, "search", boom)
    from memetic import MemeticSolver
    GeneticSolver(P6, population_size=30, generations=20, seed=1).run()
    MemeticSolver(P6, population_size=20, generations=20, seed=1).run()


def test_ga_and_ma_work_when_backtracking_cannot_be_imported():
    """Stronger independence check: a fresh interpreter in which importing `backtracking` raises."""
    import json, os, subprocess, sys, textwrap
    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = textwrap.dedent(f"""
        import sys, json, importlib.abc
        class Block(importlib.abc.MetaPathFinder):
            def find_spec(self, name, path, target=None):
                if name.split('.')[0] == 'backtracking':
                    raise ImportError('blocked')
        sys.meta_path.insert(0, Block()); sys.path.insert(0, {backend!r})
        from kenken_core import KenKenPuzzle
        from genetic import GeneticSolver
        from memetic import MemeticSolver
        p = KenKenPuzzle.from_dict(json.loads({json.dumps(json.dumps(P6.to_dict()))}))
        ga = GeneticSolver(p, population_size=300, generations=400, seed=0).run()
        ma = MemeticSolver(p, seed=0).run()
        print(json.dumps([ga.correct, ma.correct, 'backtracking' in sys.modules]))
    """)
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    ga_ok, ma_ok, bt_loaded = json.loads(r.stdout.strip().splitlines()[-1])
    assert ma_ok and not bt_loaded
    assert isinstance(ga_ok, bool)            # GA may or may not solve: it is stochastic


def test_stagnation_injects_random_immigrants_but_keeps_the_best():
    """A tiny population on the 6x6 stagnates quickly: immigrants replace the worst individuals."""
    r = GeneticSolver(P6, population_size=10, generations=60, seed=5, stagnation_limit=3,
                      immigrant_fraction=0.5, mutation_rate=0.0, crossover_rate=0.0).run()
    assert r.metrics["immigrants_injected"] > 0
    bsf = r.history["best_so_far"]
    assert all(b2 <= b1 for b1, b2 in zip(bsf, bsf[1:]))


def test_stagnation_zero_disables_immigrants():
    r = GeneticSolver(P6, population_size=10, generations=40, seed=5, stagnation_limit=0).run()
    assert r.metrics["immigrants_injected"] == 0
