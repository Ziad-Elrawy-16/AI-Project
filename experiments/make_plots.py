"""
make_plots.py - turn the raw experiment results into a summary table and PNG plots.

Usage (project root):   python experiments/make_plots.py [--results results]

Reads   results/experiment_results.csv  and  results/convergence_history.json.gz
Writes  results/experiment_summary.csv   one row per (experiment, setting, puzzle);
                                         puzzle = "ALL" is the pooled row of a setting
        results/plots/*.png

Rules used for the numbers and plots
* Success = the returned grid passes the independent KenKenPuzzle.verify() check.
* Only simple descriptive statistics: counts, success rate, mean, median, min, max.
* Runs stop at different generations (a solved run stops early).  For BEST-SO-FAR curves a
  finished run keeps its final value (0 if solved) until the longest run ends - this is exact,
  because the best-so-far of a stopped run cannot change.  For AVERAGE-POPULATION curves the
  mean is taken over the runs that are still running at that generation.
"""
import argparse
import gzip
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2"]
ALGO_COLOR = {"BT": COLORS[0], "GA": COLORS[1], "MA": COLORS[2]}

plt.rcParams.update({
    "font.size": 10, "axes.titlesize": 11, "axes.grid": True, "grid.color": "#e6e6e6",
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "savefig.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 2.0, "axes.axisbelow": True,
})

FACTORS = {"A": ("Parent selection", "08_parent_selection_comparison"),
           "B": ("Crossover", "09_crossover_comparison"),
           "C": ("Mutation operator", "10_mutation_comparison"),
           "D": ("Population size", "11_population_size_comparison"),
           "E": ("Local search rate p_ls (Memetic)", "12_local_search_comparison"),
           "F": ("Survivor selection", "13_survivor_selection_comparison"),
           "G": ("Elitism (number of elites)", "14_elitism_comparison"),
           "H": ("Mutation rate", "15_mutation_rate_comparison"),
           "I": ("Crossover rate", "16_crossover_rate_comparison")}


# --------------------------------------------------------------------------- loading
def load(results):
    runs = pd.read_csv(os.path.join(results, "experiment_results.csv"), dtype={"config": str})
    runs["correct"] = runs["correct"].astype(str).str.lower() == "true"
    with gzip.open(os.path.join(results, "convergence_history.json.gz"), "rt", encoding="utf-8") as f:
        histories = json.load(f)
    return runs, histories


def settings_in_order(df):
    """Settings in the order they were defined (the first one is the baseline)."""
    return list(dict.fromkeys(df["config"]))


# --------------------------------------------------------------------------- summary table
def describe(group):
    """Descriptive numbers of a group of runs."""
    row = {"runs": len(group), "successes": int(group["correct"].sum())}
    row["success_rate"] = round(row["successes"] / row["runs"], 3)
    for column in ("time", "best_cost", "generations_run", "evaluations", "ls_tried_moves", "bt_nodes"):
        if column in group and group[column].notna().any():
            values = group[column].dropna().astype(float)
            row[f"{column}_mean"] = round(values.mean(), 4)
            row[f"{column}_median"] = round(values.median(), 4)
            row[f"{column}_min"] = round(values.min(), 4)
            row[f"{column}_max"] = round(values.max(), 4)
    solved = group[group["correct"]]
    if "solved_at_generation" in group and solved["solved_at_generation"].notna().any():
        row["solved_at_generation_median"] = float(solved["solved_at_generation"].astype(float).median())
    return row


