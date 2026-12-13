"""Flask API: endpoints, validation, streaming results, error handling, history downsampling."""
import json

import pytest

import app as api
from presets import PRESET_NAMES, pdf_example_6x6
from helpers import row_cage_puzzle, unsatisfiable_puzzle

PDF = pdf_example_6x6().to_dict()


@pytest.fixture()
def client():
    api.app.config["TESTING"] = True
    return api.app.test_client()


def events(resp):
    return [json.loads(line) for line in resp.get_data(as_text=True).splitlines() if line.strip()]


def results(resp):
    return [e["result"] for e in events(resp) if e["type"] == "result"]


# ---------------------------------------------------------------- simple GET endpoints
def test_presets(client):
    r = client.get("/api/presets")
    assert r.status_code == 200 and r.get_json() == PRESET_NAMES
    p = client.get("/api/presets/" + PRESET_NAMES[0]).get_json()
    assert p["size"] == 6 and len(p["cages"]) == 15
    bad = client.get("/api/presets/nope")
    assert bad.status_code == 404 and "error" in bad.get_json()


def test_unknown_route_and_method_are_json(client):
    r = client.get("/nothing")
    assert r.status_code == 404 and "error" in r.get_json()
    r = client.get("/api/nothing")                      # matched by the CORS OPTIONS route -> 405
    assert r.status_code in (404, 405) and "error" in r.get_json()
    r = client.get("/api/solve")
    assert r.status_code == 405 and "error" in r.get_json()


# ---------------------------------------------------------------- generate
@pytest.mark.parametrize("size", [3, 4, 5, 6, 7, 8, 9])
def test_generate(client, size):
    r = client.post("/api/generate", json={"size": size, "seed": 3})
    assert r.status_code == 200
    d = r.get_json()
    assert d["size"] == size
    assert d["meta"]["uniqueness"] == ("unique" if size <= 7 else "not_checked")
    assert "solution" not in d                        # the hidden solution is never sent


def test_generate_gives_different_puzzles(client):
    a = client.post("/api/generate", json={"size": 5}).get_json()["cages"]
    b = client.post("/api/generate", json={"size": 5}).get_json()["cages"]
    c = client.post("/api/generate", json={"size": 5}).get_json()["cages"]
    assert not (a == b == c)


@pytest.mark.parametrize("size", [2, 10, "abc", 6.5, True, None])
def test_generate_rejects_bad_size(client, size):
    r = client.post("/api/generate", json={"size": size})
    assert r.status_code == 400 and "error" in r.get_json()


def test_invalid_json_is_400(client):
    for url in ("/api/generate", "/api/analyze", "/api/solve", "/api/compare"):
        r = client.post(url, data="{not json", content_type="application/json")
        assert r.status_code == 400 and "JSON" in r.get_json()["error"]
    r = client.post("/api/solve", data="[1,2]", content_type="application/json")
    assert r.status_code == 400


# ---------------------------------------------------------------- analyze
def test_analyze_statuses(client):
    def an(p):
        return client.post("/api/analyze", json={"puzzle": p}).get_json()
    assert an(PDF)["status"] == "unique" and an(PDF)["solutions"] == 1
    assert an(row_cage_puzzle(4).to_dict())["status"] == "multiple"
    assert an(unsatisfiable_puzzle().to_dict())["status"] == "none"


def test_analyze_unknown_when_node_cap_hit(client, monkeypatch):
    monkeypatch.setattr(api, "ANALYZE_NODE_CAP", 20)
    d = client.post("/api/analyze", json={"puzzle": row_cage_puzzle(4).to_dict()}).get_json()
    assert d["status"] == "unknown" and d["solutions"] is None and d["complete"] is False


def test_analyze_invalid_op_plus_other_error_no_crash(client):
    # regression for the KeyError in the cage label
    bad = {"size": 2, "cages": [{"cells": [[0, 0], [1, 1]], "op": "^", "target": 3},
                                {"cells": [[0, 1], [1, 0]], "op": "+", "target": 3}]}
    r = client.post("/api/analyze", json={"puzzle": bad})
    d = r.get_json()
    assert r.status_code == 200 and d["valid"] is False
    assert any("unsupported" in p for p in d["problems"])


