# KenKen Puzzle Solver — Project 14 (AI310 / CS361)

A web application that solves KenKen (KenDoku) puzzles with three algorithms: **Backtracking**, a **Genetic Algorithm (GA)** and a **Memetic Algorithm (MA)**. The backend is Python (Flask) and the frontend is React (Vite + Tailwind CSS + daisyUI + HeroUI).
Arabic guide to every file: `GUIDE_AR.md`.
## 👥 Team Members

| Team Member | University ID |
| :--- | :---: |
| زياد محمد محمد الراوي | `212400451` |
| خالد احمد حمدي | `212400404` |
| عبدالرحمن محمد احمد ابراهيم نصار | `212400578` |
| نورهان هاني مصطفي | `212400850` |
| فاطمة الزهراء سيد أحمد أشرف | `212300315` |
| ميرام محمد عباس | `212401339` |
## Main features
* The official 6×6 puzzle from the project description, other preset puzzles, random puzzles from 3×3 to 9×9, and a custom-puzzle editor (draw cages, choose + − × ÷, set the target). Puzzles can be saved and loaded as `.json`.
* Input validation with clear error messages, and a check of whether a puzzle has no, one or several solutions.
* Each algorithm runs on its own, or **Compare all 3** runs them on the same puzzle.
* Live solving, **Stop** at any time, and an independent check of every returned grid. A failed GA/MA run is shown as *not solved*, with the violated cells in red.
* GA/MA settings: population size, generations, parent selection (tournament / roulette wheel), crossover (uniform / one-point) and its rate, mutation (guided swap / random swap) and its rate, survivor selection (generational + elitism / μ+λ), elitism, stagnation limit, seed. MA only: local-search rate p_ls and number of passes.
* **Separate GA and MA convergence charts** (best and average cost per generation) and a GA-vs-MA chart.

## The three algorithms
| Algorithm | File | Idea |
|---|---|---|
| Backtracking | `backend/backtracking.py` | Recursive search like the course's N-Queens code: pick an empty cell, try every digit that does not break its row, column or cage (`Cage.partial_ok`), recurse, undo on a dead end. Optional MRV cell order. Exact. |
| Genetic Algorithm | `backend/genetic.py` | Each row is a permutation of 1..N. **Cost** = repeated column digits + cage errors (minimised, 0 = solved); **fitness** = 1/(1+cost) (used by roulette). Selection, crossover, mutation, survivor selection, elitism, random immigrants. |
| Memetic Algorithm | `backend/memetic.py` | The same GA plus local search: with probability p_ls a new individual is improved by hill climbing on in-row swaps (a swap is kept only if the cost goes down). With p_ls = 0 it is identical to the GA. |

GA and MA never call Backtracking and never see a known solution. They are stochastic and are not guaranteed to solve every puzzle.

## Project structure
```
kenken-web/
├── backend/        app.py (Flask API), kenken_core.py (model, validation, cost/fitness, verify,
│                   generator), backtracking.py, genetic.py, memetic.py, presets.py, benchmark.py,
│                   test_solvers.py (self-test), tests/ (pytest), requirements.txt, pytest.ini
├── frontend/       React app: src/App.jsx, src/backendApi.js, src/components/*, index.html,
│                   package.json, package-lock.json, vite.config.js
├── experiments/    run_experiments.py (experiments A–K), make_plots.py (summary + plots)
├── results/        experiment results and plots (see below)
├── README.md
└── GUIDE_AR.md
```

## Required software
| Software | Recommended | Notes |
|---|---|---|
| Python | 3.12 or 3.13 | Tested with 3.13. Flask ≥ 3.0 needs Python ≥ 3.9. |
| Node.js | 20 LTS or 22 LTS | Vite 5 needs Node 18 or ≥ 20. |
| npm | 10 (comes with Node 20/22) | |
| VS Code | any recent version | Python extension recommended. |

Python packages (`backend/requirements.txt`): **Flask** to run the app; **pytest** for the tests; **matplotlib, numpy, pandas** for the experiments.
Versions used for the reported results and tests: Flask 3.1.3, pytest 9.1.1, numpy 2.5.3, pandas 3.0.5, matplotlib 3.11.2.
Frontend versions are fixed by `frontend/package-lock.json` (React 18.3.1, Vite 5.4.21, HeroUI 2.8.10, Tailwind CSS 4.3.5, daisyUI 5.8.0).

## Run on Windows (VS Code + PowerShell)
Open the `kenken-web` folder in VS Code and open **two** terminals (*Terminal → New Terminal*). Both must stay open.

```powershell
# Terminal 1 — backend
cd backend
py -m venv .venv                        # first time only
.\.venv\Scripts\Activate.ps1            # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
py -m pip install -r requirements.txt   # first time only
py app.py                               # API on http://127.0.0.1:5000
```

```powershell
# Terminal 2 — frontend
cd frontend
npm ci                                  # first time only (installs the exact versions from package-lock.json)
npm run dev                             # open http://localhost:5173
```
If the page says it cannot reach the Python backend, terminal 1 is not running. If port 5000 is busy: `$env:PORT=5001; py app.py` and change the target port in `frontend/vite.config.js`.
Production build: `cd frontend; npm run build; npm run preview` (http://localhost:4173).
macOS / Linux: use `python3` instead of `py` and `source .venv/bin/activate`.

## Tests
```powershell
cd backend
py -m pytest -q          # full test suite: 229 tests
py test_solvers.py       # self-test: the official 6x6 has exactly one solution (the printed one)
py benchmark.py 3        # quick 3-algorithm comparison in the terminal
```

## Experiments and results
```powershell
py experiments/run_experiments.py --jobs 2                        # full experiments (about 20 min on 2 cores)
py experiments/make_plots.py                                      # results/experiment_summary.csv + results/plots/
py experiments/run_experiments.py --quick --out results_quick     # small trial run (does not touch results/)
py experiments/make_plots.py --results results_quick
```
`--exp A,E` runs only some experiments and replaces only their rows.

| File in `results/` | Content |
|---|---|
| `experiment_results.csv` | One row per run (2,489 runs, successful and failed): experiment, setting, puzzle, seed, correct, best cost, time, generations, evaluations, local-search and backtracking counters, parameters |
| `convergence_history.json.gz` | Best, average and best-so-far cost per generation of every GA/MA run (used for the convergence plots) |
| `experiment_config.json` | Baseline, settings of every experiment, puzzles, seeds, command and environment |
| `experiment_summary.csv` | Success rate, mean/median/min/max of time, cost, generations, evaluations for every setting (`puzzle = ALL`) and per puzzle |
| `plots/` | 01–04 separate GA and MA convergence, 05 GA vs MA, 06–07 algorithm comparison, 08–16 the factors (parent selection, crossover, mutation, population size, local search, survivor selection, elitism, mutation rate, crossover rate), 17 equal time, 18 puzzle size, 19 cost of local search |

Experiments: A parent selection · B crossover · C mutation · D population size · E local search · F survivor selection · G elitism · H mutation rate · I crossover rate · J/J2/J3 Backtracking vs GA vs MA · K puzzle size.

## Known limitations
* GA and MA are stochastic: some runs fail within their budget; these runs are kept in the results.
* The experiments use 4 test puzzles × 15 seeds per setting and report descriptive statistics only, so small differences between settings may be noise.
* Times depend on the computer; compare algorithms on the same machine.
* The styled frontend (`npm ci`, `npm run build`) could not be built in the environment used to prepare this version, because the npm registry was unreachable there. The React code was compiled with esbuild and tested in a real browser against the real backend with the HeroUI components replaced by plain HTML. Run the commands above once locally to check the styled build.
