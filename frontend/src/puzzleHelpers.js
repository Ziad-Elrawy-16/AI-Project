export const OPERATION_SYMBOLS = { "+": "+", "-": "−", x: "×", "/": "÷", "=": "" };

export const buildCageLabel = (cage) => `${cage.target}${OPERATION_SYMBOLS[cage.op]}`;

export const formatDuration = (seconds) =>
  seconds < 1 ? `${(seconds * 1000).toFixed(1)} ms` : `${seconds.toFixed(2)} s`;

export const buildCellKey = (rowIndex, columnIndex) => `${rowIndex},${columnIndex}`;

export const sortCellsTopLeftFirst = (cells) =>
  [...cells].sort((firstCell, secondCell) => firstCell[0] - secondCell[0] || firstCell[1] - secondCell[1]);

const CAGE_FILL_CLASSES = [
  "fill-rose-100",
  "fill-emerald-100",
  "fill-sky-100",
  "fill-amber-100",
  "fill-violet-100",
  "fill-cyan-100",
  "fill-orange-100",
  "fill-lime-100",
  "fill-pink-100",
  "fill-indigo-100",
];

export function assignCageFillClasses(cages) {
  const cageIndexByCellKey = new Map();
  cages.forEach((cage, cageIndex) => {
    cage.cells.forEach(([rowIndex, columnIndex]) => {
      cageIndexByCellKey.set(buildCellKey(rowIndex, columnIndex), cageIndex);
    });
  });

  const colorIndexByCageIndex = [];
  cages.forEach((cage, cageIndex) => {
    const colorsUsedByNeighbours = new Set();
    cage.cells.forEach(([rowIndex, columnIndex]) => {
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([rowStep, columnStep]) => {
        const neighbourCageIndex = cageIndexByCellKey.get(
          buildCellKey(rowIndex + rowStep, columnIndex + columnStep)
        );
        if (neighbourCageIndex !== undefined && neighbourCageIndex < cageIndex) {
          colorsUsedByNeighbours.add(colorIndexByCageIndex[neighbourCageIndex]);
        }
      });
    });
    let colorIndex = 0;
    while (colorsUsedByNeighbours.has(colorIndex)) colorIndex++;
    colorIndexByCageIndex.push(colorIndex);
  });

  return colorIndexByCageIndex.map((colorIndex) => CAGE_FILL_CLASSES[colorIndex % CAGE_FILL_CLASSES.length]);
}