@pytest.mark.parametrize("puzzle,needle", [
    ({"size": 2, "cages": [{"cells": [[0, 0], [0, 1]], "op": "+", "target": 3}]}, "not covered"),
    ({"size": 2, "cages": [{"cells": [[0, 0], [0, 1]], "op": "+", "target": 3},
                           {"cells": [[0, 1], [1, 1]], "op": "+", "target": 3},
                           {"cells": [[1, 0]], "op": "=", "target": 1}]}, "more than one cage"),
    ({"size": 2, "cages": [{"cells": [[0, 0], [1, 1]], "op": "+", "target": 3},
                           {"cells": [[0, 1], [1, 0]], "op": "+", "target": 3}]}, "not connected"),
    ({"size": 2, "cages": [{"cells": [[0, 0], [0, 9]], "op": "+", "target": 3}]}, "outside the grid"),
    ({"size": 2, "cages": [{"cells": [[0, 0], [0, 1]], "op": "+", "target": 0}]}, "positive"),
    ({"size": 12, "cages": []}, "between 2 and 9"),
])
def test_analyze_reports_structural_problems(client, puzzle, needle):
    d = client.post("/api/analyze", json={"puzzle": puzzle}).get_json()
    assert d["valid"] is False and any(needle in p for p in d["problems"])


def test_analyze_malformed(client):
    for p in (None, {"size": 6}, {"size": 6.5, "cages": []}, {"size": 2, "cages": [{"op": "+"}]}):
        d = client.post("/api/analyze", json={"puzzle": p}).get_json()
        assert d["valid"] is False and d["problems"]


# ---------------------------------------------------------------- solve
@pytest.mark.parametrize("algo,params", [
    ("backtracking", {"mrv": True}), ("backtracking", {"mrv": False}),
    ("genetic", {"population": 300, "generations": 1500, "seed": 0}),
    ("memetic", {"seed": 1}),
])
def test_solve_each_algorithm(client, algo, params):
    r = client.post("/api/solve", json={"puzzle": PDF, "algorithm": algo, "params": params,
                                        "animate": True, "delay": 0})
    assert r.status_code == 200
    ev = events(r)
    assert ev[0]["type"] == "start" and ev[-1]["type"] == "done"
    assert any(e["type"] == "progress" for e in ev)
    (res,) = results(r)
    assert res["correct"] is True and res["errors"] == [] and res["badCells"] == []


def test_solve_with_all_operator_options(client):
    params = {"population": 120, "generations": 400, "selection": "roulette", "crossoverMethod": "one_point",
              "mutationMethod": "random_swap", "survivor": "mu_plus_lambda", "elitism": 0,
              "crossoverRate": 0.8, "mutation": 0.3, "tournamentSize": 4, "stagnation": 0, "seed": 5,
              "lsRate": 1.0, "lsPasses": 2}
    r = client.post("/api/solve", json={"puzzle": PDF, "algorithm": "memetic", "params": params,
                                        "animate": False})
    (res,) = results(r)
    m = res["metrics"]
    assert m["selection"] == "roulette" and m["crossover"] == "one_point" and m["survivor"] == "mu_plus_lambda"
    assert m["mutation"] == "random_swap" and m["ls_rate"] == 1.0 and m["ls_passes"] == 2 and m["seed"] == 5
    assert res["correct"] == (m["violations_left"] == 0)


def test_failed_ga_run_is_not_shown_as_solved(client):
    r = client.post("/api/solve", json={"puzzle": PDF, "algorithm": "genetic", "animate": False,
                                        "params": {"population": 10, "generations": 3, "seed": 3}})
    (res,) = results(r)
    assert res["correct"] is False and res["solved"] is False
    assert res["metrics"]["violations_left"] > 0 and res["errors"] and res["badCells"]


def test_unsolvable_puzzle_backtracking(client):
    r = client.post("/api/solve", json={"puzzle": unsatisfiable_puzzle().to_dict(),
                                        "algorithm": "backtracking", "animate": False})
    (res,) = results(r)
    assert res["grid"] is None and res["correct"] is False
    assert res["metrics"]["status"] == "no_solution"


