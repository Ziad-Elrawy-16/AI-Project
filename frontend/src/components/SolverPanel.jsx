import React from "react";
import { Button, Input, Slider, Switch, Tab, Tabs } from "@heroui/react";
import { validateAlgorithmParameters } from "../backendApi.js";

const SELECTION_OPTIONS = [
  { value: "tournament", label: "Tournament" },
  { value: "roulette", label: "Roulette wheel (fitness 1/(1+cost))" },
];
const CROSSOVER_OPTIONS = [
  { value: "uniform", label: "Uniform (whole rows)" },
  { value: "one_point", label: "One-point (whole rows)" },
];
const MUTATION_OPTIONS = [
  { value: "guided_swap", label: "Guided swap (starts at a conflict cell)" },
  { value: "random_swap", label: "Random swap" },
];
const SURVIVOR_OPTIONS = [
  { value: "generational", label: "Generational + elitism" },
  { value: "mu_plus_lambda", label: "Fitness-based (μ+λ)" },
];

const ALGORITHM_OPTIONS = [
  {
    id: "backtracking",
    title: "Backtracking",
    tabTitle: "Backtracking",
    description:
      "Exact depth-first search. Places digits one by one, rejects any digit that breaks a row, a column or a cage, and backs up on dead ends.",
  },
  {
    id: "genetic",
    title: "Genetic Algorithm",
    tabTitle: "Genetic",
    description:
      "Evolves a population of grids whose rows are permutations: parent selection, row crossover, swap mutation, survivor selection and elitism (all configurable below).",
  },
  {
    id: "memetic",
    title: "Memetic Algorithm",
    tabTitle: "Memetic",
    description:
      "The same evolutionary engine as the GA, plus local search: with probability p_ls a new individual is improved by hill climbing (in-row swaps, a swap is kept only if it lowers the cost) before joining the population.",
  },
];

