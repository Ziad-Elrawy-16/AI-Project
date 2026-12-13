import React from "react";
import { formatDuration } from "../puzzleHelpers.js";

const TERMINATION_TEXT = {
  solved: "solution found",
  max_generations: "generation limit reached",
  time_limit: "time limit reached",
  no_solution: "whole search tree explored — no solution exists",
  node_limit: "search node limit reached (nothing proven)",
};

function StatBox({ label, value }) {
  return (
    <div className="flex flex-col rounded-box bg-base-200 p-3">
      <span className="text-xs uppercase tracking-wide text-base-content/60">{label}</span>
      <span className="text-lg font-bold">{value}</span>
    </div>
  );
}

export default function ResultCard({ result }) {
  const metrics = result.metrics;
  const isBacktracking = "backtracks" in metrics;
  const isMemetic = result.algorithm.startsWith("Memetic");
  const finalDiversity = result.history?.diversity?.at(-1);

  let verdictBadge;
  if (result.correct) {
    verdictBadge = <span className="badge badge-success">✓ Verified correct</span>;
  } else if (result.grid) {
    verdictBadge = (
      <span className="badge badge-error">✗ {metrics.violations_left ?? result.errors.length} violation(s) left</span>
    );
  } else if (metrics.status === "node_limit") {
    verdictBadge = <span className="badge badge-warning">Stopped at the node limit</span>;
  } else {
    verdictBadge = <span className="badge badge-error">No solution exists</span>;
  }
  const terminationKey = metrics.termination_reason ?? metrics.status;

  return (
    <div className="card bg-base-100 shadow-md">
      <div className="card-body gap-3 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-lg font-bold">{result.algorithm}</div>
          {verdictBadge}
        </div>

        {terminationKey && (
          <div className="text-sm text-base-content/70">
            Stopped because: <span className="font-semibold">{TERMINATION_TEXT[terminationKey] ?? terminationKey}</span>
          </div>
        )}
        {!result.correct && result.grid && (
          <div className="rounded-box bg-error/10 p-2 text-sm text-error">
            Not solved: the board shows the best candidate found, with the violated cells in red. GA and MA are
            stochastic — try another seed, a larger population or more generations.
          </div>
        )}

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-2 xl:grid-cols-3">
          <StatBox label="Solution time" value={formatDuration(result.time)} />
          {isBacktracking ? (
            <>
              <StatBox label="Cell assignments" value={metrics.assignments} />
              <StatBox label="Backtracks" value={metrics.backtracks} />
              <StatBox label="Recursive calls" value={metrics.recursive_calls} />
              <StatBox label="Max depth" value={metrics.max_depth} />
              <StatBox label="MRV heuristic" value={metrics.mrv ? "on" : "off"} />
            </>
          ) : (
            <>
              <StatBox label="Generations run" value={metrics.generations_run} />
              <StatBox label="Solved at generation" value={metrics.solved_at_generation ?? "—"} />
              <StatBox label="Best cost" value={metrics.best_cost} />
              <StatBox label="Best fitness 1/(1+cost)" value={metrics.best_fitness} />
              <StatBox label="Cost evaluations" value={metrics.evaluations} />
              <StatBox label="Population" value={metrics.population_size} />
              <StatBox label="Violations left" value={metrics.violations_left} />
              <StatBox label="Selection" value={metrics.selection} />
              <StatBox label="Crossover" value={metrics.crossover} />
              <StatBox label="Mutation" value={metrics.mutation} />
              <StatBox label="Survivors" value={metrics.survivor} />
              <StatBox label="Seed" value={metrics.seed ?? "random"} />
              {isMemetic && <StatBox label="LS applications" value={metrics.ls_applications} />}
              {isMemetic && <StatBox label="LS moves tried" value={metrics.ls_tried_moves} />}
              {isMemetic && <StatBox label="LS moves accepted" value={metrics.ls_accepted_moves} />}
              {isMemetic && <StatBox label="LS time" value={formatDuration(metrics.ls_time ?? 0)} />}
              {finalDiversity !== undefined && <StatBox label="Final diversity" value={`${finalDiversity.toFixed(1)} %`} />}
            </>
          )}
        </div>

        {!result.correct && result.grid && result.errors.length > 0 && (
          <div className="flex flex-col gap-1 text-sm text-error">
            {result.errors.slice(0, 4).map((errorMessage, errorIndex) => (
              <div key={errorIndex}>• {errorMessage}</div>
            ))}
            {result.errors.length > 4 && <div>… and {result.errors.length - 4} more</div>}
          </div>
        )}
      </div>
    </div>
  );
}
