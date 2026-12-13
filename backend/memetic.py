"""
memetic.py - Memetic Algorithm = Genetic Algorithm (global exploration) + Local Search
(local exploitation), as in the course pseudocode:  x' = LS(x), keep x' only if it is better.

Everything evolutionary (selection, crossover, mutation, survivor selection, elitism) is the
GeneticSolver from genetic.py.  The only addition: with probability ls_rate (p_ls in the course
notes) every new individual is improved by local search before it joins the population
(method improve()).  The improved grid itself is kept (Lamarckian learning).

Local search = hill climbing with a swap neighbourhood.  We describe our variant as
"randomized sequential-improvement hill climbing" (a descriptive name, not a textbook name):
  * a move swaps two cells inside one row (the row stays a permutation)
  * one pass = all possible moves, tried in a random order
  * a tried move is KEPT if it lowers the cost, otherwise it is undone at once;
    after a kept move the pass simply continues with the next move in the list
  * stop after a pass without any improvement (a local optimum) or after ls_passes passes
"""
import time

from genetic import GeneticSolver


class MemeticSolver(GeneticSolver):
    name = "Memetic Algorithm"

    def __init__(self, puzzle, population_size=60, generations=300, ls_rate=0.6, ls_passes=3,
                 **ga_options):
        super().__init__(puzzle, population_size=population_size, generations=generations, **ga_options)
        if isinstance(ls_rate, bool) or not (isinstance(ls_rate, (int, float)) and 0.0 <= ls_rate <= 1.0):
            raise ValueError("ls_rate must be between 0 and 1.")
        if isinstance(ls_passes, bool) or not isinstance(ls_passes, int) or ls_passes < 1:
            raise ValueError("ls_passes must be an integer >= 1.")
        self.ls_rate = ls_rate               # p_ls: chance that a new individual gets local search
        self.ls_passes = ls_passes           # maximum number of passes over all moves

        # local-search counters (shown in the interface and used by the experiments)
        self.ls_applications = 0             # individuals that got local search
        self.ls_tried_moves = 0              # swaps tried
        self.ls_accepted_moves = 0           # swaps kept because they lowered the cost
        self.ls_time = 0.0                   # seconds spent in local search

        # the neighbourhood: every move (row, column a, column b) with a < b
        N = self.N
        self.moves = [(r, a, b) for r in range(N) for a in range(N) for b in range(a + 1, N)]

    def local_search(self, individual):
        """Hill climbing on the individual's grid (changed in place)."""
        start = time.perf_counter()
        grid = individual.grid
        cost_now = individual.cost
        self.ls_applications += 1
        for _ in range(self.ls_passes):
            improved = False
            self.rng.shuffle(self.moves)                               # random order of the moves
            for (r, a, b) in self.moves:
                self.ls_tried_moves += 1
                grid[r][a], grid[r][b] = grid[r][b], grid[r][a]        # try the swap
                cost_new, _ = self.puzzle.cost(grid)
                if cost_new < cost_now:                                # better: keep it
                    cost_now = cost_new
                    improved = True
                    self.ls_accepted_moves += 1
                else:                                                  # not better: undo it
                    grid[r][a], grid[r][b] = grid[r][b], grid[r][a]
            if not improved:                                           # local optimum reached
                break
        self.evaluate(individual)            # store cost + violations of the improved grid
        self.ls_time += time.perf_counter() - start

    def improve(self, individual):
        """Called by the GA for every new individual: local search with probability ls_rate."""
        if self.ls_rate > 0 and self.rng.random() < self.ls_rate:
            self.local_search(individual)
        return individual

    def extra_metrics(self):
        return {
            "ls_rate": self.ls_rate,
            "ls_passes": self.ls_passes,
            "ls_applications": self.ls_applications,
            "ls_tried_moves": self.ls_tried_moves,
            "ls_accepted_moves": self.ls_accepted_moves,
            "ls_time": round(self.ls_time, 4),
        }