export default function SolverPanel({
  selectedAlgorithm,
  onSelectAlgorithm,
  algorithmParameters,
  onChangeAlgorithmParameters,
  showLiveProgress,
  onChangeShowLiveProgress,
  stepDelayMilliseconds,
  onChangeStepDelayMilliseconds,
  runningMode,
  canSolve,
  onSolve,
  onStop,
  onCompareAll,
  onResetParameters,
}) {
  const isRunning = runningMode !== null;
  const currentParameters = algorithmParameters[selectedAlgorithm];
  const selectedAlgorithmOption = ALGORITHM_OPTIONS.find((option) => option.id === selectedAlgorithm);
  const parameterProblems = validateAlgorithmParameters(selectedAlgorithm, currentParameters);
  const compareProblems = [
    ...validateAlgorithmParameters("genetic", algorithmParameters.genetic).map((text) => `GA: ${text}`),
    ...validateAlgorithmParameters("memetic", algorithmParameters.memetic).map((text) => `MA: ${text}`),
  ];
  const isEvolutionary = selectedAlgorithm === "genetic" || selectedAlgorithm === "memetic";

  // change one setting of the selected algorithm
  const updateParameter = (parameterName, newValue) => {
    onChangeAlgorithmParameters({
      ...algorithmParameters,
      [selectedAlgorithm]: { ...currentParameters, [parameterName]: newValue },
    });
  };

  const renderNumberInput = (label, parameterName, step) => (
    <Input
      key={parameterName}
      type="number"
      size="sm"
      label={label}
      step={step}
      value={String(currentParameters[parameterName])}
      isDisabled={isRunning}
      onValueChange={(newText) => updateParameter(parameterName, newText)}
    />
  );

  const renderSelect = (label, parameterName, options) => (
    <label key={parameterName} className="flex flex-col gap-1 text-xs text-base-content/70">
      {label}
      <select
        className="select select-bordered select-sm w-full"
        value={currentParameters[parameterName]}
        disabled={isRunning}
        onChange={(changeEvent) => updateParameter(parameterName, changeEvent.target.value)}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <div className="card bg-base-100 shadow-md">
      <div className="card-body gap-3 p-4">
        <div className="flex items-center gap-2 text-base font-bold">
          <span className="badge badge-primary badge-sm">3</span>
          <span>Solver</span>
        </div>

        <Tabs
          fullWidth
          size="sm"
          color="primary"
          selectedKey={selectedAlgorithm}
          isDisabled={isRunning}
          onSelectionChange={(newKey) => onSelectAlgorithm(String(newKey))}
        >
          {ALGORITHM_OPTIONS.map((option) => (
            <Tab key={option.id} title={option.tabTitle} />
          ))}
        </Tabs>

        <div className="text-sm text-base-content/60">{selectedAlgorithmOption.description}</div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {selectedAlgorithm === "backtracking" && (
            <div className="sm:col-span-2">
              <Switch
                size="sm"
                isSelected={currentParameters.useMostConstrainedCellFirst}
                isDisabled={isRunning}
                onValueChange={(isOn) => updateParameter("useMostConstrainedCellFirst", isOn)}
              >
                MRV heuristic (try the cell with the fewest candidates first)
              </Switch>
            </div>
          )}
          {isEvolutionary && (
            <>
              {renderNumberInput("Population", "population", 10)}
              {renderNumberInput("Generations", "generations", 10)}
              {renderNumberInput("Mutation rate", "mutation", 0.05)}
            </>
          )}
          {selectedAlgorithm === "memetic" && (
            <>
              {renderNumberInput("Local-search rate p_ls (0 = off)", "localSearchRate", 0.1)}
              {renderNumberInput("Local-search passes (max)", "localSearchPasses", 1)}
            </>
          )}
        </div>

        {isEvolutionary && (
          <div className="collapse collapse-arrow rounded-box border border-base-300 bg-base-100">
            <input type="checkbox" aria-label="Show advanced settings" />
            <div className="collapse-title min-h-0 py-2 text-sm font-semibold">Advanced settings</div>
            <div className="collapse-content">
              <div className="grid grid-cols-1 gap-3 pt-1 sm:grid-cols-2">
                {renderSelect("Parent selection", "selection", SELECTION_OPTIONS)}
                {renderNumberInput("Tournament size", "tournamentSize", 1)}
                {renderSelect("Crossover", "crossoverMethod", CROSSOVER_OPTIONS)}
                {renderNumberInput("Crossover rate", "crossoverRate", 0.05)}
                {renderSelect("Mutation operator", "mutationMethod", MUTATION_OPTIONS)}
                {renderSelect("Survivor selection", "survivor", SURVIVOR_OPTIONS)}
                {renderNumberInput("Elitism (best kept)", "elitism", 1)}
                {renderNumberInput("Stagnation limit (0 = off)", "stagnation", 5)}
                {renderNumberInput("Random seed (empty = random)", "seed", 1)}
              </div>
              <div className="pt-2 text-xs text-base-content/60">
                Tournament size is only used by tournament selection; elitism only by generational survivor
                selection (μ+λ keeps the best automatically). Stagnation limit = generations without a new best
                before the worst 30% are replaced by random immigrants. A fixed seed makes a run repeatable.
              </div>
              <Button className="mt-2" size="sm" variant="flat" isDisabled={isRunning} onPress={onResetParameters}>
                Reset to defaults
              </Button>
            </div>
          </div>
        )}

        {parameterProblems.length > 0 && (
          <div className="flex flex-col gap-1 text-sm text-error" role="alert">
            {parameterProblems.map((problemText) => (
              <div key={problemText}>• {problemText}</div>
            ))}
          </div>
        )}

        <Switch size="sm" isSelected={showLiveProgress} isDisabled={isRunning} onValueChange={onChangeShowLiveProgress}>
          Show the solving process live
        </Switch>

        {selectedAlgorithm === "backtracking" && showLiveProgress && (
          <Slider
            size="sm"
            label="Step delay (ms)"
            minValue={0}
            maxValue={300}
            step={10}
            value={stepDelayMilliseconds}
            isDisabled={isRunning}
            onChange={(newDelay) => onChangeStepDelayMilliseconds(Number(newDelay))}
          />
        )}

        <div className="flex flex-col gap-2 sm:flex-row">
          {isRunning ? (
            <Button className="flex-1" color="danger" onPress={onStop}>
              ■ Stop
            </Button>
          ) : (
            <Button
              className="flex-1"
              color="primary"
              isDisabled={!canSolve || parameterProblems.length > 0}
              onPress={onSolve}
            >
              ▶ Solve
            </Button>
          )}
          <Button
            className="flex-1"
            color="success"
            variant="flat"
            isDisabled={isRunning || !canSolve || compareProblems.length > 0}
            onPress={onCompareAll}
          >
            Compare all 3
          </Button>
        </div>
        {!isRunning && compareProblems.length > 0 && parameterProblems.length === 0 && (
          <div className="text-xs text-warning">Compare is disabled: {compareProblems[0]}</div>
        )}
      </div>
    </div>
  );
}