def summary_table(runs):
    rows = []
    for experiment, df in runs.groupby("experiment", sort=False):
        for setting in settings_in_order(df):
            g = df[df["config"] == setting]
            rows.append({"experiment": experiment, "config": setting, "puzzle": "ALL", **describe(g)})
            for puzzle, gp in g.groupby("puzzle", sort=False):
                rows.append({"experiment": experiment, "config": setting, "puzzle": puzzle, **describe(gp)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- curves
def mean_curve(histories, key):
    """Mean curve over runs.  best_so_far: a stopped run keeps its last value.
    avg / best: mean over the runs that are still running."""
    longest = max(len(h[key]) for h in histories)
    if key == "best_so_far":
        padded = [h[key] + [h[key][-1]] * (longest - len(h[key])) for h in histories]
        return np.mean(padded, axis=0)
    curve = []
    for g in range(longest):
        values = [h[key][g] for h in histories if g < len(h[key])]
        curve.append(sum(values) / len(values))
    return np.array(curve)


def convergence_per_puzzle(histories, key, color, title, filename, out, ylabel):
    """One panel per puzzle: mean curve + light individual runs."""
    puzzles = list(dict.fromkeys(h["puzzle"] for h in histories))
    fig, axes = plt.subplots(1, len(puzzles), figsize=(3.6 * len(puzzles), 3.3), squeeze=False)
    for ax, puzzle in zip(axes[0], puzzles):
        hs = [h for h in histories if h["puzzle"] == puzzle]
        for h in hs:
            ax.plot(h[key], color=color, alpha=0.15, linewidth=0.8)
        ax.plot(mean_curve(hs, key), color=color, label="mean of runs")
        solved = sum(1 for h in hs if h["solved"])
        ax.set_title(f"{puzzle}\n(solved {solved}/{len(hs)})", fontsize=9)
        ax.set_xlabel("generation")
        ax.set_ylim(bottom=0)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    axes[0][0].set_ylabel(ylabel)
    axes[0][0].legend(loc="upper right", fontsize=8)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(os.path.join(out, filename))
    plt.close(fig)


def ga_vs_ma(histories, out, puzzle="PDF example 6x6"):
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for label, color in (("GA", ALGO_COLOR["GA"]), ("MA", ALGO_COLOR["MA"])):
        hs = [h for h in histories if h["config"] == label and h["puzzle"] == puzzle]
        if hs:
            solved = sum(1 for h in hs if h["solved"])
            ax.plot(mean_curve(hs, "best_so_far"), color=color, label=f"{label} (solved {solved}/{len(hs)})")
    ax.set_xlabel("generation")
    ax.set_ylabel("mean best-so-far cost")
    ax.set_xscale("symlog", linthresh=10)
    ax.set_ylim(bottom=0)
    ax.set_title(f"GA vs MA, same settings (Experiment J2), {puzzle}")
    ax.legend()
    fig.savefig(os.path.join(out, "05_ga_vs_ma_convergence_comparison.png"))
    plt.close(fig)


# --------------------------------------------------------------------------- bar charts
def factor_figure(df, title, filename, out):
    """Left: success rate per setting.  Right: mean final best cost (0 = solved)."""
    settings = settings_in_order(df)
    rates = [df[df.config == s]["correct"].mean() * 100 for s in settings]
    costs = [df[df.config == s]["best_cost"].astype(float).mean() for s in settings]
    times = [df[df.config == s]["time"].astype(float).mean() for s in settings]
    colors = [COLORS[i % len(COLORS)] for i in range(len(settings))]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.6))
    bars = ax1.bar(settings, rates, color=colors)
    for bar, rate, t in zip(bars, rates, times):
        ax1.text(bar.get_x() + bar.get_width() / 2, rate + 1.5, f"{rate:.0f}%\n{t:.2f}s",
                 ha="center", fontsize=8)
    ax1.set_ylim(0, 115)
    ax1.set_ylabel("success rate (%)")
    ax1.set_title("Success rate (label: rate, mean time)")
    ax2.bar(settings, costs, color=colors)
    ax2.set_ylabel("mean final best cost")
    ax2.set_title("Final best cost (lower is better)")
    for ax in (ax1, ax2):
        ax.tick_params(axis="x", labelrotation=15)
    n = len(df) // len(settings)
    fig.suptitle(f"{title}: {n} runs per setting (4 puzzles x {n // 4} seeds)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, filename + ".png"))
    plt.close(fig)


def algorithm_comparison(df, out):
    """Experiment J: time per puzzle (log scale) and success rate per algorithm."""
    puzzles = list(dict.fromkeys(df["puzzle"]))
    settings = settings_in_order(df)
    algo_of = dict(zip(df["config"], df["algorithm"]))
    x = np.arange(len(puzzles))
    width = 0.8 / len(settings)
    fig, ax = plt.subplots(figsize=(10, 3.8))
    for k, s in enumerate(settings):
        means = [df[(df.config == s) & (df.puzzle == p)]["time"].astype(float).mean() for p in puzzles]
        ax.bar(x + (k - 1) * width, means, width, label=s, color=ALGO_COLOR[algo_of[s]])
    ax.set_yscale("log")
    ax.set_xticks(x, puzzles, rotation=20, ha="right")
    ax.set_ylabel("mean time (s, log scale)")
    ax.set_title("Execution time, web-app default settings (Experiment J; failed runs included)")
    ax.legend()
    fig.savefig(os.path.join(out, "06_execution_time_comparison.png"))
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 3.8))
    for k, s in enumerate(settings):
        rates = [df[(df.config == s) & (df.puzzle == p)]["correct"].mean() * 100 for p in puzzles]
        ax.bar(x + (k - 1) * width, rates, width, label=s, color=ALGO_COLOR[algo_of[s]])
    ax.set_xticks(x, puzzles, rotation=20, ha="right")
    ax.set_ylim(0, 110)
    ax.set_ylabel("success rate (%)")
    ax.set_title("Success rate, web-app default settings (Experiment J)")
    ax.legend(loc="lower left")
    fig.savefig(os.path.join(out, "07_success_rate_comparison.png"))
    plt.close(fig)


def equal_time_figure(df, out):
    """Experiment J3: GA and MA with the same time budget per run."""
    puzzles = list(dict.fromkeys(df["puzzle"]))
    x = np.arange(len(puzzles))
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for k, s in enumerate(["GA", "MA"]):
        rates = [df[(df.config == s) & (df.puzzle == p)]["correct"].mean() * 100 for p in puzzles]
        ax.bar(x + (k - 0.5) * 0.38, rates, 0.38, label=s, color=ALGO_COLOR[s])
    ax.set_xticks(x, puzzles, rotation=15, ha="right")
    ax.set_ylim(0, 110)
    ax.set_ylabel("success rate (%)")
    ax.set_title("GA vs MA with the same time budget per run (Experiment J3)")
    ax.legend()
    fig.savefig(os.path.join(out, "17_runtime_budget_ga_vs_ma.png"))
    plt.close(fig)


