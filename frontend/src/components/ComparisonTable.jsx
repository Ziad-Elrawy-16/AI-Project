import React from "react";
import { formatDuration } from "../puzzleHelpers.js";

const ALGORITHM_ORDER = ["Backtracking", "Genetic Algorithm", "Memetic Algorithm"];

export default function ComparisonTable({ resultsByAlgorithm }) {
  const orderedResults = ALGORITHM_ORDER.map((algorithmName) => resultsByAlgorithm[algorithmName]).filter(Boolean);
  if (orderedResults.length < 2) return null;

  const slowestTime = Math.max(...orderedResults.map((result) => result.time));
  const correctTimes = orderedResults.filter((result) => result.correct).map((result) => result.time);
  const fastestCorrectTime = correctTimes.length > 0 ? Math.min(...correctTimes) : null;

  return (
    <div className="card bg-base-100 shadow-md">
      <div className="card-body gap-3 p-4">
        <div className="text-base font-bold">Comparison</div>
        <div className="text-xs text-base-content/60">
          Same puzzle for all three. Backtracking effort is counted in search nodes, GA/MA effort in generations and
          cost evaluations — these units are not directly comparable, the time is.
        </div>
        <div className="flex flex-col divide-y divide-base-200">
          {orderedResults.map((result) => {
            const metrics = result.metrics;
            const effortText =
              "backtracks" in metrics
                ? `${metrics.recursive_calls} nodes · ${metrics.backtracks} backtracks`
                : `${metrics.generations_run} generations · ${metrics.evaluations} cost evaluations` +
                  (metrics.ls_tried_moves ? ` · ${metrics.ls_tried_moves} LS moves` : "") +
                  ` · best cost ${metrics.best_cost}`;
            const isFastestCorrect = result.correct && result.time === fastestCorrectTime;
            return (
              <div key={result.algorithm} className="flex flex-col gap-2 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-semibold">{result.algorithm}</div>
                  {result.correct ? (
                    <span className="badge badge-success">Correct</span>
                  ) : result.grid ? (
                    <span className="badge badge-error">{metrics.violations_left} violation(s)</span>
                  ) : (
                    <span className="badge badge-error">No solution</span>
                  )}
                </div>
                <progress
                  className={`progress w-full ${isFastestCorrect ? "progress-success" : "progress-primary"}`}
                  value={Math.max(result.time, slowestTime * 0.03)}
                  max={slowestTime}
                />
                <div className="flex flex-wrap justify-between gap-2 text-sm text-base-content/70">
                  <span>{formatDuration(result.time)}</span>
                  <span>{effortText}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
