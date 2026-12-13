"""
run_experiments.py - the experiments of the report (run from the project root):

    python experiments/run_experiments.py                   # all experiments (about 30 min, 2 cores)
    python experiments/run_experiments.py --exp A,E         # only some experiments
    python experiments/run_experiments.py --quick --out results_quick   # small trial run
then
    python experiments/make_plots.py                        # summary CSV + plots

Design
* One factor at a time: each experiment changes ONE setting of the BASELINE below.
* Every setting runs on the same puzzles with the same seeds 0..S-1; failed runs are kept.
* A run that appears in several experiments (e.g. the baseline in A, B, C ...) is computed once.
* Success = the returned grid passes the independent KenKenPuzzle.verify() check.

Experiments: A parent selection, B crossover, C mutation, D population size, E local search,
F survivor selection, G elitism, H mutation rate, I crossover rate,
J algorithm comparison (web-app defaults), J2 GA vs MA with the same settings,
J3 GA vs MA with the same time, K puzzle size.

Output files (folder --out, default results/):
    experiment_results.csv       one row per run (column "experiment" = A..K)
    convergence_history.json.gz  cost per generation of every GA/MA run
    experiment_config.json       baseline, settings, puzzles, seeds, command
"""
import argparse
import csv
import gzip
import json
import os
import platform
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

from backtracking import BacktrackingSolver          # noqa: E402  (needs the sys.path line above)
from genetic import GeneticSolver                     # noqa: E402
from kenken_core import generate_puzzle               # noqa: E402
from memetic import MemeticSolver                     # noqa: E402
from presets import PRESET_NAMES, get_preset          # noqa: E402

# ============================================================================ settings
# Baseline of the one-factor-at-a-time experiments: the GA defaults, but a smaller budget than
# the web app (300 x 1500) so that many seeds are affordable and the success rate is neither
# 0 % nor 100 % (otherwise the effect of a factor could not be seen).
BASELINE = dict(population_size=100, generations=300, mutation_rate=0.25, crossover_rate=0.9,
                selection="tournament", tournament_size=3, crossover="uniform",
                mutation="guided_swap", survivor="generational", elitism=2, stagnation_limit=40)
MA_LS = dict(ls_rate=0.6, ls_passes=3)                # default local search of the MA
APP_GA = dict(population_size=300, generations=1500)  # web-app defaults
APP_MA = dict(population_size=60, generations=300)
FACTOR_PUZZLES = ["PDF example 6x6", "Generated 6x6", "Generated 6x6 (b)", "Generated 7x7"]


def factor(title, settings, algo="GA"):
    """One-factor experiment.  settings = list of (label, changes to the baseline)."""
    configs = []
    for label, changes in settings:
        kwargs = dict(BASELINE)
        if algo == "MA":
            kwargs.update(MA_LS)
        kwargs.update(changes)
        configs.append({"label": label, "algo": algo, "kwargs": kwargs})
    return {"title": title, "configs": configs, "puzzles": FACTOR_PUZZLES}


