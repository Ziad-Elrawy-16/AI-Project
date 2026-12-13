import React, { useEffect, useRef, useState } from "react";
import PuzzleBoard from "./components/PuzzleBoard.jsx";
import PuzzleSourcePanel from "./components/PuzzleSourcePanel.jsx";
import CageEditor from "./components/CageEditor.jsx";
import SolverPanel from "./components/SolverPanel.jsx";
import ResultCard from "./components/ResultCard.jsx";
import ComparisonTable from "./components/ComparisonTable.jsx";
import ConvergenceChart from "./components/ConvergenceChart.jsx";
import {
  fetchPresetNames,
  fetchPresetPuzzle,
  requestPuzzleAnalysis,
  requestRandomPuzzle,
  streamSolverEvents,
  toBackendParameters,
} from "./backendApi.js";
import { buildCellKey, sortCellsTopLeftFirst } from "./puzzleHelpers.js";

// Default settings shown in the Solver panel (the same values as the Python defaults).
const DEFAULT_EVOLUTION_OPERATORS = {
  crossoverRate: 0.9,
  selection: "tournament",
  tournamentSize: 3,
  crossoverMethod: "uniform",
  mutationMethod: "guided_swap",
  survivor: "generational",
  elitism: 2,
  stagnation: 40,
  seed: "",
};

const DEFAULT_ALGORITHM_PARAMETERS = {
  backtracking: { useMostConstrainedCellFirst: true },
  genetic: { population: 300, generations: 1500, mutation: 0.25, ...DEFAULT_EVOLUTION_OPERATORS },
  memetic: {
    population: 60,
    generations: 300,
    mutation: 0.25,
    ...DEFAULT_EVOLUTION_OPERATORS,
    localSearchRate: 0.6,
    localSearchPasses: 3,
  },
};

const UNIQUENESS_TEXT = {
  unique: "exactly one solution (proven by backtracking)",
  not_checked: "uniqueness not checked for this size (it has at least one solution)",
  unverified: "has a solution, but uniqueness could not be proven",
};

