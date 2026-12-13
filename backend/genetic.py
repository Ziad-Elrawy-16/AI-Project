"""
genetic.py - Genetic Algorithm for KenKen.  memetic.py reuses this class and adds local search.

Encoding : an individual (chromosome) is a full N x N grid in which every ROW is a permutation
           of 1..N (a gene = one cell, an allele = its digit).  So the row rule always holds and
           the search space is (N!)^N grids instead of N^(N*N).
Cost     : KenKenPuzzle.cost = repeated column digits + cage errors   (MINIMISED, 0 = solved)
Fitness  : 1 / (1 + cost)                                             (MAXIMISED, 1 = solved)

The algorithm (see run()):
  0. create a random population (rows are random permutations that respect the single-cage
     limits where possible) and evaluate it
  repeat until a stopping condition holds:
  1. parent selection   : tournament | roulette wheel
  2. crossover          : uniform | one_point   (children inherit WHOLE rows)
  3. mutation           : swap two cells inside a row (random_swap | guided_swap)
  4. evaluation         : cost of every child     (the MA also improves each child here)
  5. survivor selection : generational + elitism | mu_plus_lambda
  6. stagnation         : no new best for stagnation_limit generations -> random immigrants
  stopping conditions   : solved | max generations | time limit | Stop button
"""
import random
import time

from kenken_core import SolveResult, SolveStopped, fitness_from_cost

SELECTION_METHODS = ("tournament", "roulette")
CROSSOVER_METHODS = ("uniform", "one_point")
MUTATION_METHODS = ("guided_swap", "random_swap")
SURVIVOR_METHODS = ("generational", "mu_plus_lambda")


class Individual:
    """One candidate solution: a grid plus its cost and number of violated rules."""

    def __init__(self, grid):
        self.grid = grid
        self.cost = 0.0
        self.violations = 0

    def copy(self):
        other = Individual([row[:] for row in self.grid])
        other.cost = self.cost
        other.violations = self.violations
        return other


def check_rate(name, value):
    if isinstance(value, bool) or not (isinstance(value, (int, float)) and 0.0 <= value <= 1.0):
        raise ValueError(f"{name} must be between 0 and 1.")