def build_experiments(seeds, quick):
    E = {}
    E["A"] = factor("Parent selection", [
        ("Tournament (k=3)", {"selection": "tournament"}),
        ("Roulette wheel", {"selection": "roulette"})])
    E["B"] = factor("Crossover", [
        ("Uniform (row)", {"crossover": "uniform"}),
        ("One-point (row)", {"crossover": "one_point"})])
    E["C"] = factor("Mutation operator", [
        ("Guided swap", {"mutation": "guided_swap"}),
        ("Random swap", {"mutation": "random_swap"})])
    E["D"] = factor("Population size", [(str(n), {"population_size": n}) for n in (50, 100, 200, 300)])
    E["E"] = factor("Local search (Memetic)", [
        ("p_ls = 0 (no LS)", {"ls_rate": 0.0}),
        ("p_ls = 0.2", {"ls_rate": 0.2}),
        ("p_ls = 0.6", {"ls_rate": 0.6}),
        ("p_ls = 1.0", {"ls_rate": 1.0})], algo="MA")
    E["F"] = factor("Survivor selection", [
        ("Generational + elitism", {"survivor": "generational"}),
        ("(mu + lambda)", {"survivor": "mu_plus_lambda"})])
    E["G"] = factor("Elitism", [("0", {"elitism": 0}), ("1", {"elitism": 1}),
                                ("2", {"elitism": 2}), ("10", {"elitism": 10})])
    E["H"] = factor("Mutation rate", [(str(r), {"mutation_rate": r}) for r in (0.05, 0.10, 0.25, 0.50)])
    E["I"] = factor("Crossover rate", [(str(r), {"crossover_rate": r}) for r in (0.60, 0.80, 0.90, 1.00)])

    # J: default settings of the web app on all presets up to 7x7
    E["J"] = {"title": "Algorithm comparison (web-app default settings)",
              "puzzles": [name for name in PRESET_NAMES if "9x9" not in name],
              "configs": [{"label": "Backtracking", "algo": "BT", "kwargs": {"use_mrv": True}},
                          {"label": "GA (300 x 1500)", "algo": "GA", "kwargs": dict(APP_GA)},
                          {"label": "MA (60 x 300)", "algo": "MA", "kwargs": dict(APP_MA)}]}
    # J2: same settings for GA and MA, local search is the only difference
    E["J2"] = {"title": "GA vs MA with the same settings (local search is the only difference)",
               "puzzles": FACTOR_PUZZLES,
               "configs": [{"label": "GA", "algo": "GA", "kwargs": dict(BASELINE)},
                           {"label": "MA", "algo": "MA", "kwargs": dict(BASELINE, **MA_LS)}]}
    # J3: same time budget (local search costs time, so also compare at equal time)
    budget = 1.0 if quick else 3.0
    E["J3"] = {"title": f"GA vs MA with an equal time budget ({budget:g} s per run)",
               "puzzles": FACTOR_PUZZLES,
               "configs": [{"label": "GA", "algo": "GA",
                            "kwargs": dict(BASELINE, generations=10 ** 7, time_limit=budget)},
                           {"label": "MA", "algo": "MA",
                            "kwargs": dict(BASELINE, **MA_LS, generations=10 ** 7, time_limit=budget)}]}
    # K: puzzle size 4..9 (3 generated puzzles per size) + the official 6x6
    sizes = [4, 5, 6, 7] if quick else [4, 5, 6, 7, 8, 9]
    puzzle_seeds = (501,) if quick else (501, 502, 503)
    k_puzzles = ["PDF example 6x6"] + [f"GEN:{N}:{s}" for N in sizes for s in puzzle_seeds]
    E["K"] = {"title": "Puzzle size", "puzzles": k_puzzles,
              "configs": [{"label": "Backtracking", "algo": "BT", "kwargs": {"use_mrv": True}},
                          {"label": "MA (60 x 300)", "algo": "MA", "kwargs": dict(APP_MA)},
                          {"label": "GA (300 x 1500, 30 s cap)", "algo": "GA",
                           "kwargs": dict(APP_GA, time_limit=10.0 if quick else 30.0)}],
              "seeds_override": {"GA": min(seeds, 5), "MA": min(seeds, 5), "BT": 1}}
    for exp_id, experiment in E.items():
        experiment["id"] = exp_id
    return E


# ============================================================================ one run
loaded_puzzles = {}


def load_puzzle(name):
    """A preset name, or "GEN:N:seed" for a generated puzzle."""
    if name not in loaded_puzzles:
        if name.startswith("GEN:"):
            _, N, seed = name.split(":")
            puzzle, hidden_solution = generate_puzzle(int(N), seed=int(seed), unique=(int(N) <= 7))
            puzzle.name = name
        else:
            puzzle = get_preset(name)
        loaded_puzzles[name] = puzzle
    return loaded_puzzles[name]


def run_task(task):
    """Run one solver once.  Returns (task key, CSV row, history or None)."""
    algo, kwargs, seed = task["algo"], task["kwargs"], task["seed"]
    puzzle = load_puzzle(task["puzzle"])
    row = {"puzzle": task["puzzle"], "N": puzzle.N, "cages": len(puzzle.cages), "algorithm": algo, "seed": seed}
    history = None
    if algo == "BT":
        times = []
        for _ in range(3):                           # deterministic: repeated only to time it
            result = BacktrackingSolver(puzzle, **kwargs).solve()
            times.append(result.time)
        m = result.metrics
        row.update(solved=result.solved, correct=result.correct, time=sorted(times)[1],
                   termination_reason=m["status"], bt_nodes=m["recursive_calls"],
                   bt_backtracks=m["backtracks"])
    else:
        solver_class = GeneticSolver if algo == "GA" else MemeticSolver
        result = solver_class(puzzle, seed=seed, **kwargs).run()
        m = result.metrics
        row.update(solved=result.solved, correct=result.correct, time=result.time,
                   best_cost=m["best_cost"], violations_left=m["violations_left"],
                   termination_reason=m["termination_reason"], generations_run=m["generations_run"],
                   solved_at_generation=m["solved_at_generation"], evaluations=m["evaluations"],
                   immigrants=m["immigrants_injected"], ls_applications=m.get("ls_applications"),
                   ls_tried_moves=m.get("ls_tried_moves"), ls_accepted_moves=m.get("ls_accepted_moves"),
                   ls_time=m.get("ls_time"))
        history = {}
        for key in ("generation", "best", "avg", "best_so_far"):
            history[key] = [round(x, 4) if isinstance(x, float) else x for x in result.history[key]]
    return task["key"], row, history


# ============================================================================ main
RUN_FIELDS = ["experiment", "config", "puzzle", "N", "cages", "algorithm", "seed", "solved", "correct",
              "time", "best_cost", "violations_left", "termination_reason", "generations_run",
              "solved_at_generation", "evaluations", "immigrants", "ls_applications",
              "ls_tried_moves", "ls_accepted_moves", "ls_time", "bt_nodes", "bt_backtracks", "params"]