export default function App() {
  const [currentPuzzle, setCurrentPuzzle] = useState({ name: "", size: 6, cages: [] });
  const [presetNames, setPresetNames] = useState([]);
  const [selectedPresetName, setSelectedPresetName] = useState("");
  const [requestedGridSize, setRequestedGridSize] = useState(6);
  const [selectedCells, setSelectedCells] = useState([]);

  const [selectedAlgorithm, setSelectedAlgorithm] = useState("backtracking");
  const [algorithmParameters, setAlgorithmParameters] = useState(DEFAULT_ALGORITHM_PARAMETERS);
  const [showLiveProgress, setShowLiveProgress] = useState(true);
  const [stepDelayMilliseconds, setStepDelayMilliseconds] = useState(30);

  const [digitGrid, setDigitGrid] = useState(null);
  const [conflictCellKeys, setConflictCellKeys] = useState(new Set());
  const [isSolvedCorrectly, setIsSolvedCorrectly] = useState(false);
  const [resultsByAlgorithm, setResultsByAlgorithm] = useState({});
  const [latestAlgorithmName, setLatestAlgorithmName] = useState(null);
  const [runningMode, setRunningMode] = useState(null);
  const [liveStatusMessage, setLiveStatusMessage] = useState("");
  const [puzzleAnalysis, setPuzzleAnalysis] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [puzzleSourceNote, setPuzzleSourceNote] = useState("");

  const abortControllerRef = useRef(null); // lets the Stop button cancel the running request

  // Clear the digits and results of the previous run.
  const resetSolutionState = () => {
    setDigitGrid(null);
    setConflictCellKeys(new Set());
    setIsSolvedCorrectly(false);
    setResultsByAlgorithm({});
    setLatestAlgorithmName(null);
    setLiveStatusMessage("");
  };

  // Show a new puzzle (preset, random, file or empty grid).
  const loadPuzzleIntoEditor = (loadedPuzzle) => {
    setCurrentPuzzle({ name: loadedPuzzle.name || "", size: loadedPuzzle.size, cages: loadedPuzzle.cages });
    setRequestedGridSize(loadedPuzzle.size);
    setSelectedCells([]);
    resetSolutionState();
    setErrorMessage("");
    const uniqueness = loadedPuzzle.meta?.uniqueness;
    setPuzzleSourceNote(uniqueness ? `Generated puzzle: ${UNIQUENESS_TEXT[uniqueness]}.` : "");
  };

  const replaceCages = (newCages) => {
    setCurrentPuzzle((previousPuzzle) => ({ ...previousPuzzle, name: "custom", cages: newCages }));
    setSelectedCells([]);
    resetSolutionState();
    setPuzzleSourceNote("");
  };

  // On start: load the preset list and show the first preset (the official 6x6).
  useEffect(() => {
    fetchPresetNames()
      .then((fetchedNames) => {
        setPresetNames(fetchedNames);
        setSelectedPresetName(fetchedNames[0]);
        return fetchPresetPuzzle(fetchedNames[0]);
      })
      .then(loadPuzzleIntoEditor)
      .catch(() => setErrorMessage("Cannot reach the Python backend. Start it with:  cd backend && python app.py"));
  }, []);

  // Every time the puzzle changes, ask the backend whether it is valid and how many solutions
  // it has (350 ms after the last change, so not on every single click).
  useEffect(() => {
    if (currentPuzzle.cages.length === 0) {
      setPuzzleAnalysis(null);
      return undefined;
    }
    let isOutdated = false;
    const debounceTimer = setTimeout(() => {
      requestPuzzleAnalysis(currentPuzzle)
        .then((analysis) => {
          if (!isOutdated) setPuzzleAnalysis(analysis);
        })
        .catch(() => {});
    }, 350);
    return () => {
      isOutdated = true;
      clearTimeout(debounceTimer);
    };
  }, [currentPuzzle]);

  let coveredCellCount = 0;
  currentPuzzle.cages.forEach((cage) => (coveredCellCount += cage.cells.length));
  const totalCellCount = currentPuzzle.size * currentPuzzle.size;
  const canSolve = coveredCellCount === totalCellCount && puzzleAnalysis?.valid === true && puzzleAnalysis.solutions !== 0;

  // mode "solve" = the selected algorithm, mode "compare" = all three algorithms.
  const startSolverRun = async (mode) => {
    setErrorMessage("");
    resetSolutionState();
    setRunningMode(mode);
    const abortController = new AbortController();
    abortControllerRef.current = abortController;

    const backendParameters = toBackendParameters(algorithmParameters);
    const endpoint = mode === "solve" ? "/api/solve" : "/api/compare";
    const requestBody =
      mode === "solve"
        ? {
            puzzle: currentPuzzle,
            algorithm: selectedAlgorithm,
            params: backendParameters[selectedAlgorithm],
            animate: showLiveProgress,
            delay: stepDelayMilliseconds,
          }
        : { puzzle: currentPuzzle, params: backendParameters };

    try {
      await streamSolverEvents(endpoint, requestBody, abortController.signal, (solverEvent) => {
        if (solverEvent.type === "start") {
          setLiveStatusMessage(`Running ${solverEvent.algorithm} …`);
        } else if (solverEvent.type === "progress") {
          setDigitGrid(solverEvent.grid);
          setLiveStatusMessage(solverEvent.info);
        } else if (solverEvent.type === "result") {
          const finishedResult = solverEvent.result;
          setResultsByAlgorithm((previousResults) => ({ ...previousResults, [finishedResult.algorithm]: finishedResult }));
          setLatestAlgorithmName(finishedResult.algorithm);
          if (finishedResult.grid) {
            setDigitGrid(finishedResult.grid);
            setConflictCellKeys(
              new Set(finishedResult.badCells.map(([rowIndex, columnIndex]) => buildCellKey(rowIndex, columnIndex)))
            );
          }
          setIsSolvedCorrectly(finishedResult.correct);
          setLiveStatusMessage("");
        } else if (solverEvent.type === "stopped") {
          setLiveStatusMessage("Stopped.");
        } else if (solverEvent.type === "error") {
          setErrorMessage(solverEvent.message);
        }
      });
    } catch (requestError) {
      if (requestError.name === "AbortError") setLiveStatusMessage("Stopped.");
      else setErrorMessage(requestError.message);
    } finally {
      setRunningMode(null);
      abortControllerRef.current = null;
    }
  };

  // Stop = close the connection; the backend notices it and stops the solver.
  const stopSolverRun = () => abortControllerRef.current?.abort();

  const createEmptyGrid = () => loadPuzzleIntoEditor({ name: "custom", size: requestedGridSize, cages: [] });

  const createRandomPuzzle = async () => {
    try {
      setErrorMessage("");
      setLiveStatusMessage("Generating a random puzzle …");
      loadPuzzleIntoEditor(await requestRandomPuzzle(requestedGridSize));
    } catch (requestError) {
      setErrorMessage(requestError.message);
    } finally {
      setLiveStatusMessage("");
    }
  };

  const loadSelectedPreset = async () => {
    try {
      loadPuzzleIntoEditor(await fetchPresetPuzzle(selectedPresetName));
    } catch (requestError) {
      setErrorMessage(requestError.message);
    }
  };

  const downloadPuzzleFile = () => {
    const fileBlob = new Blob([JSON.stringify(currentPuzzle, null, 2)], { type: "application/json" });
    const downloadLink = document.createElement("a");
    downloadLink.href = URL.createObjectURL(fileBlob);
    downloadLink.download = `kenken-${currentPuzzle.size}x${currentPuzzle.size}.json`;
    downloadLink.click();
    URL.revokeObjectURL(downloadLink.href);
  };

  const openPuzzleFile = (changeEvent) => {
    const chosenFile = changeEvent.target.files?.[0];
    changeEvent.target.value = "";
    if (!chosenFile) return;
    chosenFile
      .text()
      .then((fileText) => {
        const parsedPuzzle = JSON.parse(fileText);
        if (!parsedPuzzle.size || !Array.isArray(parsedPuzzle.cages)) throw new Error("Not a KenKen puzzle file.");
        loadPuzzleIntoEditor(parsedPuzzle);
      })
      .catch((fileError) => setErrorMessage("Cannot open file: " + fileError.message));
  };

  const addCage = ({ operation, target }) => {
    replaceCages([
      ...currentPuzzle.cages,
      { cells: sortCellsTopLeftFirst(selectedCells), op: operation, target },
    ]);
  };

  const removeCageAt = (cageIndex) => {
    if (runningMode) return;
    replaceCages(currentPuzzle.cages.filter((cage, index) => index !== cageIndex));
  };

  let statusBadge;
  if (currentPuzzle.cages.length === 0) {
    statusBadge = { colorClass: "badge-info", text: "Empty grid — draw cages, or load a preset" };
  } else if (coveredCellCount < totalCellCount) {
    statusBadge = { colorClass: "badge-info", text: `${totalCellCount - coveredCellCount} cell(s) still need a cage` };
  } else if (!puzzleAnalysis) {
    statusBadge = { colorClass: "badge-info", text: "Checking puzzle …" };
  } else if (!puzzleAnalysis.valid) {
    statusBadge = { colorClass: "badge-error", text: puzzleAnalysis.problems[0] };
  } else if (puzzleAnalysis.status === "none") {
    statusBadge = { colorClass: "badge-error", text: "This puzzle has no solution" };
  } else if (puzzleAnalysis.status === "unique") {
    statusBadge = { colorClass: "badge-success", text: "Valid · exactly one solution" };
  } else if (puzzleAnalysis.status === "multiple") {
    statusBadge = { colorClass: "badge-warning", text: "Valid · more than one solution" };
  } else if (puzzleAnalysis.solutionsFound > 0) {
    statusBadge = { colorClass: "badge-info", text: "Valid · has a solution, uniqueness not proven (search limit)" };
  } else {
    statusBadge = { colorClass: "badge-info", text: "Valid · solution count unknown (search limit reached)" };
  }

  const latestResult = latestAlgorithmName ? resultsByAlgorithm[latestAlgorithmName] : null;

  return (
    <div className="min-h-screen bg-linear-to-br from-indigo-100 via-base-200 to-orange-100">
      <div className="mx-auto flex max-w-screen-2xl flex-col gap-4 p-3 sm:p-5">
        <div className="hero rounded-box bg-base-100 shadow-md">
          <div className="hero-content w-full max-w-none justify-start gap-4 p-4 sm:p-6">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-primary text-2xl font-extrabold text-primary-content">
              K
            </div>
            <div>
              <div className="text-xl font-extrabold sm:text-3xl">KenKen Solver</div>
              <div className="text-xs text-base-content/60 sm:text-sm">
                Backtracking · Genetic Algorithm · Memetic Algorithm — Python engine, React interface
              </div>
            </div>
          </div>
        </div>

        {errorMessage && (
          <div role="alert" className="alert alert-error">
            <span className="flex-1">{errorMessage}</span>
            <button className="btn btn-ghost btn-xs" onClick={() => setErrorMessage("")}>
              Dismiss
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2 2xl:grid-cols-[1.15fr_0.85fr_0.9fr]">
          <div className="card bg-base-100 shadow-md">
            <div className="card-body gap-3 p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="text-xl font-bold">{currentPuzzle.name || "Puzzle"}</div>
                  <div className="text-sm text-base-content/60">
                    {currentPuzzle.size}×{currentPuzzle.size} · {currentPuzzle.cages.length} cages · {coveredCellCount}/
                    {totalCellCount} cells covered
                  </div>
                </div>
                <span className={`badge ${statusBadge.colorClass}`}>{statusBadge.text}</span>
              </div>

              <div className="mx-auto w-full max-w-xl">
                <PuzzleBoard
                  gridSize={currentPuzzle.size}
                  cages={currentPuzzle.cages}
                  digitGrid={digitGrid}
                  conflictCellKeys={conflictCellKeys}
                  selectedCells={selectedCells}
                  isSolvedCorrectly={isSolvedCorrectly}
                  onSelectCells={runningMode ? () => {} : setSelectedCells}
                  onRemoveCage={removeCageAt}
                />
              </div>

              {puzzleSourceNote && (
                <div className="text-center text-xs text-base-content/60">{puzzleSourceNote}</div>
              )}

              <div className="flex min-h-6 items-center justify-center gap-2 text-sm text-primary" aria-live="polite">
                {runningMode && <span className="loading loading-spinner loading-sm" />}
                <span>{liveStatusMessage || (digitGrid || runningMode ? "" : "Ready")}</span>
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-4">
            <PuzzleSourcePanel
              requestedGridSize={requestedGridSize}
              onChangeRequestedGridSize={setRequestedGridSize}
              presetNames={presetNames}
              selectedPresetName={selectedPresetName}
              onChangeSelectedPresetName={setSelectedPresetName}
              hasCages={currentPuzzle.cages.length > 0}
              isLocked={runningMode !== null}
              onCreateEmptyGrid={createEmptyGrid}
              onCreateRandomPuzzle={createRandomPuzzle}
              onLoadPreset={loadSelectedPreset}
              onSavePuzzle={downloadPuzzleFile}
              onOpenPuzzleFile={openPuzzleFile}
            />
            <CageEditor
              selectedCells={selectedCells}
              cages={currentPuzzle.cages}
              isLocked={runningMode !== null}
              onAddCage={addCage}
              onUndoLastCage={() => replaceCages(currentPuzzle.cages.slice(0, -1))}
              onRemoveAllCages={() => replaceCages([])}
              onRemoveCage={removeCageAt}
            />
            <SolverPanel
              selectedAlgorithm={selectedAlgorithm}
              onSelectAlgorithm={setSelectedAlgorithm}
              algorithmParameters={algorithmParameters}
              onChangeAlgorithmParameters={setAlgorithmParameters}
              showLiveProgress={showLiveProgress}
              onChangeShowLiveProgress={setShowLiveProgress}
              stepDelayMilliseconds={stepDelayMilliseconds}
              onChangeStepDelayMilliseconds={setStepDelayMilliseconds}
              runningMode={runningMode}
              canSolve={canSolve}
              onSolve={() => startSolverRun("solve")}
              onStop={stopSolverRun}
              onCompareAll={() => startSolverRun("compare")}
              onResetParameters={() =>
                setAlgorithmParameters((previousParameters) => ({
                  ...previousParameters,
                  [selectedAlgorithm]: DEFAULT_ALGORITHM_PARAMETERS[selectedAlgorithm],
                }))
              }
            />
          </div>

          <div className="flex flex-col gap-4 lg:col-span-2 2xl:col-span-1">
            {!latestResult && !runningMode && (
              <div className="card bg-base-100 shadow-md">
                <div className="card-body gap-2 p-4">
                  <div className="text-base font-bold">Results</div>
                  <div className="text-sm text-base-content/60">
                    Choose an algorithm and press Solve. The digits appear live, then you get the performance metrics
                    and a correctness check made independently of the solver. Use Compare all 3 to run Backtracking,
                    the Genetic Algorithm and the Memetic Algorithm on the same puzzle.
                  </div>
                </div>
              </div>
            )}
            {latestResult && <ResultCard result={latestResult} />}
            <ComparisonTable resultsByAlgorithm={resultsByAlgorithm} />
            <ConvergenceChart resultsByAlgorithm={resultsByAlgorithm} />
          </div>
        </div>

        <div className="py-2 text-center text-xs text-base-content/60">
          AI310 / CS361 · KenKen solver · algorithms in Python (backend), interface in React (frontend)
        </div>
      </div>
    </div>
  );
}
