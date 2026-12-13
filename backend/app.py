"""
app.py - Flask web API.  All solving happens in Python; the React page only sends a puzzle
and the chosen settings, then draws what comes back.

GET  /api/presets            list of preset names
GET  /api/presets/<name>     one preset puzzle
POST /api/generate           {size, seed?}                  -> random puzzle (+ meta.uniqueness)
POST /api/analyze            {puzzle}                       -> problems + number of solutions
POST /api/solve              {puzzle, algorithm, params, animate, delay}
POST /api/compare            {puzzle, params}               -> runs the three algorithms
/api/solve and /api/compare answer with a stream of JSON lines (NDJSON):
    start, progress, result, done   (or stopped / error)
Closing the connection (Stop button) stops the running solver.
Every error is answered as JSON {"error": "..."}.
"""
import json
import os
import queue
import threading
import time

from flask import Flask, Response, jsonify, request, stream_with_context

from backtracking import BacktrackingSolver
from genetic import CROSSOVER_METHODS, MUTATION_METHODS, SELECTION_METHODS, SURVIVOR_METHODS, GeneticSolver
from kenken_core import KenKenPuzzle, SolveStopped, generate_puzzle, strict_int
from memetic import MemeticSolver
from presets import PRESET_NAMES, get_preset

app = Flask(__name__, static_folder=None)

ALGORITHMS = {"backtracking": "Backtracking", "genetic": "Genetic Algorithm", "memetic": "Memetic Algorithm"}
DEFAULT_SIZE = {"genetic": (300, 1500), "memetic": (60, 300)}     # (population, generations)
ANALYZE_NODE_CAP = 300000


# ============================================================================ errors and CORS
def error_response(message, code=400):
    return jsonify({"error": message}), code


@app.errorhandler(ValueError)
def handle_value_error(e):                # bad input anywhere in a route -> 400
    return error_response(str(e))


@app.errorhandler(404)
def handle_not_found(e):
    return error_response("Not found.", 404)


@app.errorhandler(405)
def handle_not_allowed(e):
    return error_response("Method not allowed.", 405)


@app.errorhandler(Exception)
def handle_unexpected(e):                 # never send an HTML error page
    code = getattr(e, "code", 500)
    if not isinstance(code, int) or code < 400:
        code = 500
    return error_response(f"Unexpected server error: {type(e).__name__}: {e}", code)


@app.after_request
def allow_other_origins(response):        # lets a page on another port call the API
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response


@app.route("/api/<path:anything>", methods=["OPTIONS"])
def options(anything):
    return ("", 204)


# ============================================================================ reading the input
def read_body():
    """The JSON body of the request (an empty body counts as {})."""
    if not request.data:
        return {}
    body = request.get_json(silent=True)
    if body is None:
        raise ValueError("Request body is not valid JSON.")
    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object.")
    return body


def read_puzzle(data):
    if data is None or data == {}:
        raise ValueError("Missing field 'puzzle'.")
    try:
        return KenKenPuzzle.from_dict(data)
    except ValueError as e:
        raise ValueError(f"Malformed puzzle: {e}")


def read_number(params, key, default, low, high, integer=False):
    """Read a number and check that it lies in [low, high].
    Integers are strict: 3.7 is rejected, never cut to 3."""
    value = params.get(key, default)
    if value is None:
        value = default
    try:
        if integer:
            number = strict_int(value, f"'{key}'")
        else:
            if isinstance(value, bool):
                raise ValueError
            number = float(value)
            if number != number or number in (float("inf"), float("-inf")):
                raise ValueError
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must be {'an integer' if integer else 'a number'}.")
    if not low <= number <= high:
        raise ValueError(f"'{key}' must be between {low} and {high}.")
    return number


def read_choice(params, key, default, allowed):
    value = params.get(key, default)
    if value is None:
        value = default
    if value not in allowed:
        raise ValueError(f"'{key}' must be one of: {', '.join(allowed)}.")
    return value


def read_flag(params, key, default):
    value = params.get(key, default)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ValueError(f"'{key}' must be true or false.")
    return value