@pytest.mark.parametrize("algo,params,needle", [
    ("genetic", {"population": 3.7}, "integer"),         # no silent truncation to 3
    ("genetic", {"population": 5}, "between"),
    ("genetic", {"mutation": "abc"}, "number"),
    ("genetic", {"mutation": 2}, "between"),
    ("genetic", {"selection": "best"}, "one of"),
    ("genetic", {"crossoverMethod": "pmx"}, "one of"),
    ("genetic", {"population": 20, "elitism": 20}, "smaller"),
    ("genetic", {"population": 20, "tournamentSize": 21}, "exceed"),
    ("genetic", {"seed": -1}, "between"),
    ("memetic", {"lsPasses": 0}, "between"),
    ("memetic", {"lsRate": 1.5}, "between"),
    ("genetic", {"selection": "rank"}, "one of"),             # removed option
    ("genetic", {"crossoverMethod": "two_point"}, "one of"),  # removed option
    ("genetic", {"mutationMethod": "mixed"}, "one of"),       # removed option
    ("backtracking", {"mrv": "no"}, "true or false"),
    ("simulated_annealing", {}, "Unknown algorithm"),
])
def test_solve_rejects_bad_parameters(client, algo, params, needle):
    r = client.post("/api/solve", json={"puzzle": PDF, "algorithm": algo, "params": params})
    assert r.status_code == 400 and needle in r.get_json()["error"]


def test_solve_rejects_invalid_puzzle(client):
    r = client.post("/api/solve", json={"puzzle": {"size": 2, "cages": []}, "algorithm": "backtracking"})
    assert r.status_code == 400 and "not covered" in r.get_json()["error"]
    r = client.post("/api/solve", json={"algorithm": "backtracking"})
    assert r.status_code == 400 and "puzzle" in r.get_json()["error"]


# ---------------------------------------------------------------- compare
def test_compare_runs_three_algorithms(client):
    params = {"genetic": {"population": 300, "generations": 1500, "seed": 0}, "memetic": {"seed": 0}}
    r = client.post("/api/compare", json={"puzzle": PDF, "params": params})
    res = results(r)
    assert [x["algorithm"] for x in res] == ["Backtracking", "Genetic Algorithm", "Memetic Algorithm"]
    assert all(x["correct"] for x in res)
    assert not any(e["type"] == "progress" for e in events(r))   # compare never animates


# ---------------------------------------------------------------- history downsampling
def test_downsample_history_keeps_real_generation_numbers():
    n = 1001
    hist = {"generation": list(range(n)), "best": [1000 - i for i in range(n)],
            "avg": [float(i) for i in range(n)], "evaluations": [10 * i for i in range(n)]}
    out = api.downsample_history(hist, limit=400)
    g = out["generation"]
    assert len(g) <= 400 and g[0] == 0 and g[-1] == 1000 and out["total_points"] == n
    assert all(b > a for a, b in zip(g, g[1:]))
    assert all(out["best"][k] == 1000 - g[k] for k in range(len(g)))   # values stay aligned
    assert all(out["evaluations"][k] == 10 * g[k] for k in range(len(g)))
    short = api.downsample_history({"generation": [0, 1, 2], "best": [3, 2, 1]})
    assert short["generation"] == [0, 1, 2]


def test_long_run_history_through_the_api(client):
    r = client.post("/api/solve", json={"puzzle": PDF, "algorithm": "genetic", "animate": False,
                                        "params": {"population": 10, "generations": 900, "seed": 1,
                                                   "stagnation": 0}})
    (res,) = results(r)
    h = res["history"]
    gens_run = res["metrics"]["generations_run"]
    assert h["generation"][0] == 0 and h["generation"][-1] == gens_run
    assert len(h["generation"]) == len(h["best"]) == len(h["avg"]) == len(h["best_so_far"])
    if gens_run + 1 > 400:
        assert len(h["generation"]) <= 400 and h["total_points"] == gens_run + 1
