"""Command-line benchmark:  python benchmark.py [runs] [preset names ...] [--csv out.csv]

Compares the 3 algorithms (default settings of the web app) on the presets, prints every run and
a per-algorithm summary (success rate, mean / median / std of the time).  The full controlled
experiments (one factor at a time, many seeds, plots) are in  experiments/run_experiments.py.
"""
import csv
import statistics
import sys
import time
from presets import PRESET_NAMES, get_preset
from backtracking import BacktrackingSolver
from genetic import GeneticSolver
from memetic import MemeticSolver


def run_all(puzzle, seed=0):
    return [
        BacktrackingSolver(puzzle).solve(),
        GeneticSolver(puzzle, population_size=300, generations=1500, seed=seed).run(),
        MemeticSolver(puzzle, population_size=60, generations=300, seed=seed).run(),
    ]


def print_summary(rows):
    print("\n=== summary (per algorithm, all presets/seeds) ===")
    for algo in ("Backtracking", "Genetic Algorithm", "Memetic Algorithm"):
        rs = [r for r in rows if r["algorithm"] == algo]
        if not rs:
            continue
        t = [r["time"] for r in rs]
        ok = sum(r["correct"] for r in rs)
        sd = statistics.stdev(t) if len(t) > 1 else 0.0
        print(f"  {algo:<18} success {ok}/{len(rs)}  time mean {statistics.mean(t):.3f}s "
              f"median {statistics.median(t):.3f}s std {sd:.3f}s")


if __name__ == "__main__":
    args = sys.argv[1:]
    out_csv = None
    if "--csv" in args:
        i = args.index("--csv")
        out_csv = args[i + 1]
        del args[i:i + 2]
    runs = int(args[0]) if args else 1
    names = args[1:] or PRESET_NAMES
    rows = []
    for name in names:
        puzzle = get_preset(name)
        print(f"\n=== {name} ({puzzle.N}x{puzzle.N}, {len(puzzle.cages)} cages) ===")
        for s in range(runs):
            for r in run_all(puzzle, seed=s):
                m = r.metrics
                extra = (f"bt={m['backtracks']} nodes={m['recursive_calls']}" if "backtracks" in m else
                         f"gens={m['generations_run']} viol={m['violations_left']} evals={m['evaluations']}")
                print(f"  seed {s} {r.algorithm:<18} correct={str(r.correct):<5} {r.time:7.3f}s  {extra}")
                rows.append({"puzzle": name, "seed": s, "algorithm": r.algorithm, "correct": r.correct,
                             "time": r.time, **{k: v for k, v in m.items() if not isinstance(v, dict)}})
    print_summary(rows)
    if out_csv:
        keys = sorted({k for r in rows for k in r})
        with open(out_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        print(f"\nCSV written to {out_csv}")