def evolution_settings(algorithm, params):
    """Checked keyword arguments for GeneticSolver / MemeticSolver."""
    default_population, default_generations = DEFAULT_SIZE[algorithm]
    population = read_number(params, "population", default_population, 10, 3000, integer=True)
    elitism = read_number(params, "elitism", 2, 0, 3000, integer=True)
    if elitism >= population:
        raise ValueError("'elitism' must be smaller than 'population'.")
    tournament_size = read_number(params, "tournamentSize", 3, 1, 3000, integer=True)
    if tournament_size > population:
        raise ValueError("'tournamentSize' cannot exceed 'population'.")
    seed = params.get("seed")
    if seed in (None, ""):
        seed = None
    else:
        seed = read_number(params, "seed", 0, 0, 2 ** 31 - 1, integer=True)
    return {
        "population_size": population,
        "generations": read_number(params, "generations", default_generations, 1, 20000, integer=True),
        "mutation_rate": read_number(params, "mutation", 0.25, 0.0, 1.0),
        "crossover_rate": read_number(params, "crossoverRate", 0.9, 0.0, 1.0),
        "selection": read_choice(params, "selection", "tournament", SELECTION_METHODS),
        "tournament_size": tournament_size,
        "crossover": read_choice(params, "crossoverMethod", "uniform", CROSSOVER_METHODS),
        "mutation": read_choice(params, "mutationMethod", "guided_swap", MUTATION_METHODS),
        "survivor": read_choice(params, "survivor", "generational", SURVIVOR_METHODS),
        "elitism": elitism,
        "stagnation_limit": read_number(params, "stagnation", 40, 0, 20000, integer=True),
        "seed": seed,
    }


def make_solver(algorithm, puzzle, params, callback=None, stop_event=None, delay=0.0):
    if not isinstance(params, dict):
        raise ValueError("'params' must be a JSON object.")
    if algorithm == "backtracking":
        return BacktrackingSolver(puzzle, use_mrv=read_flag(params, "mrv", True), callback=callback,
                                  delay=delay, stop_event=stop_event)
    if algorithm == "genetic":
        return GeneticSolver(puzzle, callback=callback, stop_event=stop_event,
                             **evolution_settings(algorithm, params))
    if algorithm == "memetic":
        return MemeticSolver(puzzle, ls_rate=read_number(params, "lsRate", 0.6, 0.0, 1.0),
                             ls_passes=read_number(params, "lsPasses", 3, 1, 50, integer=True),
                             callback=callback, stop_event=stop_event,
                             **evolution_settings(algorithm, params))
    raise ValueError(f"Unknown algorithm {algorithm!r}")


# ============================================================================ sending the result
def downsample_history(history, limit=400):
    """Long runs: keep at most `limit` evenly spaced generations (always the first and the
    last).  history["generation"] keeps the REAL generation numbers for the chart."""
    if not history:
        return {}
    n = len(history.get("generation") or history.get("best") or [])
    if "generation" not in history:
        history = dict(history, generation=list(range(n)))
    if n <= limit:
        keep = list(range(n))
    else:
        keep = sorted({round(i * (n - 1) / (limit - 1)) for i in range(limit)})
    result = {}
    for key, values in history.items():
        if len(values) != n:
            continue
        picked = [values[i] for i in keep]
        if key in ("generation", "evaluations"):
            result[key] = picked
        else:
            result[key] = [round(float(v), 4) for v in picked]
    result["total_points"] = n
    return result


def result_to_json(result, puzzle):
    if result.grid:
        ok, errors = puzzle.verify(result.grid)
    else:
        ok, errors = False, ["No solution exists."]
    bad_cells = [] if ok or not result.grid else sorted(puzzle.violated_cells(result.grid))
    return {
        "algorithm": result.algorithm,
        "solved": result.solved,
        "correct": result.correct,
        "time": result.time,
        "grid": result.grid,
        "errors": errors,
        "badCells": [list(cell) for cell in bad_cells],
        "metrics": result.metrics,
        "history": downsample_history(result.history),
    }