def main():
    parser = argparse.ArgumentParser(description="KenKen experiments (see the top of this file).")
    parser.add_argument("--exp", default="A,B,C,D,E,F,G,H,I,J,J2,J3,K")
    parser.add_argument("--seeds", type=int, default=None, help="seeds per setting (default 15, quick 3)")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="parallel processes")
    parser.add_argument("--out", default=os.path.join(ROOT, "results"))
    args = parser.parse_args()

    seeds = args.seeds or (3 if args.quick else 15)
    experiments = build_experiments(seeds, args.quick)
    wanted = [e.strip() for e in args.exp.split(",") if e.strip()]
    for e in wanted:
        if e not in experiments:
            sys.exit(f"unknown experiment {e!r}; choose from {', '.join(experiments)}")
        if args.quick and e != "K":
            experiments[e]["puzzles"] = experiments[e]["puzzles"][:2]
    os.makedirs(args.out, exist_ok=True)
    runs_path = os.path.join(args.out, "experiment_results.csv")
    history_path = os.path.join(args.out, "convergence_history.json.gz")
    config_path = os.path.join(args.out, "experiment_config.json")
    command = "python experiments/run_experiments.py " + " ".join(sys.argv[1:])

    # ---- list of runs; identical runs (same algorithm, settings, puzzle, seed) are done once
    tasks = {}
    members = []                                     # (experiment, label, task key, settings)
    for e in wanted:
        experiment = experiments[e]
        for cfg in experiment["configs"]:
            n_seeds = experiment.get("seeds_override", {}).get(cfg["algo"], seeds)
            for puzzle_name in experiment["puzzles"]:
                for seed in range(n_seeds):
                    key = json.dumps([cfg["algo"], cfg["kwargs"], puzzle_name, seed], sort_keys=True)
                    if key not in tasks:
                        tasks[key] = {"key": key, "algo": cfg["algo"], "kwargs": cfg["kwargs"],
                                      "puzzle": puzzle_name, "seed": seed}
                    members.append((e, cfg["label"], key, cfg["kwargs"]))
    print(f"{len(members)} experiment runs -> {len(tasks)} different solver runs, {args.jobs} process(es)", flush=True)

    # ---- run them in parallel (long GA runs on big puzzles first)
    order = sorted(tasks.values(), key=lambda t: (t["algo"] != "GA", -load_puzzle(t["puzzle"]).N))
    done = {}
    start = time.perf_counter()
    with Pool(args.jobs) as pool:
        for count, (key, row, history) in enumerate(pool.imap_unordered(run_task, order, chunksize=1), 1):
            done[key] = (row, history)
            if count % 50 == 0 or count == len(order):
                print(f"  {count}/{len(order)} runs  ({time.perf_counter() - start:.0f} s)", flush=True)

    # ---- write the files (rows of experiments that were not re-run are kept)
    rows, histories = [], []
    if os.path.exists(runs_path):
        with open(runs_path, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r["experiment"] not in wanted]
    if os.path.exists(history_path):
        with gzip.open(history_path, "rt", encoding="utf-8") as f:
            histories = [h for h in json.load(f) if h["experiment"] not in wanted]
    for e in wanted:
        solved = 0
        n_runs = 0
        for (exp_id, label, key, kwargs) in members:
            if exp_id != e:
                continue
            row, history = done[key]
            rows.append(dict(row, experiment=e, config=label, params=json.dumps(kwargs, sort_keys=True)))
            n_runs += 1
            solved += bool(row["correct"])
            if history is not None:
                histories.append({"experiment": e, "config": label, "puzzle": row["puzzle"], "seed": row["seed"],
                                  "solved": row["correct"], **history})
        print(f"experiment {e}: {n_runs} runs, {solved} verified solutions", flush=True)
    with open(runs_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RUN_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    with gzip.open(history_path, "wt", encoding="utf-8") as f:
        json.dump(histories, f, separators=(",", ":"))

    # ---- configuration file (settings of experiments that were not re-run are kept)
    config = {"baseline": BASELINE, "ma_local_search": MA_LS, "seeds_per_config": seeds,
              "quick": args.quick, "experiments": {}}
    if os.path.exists(config_path):
        with open(config_path) as f:
            config["experiments"] = {e: v for e, v in json.load(f).get("experiments", {}).items()
                                     if e not in wanted}
    for e in wanted:
        config["experiments"][e] = experiments[e]
    config["last_command"] = command
    config["python"] = sys.version.split()[0]
    config["platform"] = platform.platform()
    config["cpu_count"] = os.cpu_count()
    config["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    config["wall_time_s"] = round(time.perf_counter() - start)
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2, default=str)
    print("written", runs_path, history_path, config_path)
    print(f"total time {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