def size_figure(df, out):
    """Experiment K: time and success rate against the grid size N."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.6))
    for s in settings_in_order(df):
        g = df[df.config == s]
        algo = g["algorithm"].iloc[0]
        by_n = g.groupby("N")
        ax1.plot(by_n["time"].median().index, by_n["time"].median().values, "o-", label=s, color=ALGO_COLOR[algo])
        ax2.plot(by_n["correct"].mean().index, by_n["correct"].mean().values * 100, "o-", label=s,
                 color=ALGO_COLOR[algo])
    ax1.set_yscale("log")
    ax1.set_xlabel("grid size N")
    ax1.set_ylabel("median time (s, log scale)")
    ax1.set_title("Time vs puzzle size")
    ax2.set_xlabel("grid size N")
    ax2.set_ylabel("success rate (%)")
    ax2.set_ylim(0, 105)
    ax2.set_title("Success rate vs puzzle size")
    ax2.legend(fontsize=8)
    fig.suptitle("Experiment K: generated puzzles of size 4..9 (+ the official 6x6)")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "18_puzzle_size_scaling.png"))
    plt.close(fig)


def local_search_cost_figure(df, out):
    """Experiment E: what local search costs (tried moves, time) and what it gives (success)."""
    settings = settings_in_order(df)
    tried = [df[df.config == s]["ls_tried_moves"].astype(float).mean() for s in settings]
    times = [df[df.config == s]["time"].astype(float).mean() for s in settings]
    rates = [df[df.config == s]["correct"].mean() * 100 for s in settings]
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(12, 3.4))
    ax1.bar(settings, rates, color=ALGO_COLOR["MA"])
    ax1.set_ylim(0, 110)
    ax1.set_title("success rate (%)")
    ax2.bar(settings, tried, color=COLORS[3])
    ax2.set_title("mean LS moves tried per run")
    ax3.bar(settings, times, color=COLORS[5])
    ax3.set_title("mean time per run (s)")
    for ax in (ax1, ax2, ax3):
        ax.tick_params(axis="x", labelrotation=15)
    fig.suptitle("Experiment E: benefit and cost of local search")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "19_local_search_cost.png"))
    plt.close(fig)


# --------------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=os.path.join(ROOT, "results"))
    args = parser.parse_args()
    runs, histories = load(args.results)
    out = os.path.join(args.results, "plots")
    os.makedirs(out, exist_ok=True)

    table = summary_table(runs)
    table.to_csv(os.path.join(args.results, "experiment_summary.csv"), index=False)

    def histories_of(experiment, config):
        return [h for h in histories if h["experiment"] == experiment and h["config"] == config]

    # separate GA and MA plots across the generations (baseline GA = J2 "GA", MA = J2 "MA")
    ga, ma = histories_of("J2", "GA"), histories_of("J2", "MA")
    if ga and ma:
        convergence_per_puzzle(ga, "best_so_far", ALGO_COLOR["GA"], "Genetic Algorithm: best-so-far cost per generation",
                               "01_ga_best_fitness_vs_generations.png", out, "best-so-far cost")
        convergence_per_puzzle(ma, "best_so_far", ALGO_COLOR["MA"], "Memetic Algorithm: best-so-far cost per generation",
                               "02_ma_best_fitness_vs_generations.png", out, "best-so-far cost")
        convergence_per_puzzle(ga, "avg", ALGO_COLOR["GA"], "Genetic Algorithm: average population cost per generation",
                               "03_ga_average_fitness_vs_generations.png", out, "average cost")
        convergence_per_puzzle(ma, "avg", ALGO_COLOR["MA"], "Memetic Algorithm: average population cost per generation",
                               "04_ma_average_fitness_vs_generations.png", out, "average cost")
        ga_vs_ma([h for h in histories if h["experiment"] == "J2"], out)
    for experiment, (title, filename) in FACTORS.items():
        df = runs[runs.experiment == experiment]
        if not df.empty:
            factor_figure(df, title, filename, out)
    if (runs.experiment == "J").any():
        algorithm_comparison(runs[runs.experiment == "J"], out)
    if (runs.experiment == "J3").any():
        equal_time_figure(runs[runs.experiment == "J3"], out)
    if (runs.experiment == "K").any():
        size_figure(runs[runs.experiment == "K"], out)
    if (runs.experiment == "E").any():
        local_search_cost_figure(runs[runs.experiment == "E"], out)

    pooled = table[table.puzzle == "ALL"]
    print(pooled[["experiment", "config", "runs", "successes", "success_rate", "time_mean"]].to_string(index=False))
    print("written", os.path.join(args.results, "experiment_summary.csv"), "and", out)


if __name__ == "__main__":
    main()