def stream_jobs(puzzle, jobs, animate, delay):
    """Run the solvers in a background thread and send their events as JSON lines."""
    events = queue.Queue()
    stop = threading.Event()
    last_progress = [0.0]

    def on_progress(grid, info):                    # at most one progress event every 40 ms
        now = time.perf_counter()
        if now - last_progress[0] >= 0.04 or info in ("solution found", "finished"):
            last_progress[0] = now
            events.put({"type": "progress", "grid": grid, "info": info})

    def worker():
        try:
            for algorithm, params in jobs:
                solver = make_solver(algorithm, puzzle, params, on_progress if animate else None, stop, delay)
                events.put({"type": "start", "algorithm": ALGORITHMS[algorithm]})
                if algorithm == "backtracking":
                    result = solver.solve()
                else:
                    result = solver.run()
                events.put({"type": "result", "result": result_to_json(result, puzzle)})
            events.put({"type": "done"})
        except SolveStopped:
            events.put({"type": "stopped"})
        except Exception as e:
            events.put({"type": "error", "message": f"Solver error: {type(e).__name__}: {e}"})

    def send_lines():
        threading.Thread(target=worker, daemon=True).start()
        try:
            while True:
                try:
                    event = events.get(timeout=0.4)
                except queue.Empty:
                    yield "\n"                       # keep-alive (also notices a closed page)
                    continue
                yield json.dumps(event, separators=(",", ":")) + "\n"
                if event["type"] in ("done", "stopped", "error"):
                    return
        finally:
            stop.set()                               # the page closed the connection -> Stop

    return Response(stream_with_context(send_lines()), mimetype="application/x-ndjson",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def start_solving(body, jobs):
    """Shared by /api/solve and /api/compare: check everything first, then start the stream."""
    puzzle = read_puzzle(body.get("puzzle"))
    problems = puzzle.validate()
    if problems:
        raise ValueError(" ".join(problems))
    animate = body.get("animate", True)
    if not isinstance(animate, bool):
        raise ValueError("'animate' must be true or false.")
    delay = min(1.0, read_number(body, "delay", 0, 0, 10 ** 6) / 1000.0)
    for algorithm, params in jobs:
        make_solver(algorithm, puzzle, params)       # raises ValueError on a bad parameter
    return stream_jobs(puzzle, jobs, animate, delay)


# ============================================================================ routes
@app.get("/")
def home():
    return ("KenKen API is running.\n\n"
            "This is only the Python backend. Open the React interface instead:\n"
            "  cd frontend  ->  npm ci  ->  npm run dev   (then open http://localhost:5173)\n")


@app.get("/api/presets")
def presets():
    return jsonify(PRESET_NAMES)


@app.get("/api/presets/<name>")
def preset(name):
    if name not in PRESET_NAMES:
        return error_response("Unknown preset.", 404)
    return jsonify(get_preset(name).to_dict())


@app.post("/api/generate")
def generate():
    body = read_body()
    size = strict_int(body.get("size", 6), "size")
    seed = body.get("seed")
    seed = None if seed in (None, "") else strict_int(seed, "seed")
    if not 3 <= size <= 9:
        raise ValueError("size must be between 3 and 9.")
    puzzle, hidden_solution = generate_puzzle(size, seed=seed, unique=(size <= 7))   # solution is NOT sent
    data = puzzle.to_dict()
    data["meta"] = puzzle.meta
    return jsonify(data)


@app.post("/api/analyze")
def analyze():
    body = read_body()
    try:
        puzzle = read_puzzle(body.get("puzzle"))
        problems = puzzle.validate()
    except ValueError as e:
        problems = [str(e)]
    if problems:
        return jsonify({"valid": False, "problems": problems, "solutions": None, "status": "invalid"})
    analysis = BacktrackingSolver(puzzle, max_nodes=ANALYZE_NODE_CAP).analyze(limit=2)
    # "solutions": 0, 1, 2 (= two or more) or None (= unknown, search limit reached)
    count = {"none": 0, "unique": 1, "multiple": 2, "unknown": None}[analysis["status"]]
    return jsonify({"valid": True, "problems": [], "solutions": count, "status": analysis["status"],
                    "complete": analysis["complete"], "solutionsFound": analysis["solutions_found"],
                    "nodes": analysis["nodes"], "nodeCap": ANALYZE_NODE_CAP})


@app.post("/api/solve")
def solve():
    body = read_body()
    algorithm = body.get("algorithm")
    if algorithm not in ALGORITHMS:
        raise ValueError("Unknown algorithm (use backtracking, genetic or memetic).")
    params = body.get("params", {})
    if params is None:
        params = {}
    return start_solving(body, [(algorithm, params)])


@app.post("/api/compare")
def compare():
    body = read_body()
    body["animate"] = False
    params = body.get("params", {}) or {}
    if not isinstance(params, dict):
        raise ValueError("'params' must be a JSON object.")
    jobs = [(algorithm, params.get(algorithm) or {}) for algorithm in ALGORITHMS]
    return start_solving(body, jobs)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\nKenKen API (Python backend) is running on port {port}.")
    print("Keep this window open. In a SECOND terminal:  cd frontend  ->  npm run dev")
    print("Then open http://localhost:5173\n")
    app.run(host="127.0.0.1", port=port, threaded=True, debug=False)