def check_int(name, value, low, high=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < low or (high is not None and value > high):
        limit = f"between {low} and {high}" if high is not None else f">= {low}"
        raise ValueError(f"{name} must be an integer {limit}.")


def check_choice(name, value, allowed):
    if value not in allowed:
        raise ValueError(f"{name} must be one of {', '.join(allowed)} (got {value!r}).")


class GeneticSolver:
    name = "Genetic Algorithm"

    def __init__(self, puzzle, population_size=200, generations=1000, mutation_rate=0.25,
                 crossover_rate=0.9, elitism=2, tournament_size=3, stagnation_limit=40,
                 immigrant_fraction=0.3, selection="tournament", crossover="uniform",
                 mutation="guided_swap", survivor="generational", time_limit=None,
                 seed=None, callback=None, stop_event=None):
        # ---- check the parameters (a clear error instead of strange behaviour)
        check_int("population_size", population_size, 2)
        check_int("generations", generations, 0)
        check_rate("mutation_rate", mutation_rate)
        check_rate("crossover_rate", crossover_rate)
        check_rate("immigrant_fraction", immigrant_fraction)
        check_int("elitism", elitism, 0, population_size - 1)
        check_int("tournament_size", tournament_size, 1, population_size)
        check_int("stagnation_limit", stagnation_limit, 0)
        check_choice("selection", selection, SELECTION_METHODS)
        check_choice("crossover", crossover, CROSSOVER_METHODS)
        check_choice("mutation", mutation, MUTATION_METHODS)
        check_choice("survivor", survivor, SURVIVOR_METHODS)
        if time_limit is not None and not (isinstance(time_limit, (int, float)) and time_limit > 0):
            raise ValueError("time_limit must be a positive number of seconds or None.")

        self.puzzle = puzzle
        self.N = puzzle.N
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate           # chance that a row of a child gets a swap
        self.crossover_rate = crossover_rate         # chance that two parents are crossed
        self.elitism = elitism                       # best parents copied unchanged (generational)
        self.tournament_size = tournament_size
        self.stagnation_limit = stagnation_limit     # 0 = never inject immigrants
        self.immigrant_fraction = immigrant_fraction # share of the population replaced on stagnation
        self.selection_method = selection
        self.crossover_method = crossover
        self.mutation_method = mutation
        self.survivor_method = survivor
        self.time_limit = time_limit                 # seconds (None = no limit)
        self.seed = seed
        self.callback = callback                     # function(grid, text) for the live view
        self.stop_event = stop_event                 # set by the Stop button
        self.rng = random.Random(seed)               # one random generator -> reproducible runs
        self.allowed = self.build_allowed_digits()   # used to build the initial rows

        # counters
        self.evaluations = 0
        self.immigrants = 0
        self.best = None                             # best individual ever evaluated
        self.current_generation = 0
        self.solved_generation = None

    # ================================================================ 0. initial population
    def build_allowed_digits(self):
        """allowed[(r, c)] = digits that the cell's cage alone allows (rows/columns ignored).
        Example: in a two-cell "3/" cage of a 6x6 only 1, 2, 3, 6 can appear.
        Uses only the puzzle's cage rules, never a known solution."""
        allowed = {}
        for cage in self.puzzle.cages:
            for cell in cage.cells:
                allowed[tuple(cell)] = [v for v in range(1, self.N + 1)
                                 if cage.partial_ok([v], len(cage.cells) - 1, self.N)]
        return allowed

    def random_row(self, r):
        """A random permutation of 1..N for row r.  The cells are visited in random order and
        each takes a random unused digit that its cage allows (any unused digit if none)."""
        unused = list(range(1, self.N + 1))
        columns = list(range(self.N))
        self.rng.shuffle(columns)
        row = [0] * self.N
        for c in columns:
            choices = [d for d in unused if d in self.allowed[(r, c)]]
            if not choices:
                choices = unused
            digit = self.rng.choice(choices)
            unused.remove(digit)
            row[c] = digit
        return row

    def random_individual(self):
        grid = [self.random_row(r) for r in range(self.N)]
        return self.evaluate(Individual(grid))

    # ================================================================ cost
    def evaluate(self, individual):
        """Compute the cost and remember the best individual ever seen."""
        individual.cost, individual.violations = self.puzzle.cost(individual.grid)
        self.evaluations += 1
        if self.best is None or individual.cost < self.best.cost:
            self.best = individual.copy()
            if individual.violations == 0 and self.solved_generation is None:
                self.solved_generation = self.current_generation
        return individual

    # ================================================================ 1. parent selection
    def tournament(self, population):
        """Pick tournament_size individuals at random; the one with the lowest cost wins."""
        contestants = self.rng.sample(population, self.tournament_size)
        return min(contestants, key=lambda ind: ind.cost)

    def roulette_wheel(self, population, cumulative):
        """Spin once: an individual with a bigger fitness 1/(1+cost) has a bigger slice."""
        spin = self.rng.random()                     # 0 <= spin < 1
        for i, upper_bound in enumerate(cumulative):
            if spin < upper_bound:
                return population[i]
        return population[-1]                        # only reached through rounding

    def cumulative_probabilities(self, population):
        """Roulette wheel: p_i = f_i / sum(f), then the running total (as in the course notes)."""
        fitnesses = [fitness_from_cost(ind.cost) for ind in population]
        total = sum(fitnesses)
        cumulative = []
        running = 0.0
        for f in fitnesses:
            running += f / total
            cumulative.append(running)
        return cumulative

    def select_parent(self, population, cumulative):
        if self.selection_method == "tournament":
            return self.tournament(population)
        return self.roulette_wheel(population, cumulative)

    # ================================================================ 2. crossover
    def crossover(self, parent1, parent2):
        """Child grid made of whole rows of the two parents (so every row stays a permutation)."""
        if self.rng.random() >= self.crossover_rate:              # no crossover: copy parent 1
            return [row[:] for row in parent1.grid]
        child = []
        if self.crossover_method == "uniform":                     # each row from parent 1 or 2
            for r in range(self.N):
                if self.rng.random() < 0.5:
                    child.append(parent1.grid[r][:])
                else:
                    child.append(parent2.grid[r][:])
        else:                                                      # one_point: rows 0..cut-1 from parent 1
            cut = self.rng.randrange(1, self.N)
            for r in range(self.N):
                if r < cut:
                    child.append(parent1.grid[r][:])
                else:
                    child.append(parent2.grid[r][:])
        return child

    # ================================================================ 3. mutation
    def mutate(self, grid):
        """For every row, with probability mutation_rate, swap two cells of one row.
        random_swap: the first cell is any cell of that row.
        guided_swap: the first cell is a "bad" cell (in a wrong cage or with a repeated column
                     digit), chosen anywhere in the grid; if there is none, act like random_swap."""
        bad = None                                   # bad cells, computed only when needed
        for r in range(self.N):
            if self.rng.random() >= self.mutation_rate:
                continue
            row, i = r, self.rng.randrange(self.N)
            if self.mutation_method == "guided_swap":
                if bad is None:
                    bad = self.bad_cells(grid)
                if bad:
                    row, i = self.rng.choice(bad)
            j = self.rng.randrange(self.N - 1)       # a second position different from i
            if j >= i:
                j += 1
            grid[row][i], grid[row][j] = grid[row][j], grid[row][i]

    def bad_cells(self, grid):
        """Cells in a wrong cage or with a repeated digit in their column (sorted list)."""
        cells = set()
        for cage in self.puzzle.cages:
            if not cage.is_satisfied([grid[r][c] for r, c in cage.cells]):
                cells.update(cage.cells)
        for c in range(self.N):
            column = [grid[r][c] for r in range(self.N)]
            for r in range(self.N):
                if column.count(column[r]) > 1:
                    cells.add((r, c))
        return sorted(cells)

    # ================================================================ hooks for the MA
    def improve(self, individual):
        """The GA does nothing here; the Memetic Algorithm runs local search."""
        return individual

    def extra_metrics(self):
        return {}

    # ================================================================ helpers
    def record(self, history, population, generation, start):
        """Store the numbers of one generation (used for the convergence plots)."""
        costs = [ind.cost for ind in population]
        history["generation"].append(generation)
        history["best"].append(min(costs))
        history["avg"].append(sum(costs) / len(costs))
        history["best_so_far"].append(self.best.cost)
        different_grids = {tuple(tuple(row) for row in ind.grid) for ind in population}
        history["diversity"].append(100.0 * len(different_grids) / len(population))
        history["evaluations"].append(self.evaluations)
        history["time"].append(time.perf_counter() - start)

    def show(self, individual, text):
        if self.callback is not None:
            self.callback([row[:] for row in individual.grid], text)

    # ================================================================ main loop
    def run(self):
        start = time.perf_counter()
        P = self.population_size
        history = {"generation": [], "best": [], "avg": [], "best_so_far": [], "diversity": [],
                   "evaluations": [], "time": []}
        by_cost = lambda ind: ind.cost                # noqa: E731  (sort key: lowest cost first)

        # 0. initial population (generation 0)
        population = [self.improve(self.random_individual()) for _ in range(P)]
        population.sort(key=by_cost)
        self.record(history, population, 0, start)
        self.show(population[0], f"generation 0 | best cost {population[0].cost:.2f}")

        stagnant = 0                                 # generations without a new best-so-far
        last_best = self.best.cost
        generation = 0
        while True:
            # ---- stopping conditions
            if self.best.violations == 0:
                termination = "solved"
                break
            if generation >= self.generations:
                termination = "max_generations"
                break
            if self.time_limit is not None and time.perf_counter() - start >= self.time_limit:
                termination = "time_limit"
                break
            if self.stop_event is not None and self.stop_event.is_set():
                raise SolveStopped()

            generation += 1
            self.current_generation = generation

            # ---- 1-4. selection, crossover, mutation, evaluation (+ local search in the MA)
            cumulative = None
            if self.selection_method == "roulette":
                cumulative = self.cumulative_probabilities(population)
            if self.survivor_method == "generational":
                n_children = P - self.elitism
            else:
                n_children = P
            children = []
            while len(children) < n_children:
                parent1 = self.select_parent(population, cumulative)
                parent2 = self.select_parent(population, cumulative)
                child_grid = self.crossover(parent1, parent2)
                self.mutate(child_grid)
                child = self.evaluate(Individual(child_grid))
                children.append(self.improve(child))

            # ---- 5. survivor selection
            if self.survivor_method == "generational":
                # elitism: the best `elitism` parents survive, the children replace the rest
                elites = [ind.copy() for ind in population[:self.elitism]]   # population is sorted
                population = elites + children
            else:
                # (mu + lambda): parents and children compete, the best P survive
                population = sorted(population + children, key=by_cost)[:P]
            population.sort(key=by_cost)

            # ---- 6. stagnation: replace the worst individuals by random immigrants
            if self.best.cost < last_best:
                last_best = self.best.cost
                stagnant = 0
            else:
                stagnant += 1
            if self.stagnation_limit > 0 and stagnant >= self.stagnation_limit:
                k = min(int(P * self.immigrant_fraction), P - max(self.elitism, 1))
                for index in range(P - k, P):        # the worst k (never the best ones)
                    population[index] = self.improve(self.random_individual())
                self.immigrants += k
                population.sort(key=by_cost)
                stagnant = 0

            self.record(history, population, generation, start)
            self.show(population[0], f"generation {generation} | best cost {population[0].cost:.2f}")

        # ---- result: the best individual ever seen, checked independently
        elapsed = time.perf_counter() - start
        best = self.best
        correct = self.puzzle.verify(best.grid)[0]
        solved = best.violations == 0 and correct
        self.show(best, "finished")
        metrics = {
            "status": "solved" if solved else "not_solved",
            "termination_reason": termination,
            "generations_run": generation,
            "solved_at_generation": self.solved_generation if solved else None,
            "best_cost": round(best.cost, 3),
            "best_fitness": round(fitness_from_cost(best.cost), 4),
            "violations_left": best.violations,
            "evaluations": self.evaluations,
            "population_size": P,
            "mutation_rate": self.mutation_rate,
            "crossover_rate": self.crossover_rate,
            "selection": self.selection_method,
            "tournament_size": self.tournament_size,
            "crossover": self.crossover_method,
            "mutation": self.mutation_method,
            "survivor": self.survivor_method,
            "elitism": self.elitism if self.survivor_method == "generational" else "implicit (mu+lambda)",
            "stagnation_limit": self.stagnation_limit,
            "immigrants_injected": self.immigrants,
            "seed": self.seed,
        }
        metrics.update(self.extra_metrics())
        return SolveResult(self.name, solved, best.grid, elapsed, correct, metrics, history)
