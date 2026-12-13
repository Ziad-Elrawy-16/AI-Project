// All calls to the Python backend (backend/app.py).
const BACKEND_BASE_URL = import.meta.env.VITE_API ?? "";

// Sends a request; on an HTTP error it throws the backend's {"error": "..."} message.
async function sendRequest(path, requestBody, abortSignal) {
  const options = requestBody
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(requestBody), signal: abortSignal }
    : {};
  const response = await fetch(BACKEND_BASE_URL + path, options);
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    throw new Error(errorBody.error || `Request failed (${response.status})`);
  }
  return response;
}

const getJson = async (path, requestBody) => (await sendRequest(path, requestBody)).json();

export const fetchPresetNames = () => getJson("/api/presets");
export const fetchPresetPuzzle = (presetName) => getJson("/api/presets/" + encodeURIComponent(presetName));
export const requestRandomPuzzle = (gridSize) => getJson("/api/generate", { size: gridSize });
export const requestPuzzleAnalysis = (puzzle) => getJson("/api/analyze", { puzzle });

// /api/solve and /api/compare answer with one JSON object per line (NDJSON).
// onEvent is called for every line as soon as it arrives (live progress).
export async function streamSolverEvents(path, requestBody, abortSignal, onEvent) {
  const response = await sendRequest(path, requestBody, abortSignal);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let text = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    text += decoder.decode(value, { stream: true });
    const lines = text.split("\n");
    text = lines.pop(); // the last piece may be an incomplete line
    for (const line of lines) {
      if (line.trim()) onEvent(JSON.parse(line));
    }
  }
}

// "12" -> 12; text that is not a number is sent unchanged so the backend can report it.
const toNumberOrText = (value) => {
  if (typeof value === "number") return value;
  const text = String(value ?? "").trim();
  return text !== "" && Number.isFinite(Number(text)) ? Number(text) : text;
};

const EVOLUTION_KEYS = [
  "population",
  "generations",
  "mutation",
  "crossoverRate",
  "selection",
  "tournamentSize",
  "crossoverMethod",
  "mutationMethod",
  "survivor",
  "elitism",
  "stagnation",
];

function evolutionParameters(uiParameters) {
  const out = {};
  EVOLUTION_KEYS.forEach((key) => {
    if (uiParameters[key] !== undefined) out[key] = toNumberOrText(uiParameters[key]);
  });
  const seedText = String(uiParameters.seed ?? "").trim();
  out.seed = seedText === "" ? null : toNumberOrText(seedText);
  return out;
}

// Converts the UI state into the JSON parameters understood by backend/app.py.
// (The backend validates everything again and answers 400 with a message on bad values.)
export function toBackendParameters(algorithmParameters) {
  const memetic = algorithmParameters.memetic;
  return {
    backtracking: { mrv: algorithmParameters.backtracking.useMostConstrainedCellFirst },
    genetic: evolutionParameters(algorithmParameters.genetic),
    memetic: {
      ...evolutionParameters(memetic),
      lsRate: toNumberOrText(memetic.localSearchRate),
      lsPasses: toNumberOrText(memetic.localSearchPasses),
    },
  };
}

// ---- client-side validation (same limits as the backend) -------------------------------
const isIntegerIn = (value, low, high) => {
  const number = Number(String(value).trim());
  return String(value).trim() !== "" && Number.isInteger(number) && number >= low && number <= high;
};
const isNumberIn = (value, low, high) => {
  const number = Number(String(value).trim());
  return String(value).trim() !== "" && Number.isFinite(number) && number >= low && number <= high;
};

export function validateAlgorithmParameters(algorithmId, uiParameters) {
  if (algorithmId === "backtracking") return [];
  const problems = [];
  if (!isIntegerIn(uiParameters.population, 10, 3000)) problems.push("Population must be a whole number 10–3000.");
  if (!isIntegerIn(uiParameters.generations, 1, 20000)) problems.push("Generations must be a whole number 1–20000.");
  if (!isNumberIn(uiParameters.mutation, 0, 1)) problems.push("Mutation rate must be between 0 and 1.");
  if (!isNumberIn(uiParameters.crossoverRate, 0, 1)) problems.push("Crossover rate must be between 0 and 1.");
  if (!isIntegerIn(uiParameters.elitism, 0, 3000)) problems.push("Elitism must be a whole number ≥ 0.");
  else if (isIntegerIn(uiParameters.population, 10, 3000) && Number(uiParameters.elitism) >= Number(uiParameters.population))
    problems.push("Elitism must be smaller than the population.");
  if (!isIntegerIn(uiParameters.tournamentSize, 1, 3000)) problems.push("Tournament size must be a whole number ≥ 1.");
  else if (isIntegerIn(uiParameters.population, 10, 3000) && Number(uiParameters.tournamentSize) > Number(uiParameters.population))
    problems.push("Tournament size cannot exceed the population.");
  if (!isIntegerIn(uiParameters.stagnation, 0, 20000)) problems.push("Stagnation limit must be a whole number ≥ 0 (0 = off).");
  if (String(uiParameters.seed ?? "").trim() !== "" && !isIntegerIn(uiParameters.seed, 0, 2147483647))
    problems.push("Seed must be empty (random) or a whole number ≥ 0.");
  if (algorithmId === "memetic") {
    if (!isNumberIn(uiParameters.localSearchRate, 0, 1)) problems.push("Local-search rate must be between 0 and 1.");
    if (!isIntegerIn(uiParameters.localSearchPasses, 1, 50)) problems.push("Local-search passes must be a whole number 1–50.");
  }
  return problems;
}
