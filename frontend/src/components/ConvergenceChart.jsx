import React from "react";

// One chart per evolutionary algorithm (the project asks for SEPARATE GA and MA plots across
// generations) + one GA-vs-MA chart when both have been run.
// x axis = history.generation, the REAL generation numbers sent by the backend (long runs are
// downsampled, so the position in the array is not the generation number).

const ALGORITHM_STYLE = {
  "Genetic Algorithm": { stroke: "stroke-orange-500", fill: "fill-orange-500", legend: "bg-orange-500", short: "GA" },
  "Memetic Algorithm": { stroke: "stroke-indigo-600", fill: "fill-indigo-600", legend: "bg-indigo-600", short: "MA" },
};

const CHART_WIDTH = 520;
const CHART_HEIGHT = 240;
const MARGIN_LEFT = 46;
const MARGIN_RIGHT = 14;
const MARGIN_TOP = 14;
const MARGIN_BOTTOM = 38;

// turns a list of cost values into [generation, cost] points
const toPoints = (history, values) => values.map((cost, index) => [history.generation[index], cost]);

const formatTick = (value) => (value >= 100 ? value.toFixed(0) : value >= 10 ? value.toFixed(1) : value.toFixed(2));

function LineChart({ series }) {
  const allPoints = series.flatMap((oneSeries) => oneSeries.points);
  const highestGeneration = Math.max(...allPoints.map(([generation]) => generation), 1);
  const highestCost = Math.max(...allPoints.map(([, cost]) => cost), 1);
  const plotWidth = CHART_WIDTH - MARGIN_LEFT - MARGIN_RIGHT;
  const plotHeight = CHART_HEIGHT - MARGIN_TOP - MARGIN_BOTTOM;
  const toX = (generation) => MARGIN_LEFT + (generation / highestGeneration) * plotWidth;
  const toY = (cost) => MARGIN_TOP + (1 - cost / highestCost) * plotHeight;
  const fractions = [0, 0.25, 0.5, 0.75, 1];

  return (
    <svg viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`} className="mx-auto h-auto w-full max-w-xl" role="img">
      {fractions.map((fraction) => {
        const costValue = fraction * highestCost;
        return (
          <g key={`y-${fraction}`}>
            <line
              x1={MARGIN_LEFT}
              x2={CHART_WIDTH - MARGIN_RIGHT}
              y1={toY(costValue)}
              y2={toY(costValue)}
              className="stroke-slate-200"
            />
            <text x={MARGIN_LEFT - 6} y={toY(costValue) + 4} textAnchor="end" className="fill-slate-500 text-[10px]">
              {formatTick(costValue)}
            </text>
          </g>
        );
      })}
      {fractions.map((fraction) => {
        const generation = Math.round(fraction * highestGeneration);
        return (
          <text
            key={`x-${fraction}`}
            x={toX(generation)}
            y={CHART_HEIGHT - MARGIN_BOTTOM + 14}
            textAnchor="middle"
            className="fill-slate-500 text-[10px]"
          >
            {generation}
          </text>
        );
      })}
      <text
        x={(MARGIN_LEFT + CHART_WIDTH - MARGIN_RIGHT) / 2}
        y={CHART_HEIGHT - 6}
        textAnchor="middle"
        className="fill-slate-500 text-[10px]"
      >
        generation (0 = initial population)
      </text>
      <text
        x={12}
        y={(MARGIN_TOP + CHART_HEIGHT - MARGIN_BOTTOM) / 2}
        textAnchor="middle"
        transform={`rotate(-90 12 ${(MARGIN_TOP + CHART_HEIGHT - MARGIN_BOTTOM) / 2})`}
        className="fill-slate-500 text-[10px]"
      >
        cost (lower is better)
      </text>
      {series.map((oneSeries) =>
        oneSeries.points.length === 1 ? (
          <circle
            key={oneSeries.name}
            cx={toX(oneSeries.points[0][0])}
            cy={toY(oneSeries.points[0][1])}
            r="4"
            className={oneSeries.fillClass}
          />
        ) : (
          <polyline
            key={oneSeries.name}
            points={oneSeries.points.map(([generation, cost]) => `${toX(generation)},${toY(cost)}`).join(" ")}
            fill="none"
            strokeWidth={oneSeries.dashed ? 1.6 : 2.5}
            strokeDasharray={oneSeries.dashed ? "5 4" : undefined}
            strokeLinejoin="round"
            className={oneSeries.strokeClass}
          />
        )
      )}
    </svg>
  );
}

function Legend({ series }) {
  return (
    <div className="flex flex-wrap gap-4 text-xs text-base-content/70">
      {series.map((oneSeries) => (
        <div key={oneSeries.name} className="flex items-center gap-1">
          <span
            className={
              oneSeries.dashed
                ? "inline-block w-5 border-t-2 border-dashed border-slate-400"
                : `inline-block h-0.5 w-5 ${oneSeries.legendClass}`
            }
          />
          <span>{oneSeries.name}</span>
        </div>
      ))}
    </div>
  );
}

function ChartCard({ title, subtitle, series, footer }) {
  return (
    <div className="card bg-base-100 shadow-md">
      <div className="card-body gap-2 p-4">
        <div className="text-base font-bold">{title}</div>
        <div className="text-sm text-base-content/60">{subtitle}</div>
        <LineChart series={series} />
        <Legend series={series} />
        {footer && <div className="text-xs text-base-content/60">{footer}</div>}
      </div>
    </div>
  );
}

// best and average cost of one algorithm's population
function singleAlgorithmSeries(result) {
  const style = ALGORITHM_STYLE[result.algorithm];
  return [
    {
      name: "best cost in the population",
      points: toPoints(result.history, result.history.best),
      strokeClass: style.stroke,
      fillClass: style.fill,
      legendClass: style.legend,
    },
    {
      name: "average population cost",
      points: toPoints(result.history, result.history.avg),
      strokeClass: "stroke-slate-400",
      fillClass: "fill-slate-400",
      legendClass: "bg-slate-400",
      dashed: true,
    },
  ];
}

// text under a chart, e.g. "120 generation(s) run · solved at generation 118"
function runSummary(result) {
  const metrics = result.metrics;
  const shownPoints = result.history.best.length;
  const pointsNote =
    result.history.total_points > shownPoints
      ? ` · chart shows ${shownPoints} of ${result.history.total_points} generations (downsampled, last kept)`
      : "";
  const outcome = result.correct
    ? `solved at generation ${metrics.solved_at_generation}`
    : `not solved — best cost ${metrics.best_cost}, ${metrics.violations_left} violation(s)`;
  return `${metrics.generations_run} generation(s) run · ${outcome}${pointsNote}`;
}

export default function ConvergenceChart({ resultsByAlgorithm }) {
  const geneticResult = resultsByAlgorithm["Genetic Algorithm"];
  const memeticResult = resultsByAlgorithm["Memetic Algorithm"];
  if (!geneticResult && !memeticResult) return null;

  const comparisonSeries = [geneticResult, memeticResult].filter(Boolean).map((result) => {
    const style = ALGORITHM_STYLE[result.algorithm];
    return {
      name: `${style.short} best-so-far`,
      points: toPoints(result.history, result.history.best_so_far),
      strokeClass: style.stroke,
      fillClass: style.fill,
      legendClass: style.legend,
    };
  });

  return (
    <>
      {geneticResult && (
        <ChartCard
          title="Genetic Algorithm — cost per generation"
          subtitle="Best and average cost of the GA population (cost 0 = solved; fitness = 1/(1+cost))."
          series={singleAlgorithmSeries(geneticResult)}
          footer={runSummary(geneticResult)}
        />
      )}
      {memeticResult && (
        <ChartCard
          title="Memetic Algorithm — cost per generation"
          subtitle="Best and average cost of the MA population after local search (cost 0 = solved)."
          series={singleAlgorithmSeries(memeticResult)}
          footer={runSummary(memeticResult)}
        />
      )}
      {geneticResult && memeticResult && (
        <ChartCard
          title="GA vs MA — convergence comparison"
          subtitle="Best-so-far cost per generation. One MA generation takes more time (local search), so also compare the times."
          series={comparisonSeries}
          footer={`GA ${geneticResult.time.toFixed(2)} s · MA ${memeticResult.time.toFixed(2)} s`}
        />
      )}
    </>
  );
}
