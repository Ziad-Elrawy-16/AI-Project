import React, { useRef } from "react";
import { assignCageFillClasses, buildCageLabel, buildCellKey, sortCellsTopLeftFirst } from "../puzzleHelpers.js";

const CELL_SIZE = 100;
const BOARD_PADDING = 10;

export default function PuzzleBoard({
  gridSize,
  cages,
  digitGrid,
  conflictCellKeys,
  selectedCells,
  isSolvedCorrectly,
  onSelectCells,
  onRemoveCage,
}) {
  const svgReference = useRef(null);
  const boardSize = gridSize * CELL_SIZE + BOARD_PADDING * 2;

  const cageFillClasses = assignCageFillClasses(cages);

  // "row,col" -> index of the cage that owns the cell
  const cageIndexByCellKey = new Map();
  cages.forEach((cage, cageIndex) => {
    cage.cells.forEach(([rowIndex, columnIndex]) => cageIndexByCellKey.set(buildCellKey(rowIndex, columnIndex), cageIndex));
  });

  const selectedCellKeys = new Set(selectedCells.map(([rowIndex, columnIndex]) => buildCellKey(rowIndex, columnIndex)));

  // cage index of a cell, "outside" for a position outside the board
  const cageAt = (rowIndex, columnIndex) => {
    if (rowIndex < 0 || columnIndex < 0 || rowIndex >= gridSize || columnIndex >= gridSize) return "outside";
    return cageIndexByCellKey.get(buildCellKey(rowIndex, columnIndex));
  };

  // board cell [row, col] under the mouse / finger, or null
  const findCellUnderPointer = (pointerEvent) => {
    const svgBounds = svgReference.current.getBoundingClientRect();
    const unitsPerPixel = boardSize / svgBounds.width;
    const columnIndex = Math.floor(((pointerEvent.clientX - svgBounds.left) * unitsPerPixel - BOARD_PADDING) / CELL_SIZE);
    const rowIndex = Math.floor(((pointerEvent.clientY - svgBounds.top) * unitsPerPixel - BOARD_PADDING) / CELL_SIZE);
    const isInsideBoard = rowIndex >= 0 && rowIndex < gridSize && columnIndex >= 0 && columnIndex < gridSize;
    return isInsideBoard ? [rowIndex, columnIndex] : null;
  };

  const isCellFree = (cell) => !cageIndexByCellKey.has(buildCellKey(cell[0], cell[1]));

  // drag over free cells to select a new cage; right-click a cage to delete it
  const handlePointerDown = (pointerEvent) => {
    if (pointerEvent.button === 2) return;
    svgReference.current.setPointerCapture?.(pointerEvent.pointerId);
    const pressedCell = findCellUnderPointer(pointerEvent);
    onSelectCells(pressedCell && isCellFree(pressedCell) ? [pressedCell] : []);
  };

  const handlePointerMove = (pointerEvent) => {
    if (pointerEvent.buttons !== 1) return;
    const hoveredCell = findCellUnderPointer(pointerEvent);
    if (!hoveredCell || !isCellFree(hoveredCell)) return;
    if (selectedCellKeys.has(buildCellKey(hoveredCell[0], hoveredCell[1]))) return;
    onSelectCells([...selectedCells, hoveredCell]);
  };

  const handleContextMenu = (pointerEvent) => {
    pointerEvent.preventDefault();
    const clickedCell = findCellUnderPointer(pointerEvent);
    if (!clickedCell) return;
    const clickedCageIndex = cageIndexByCellKey.get(buildCellKey(clickedCell[0], clickedCell[1]));
    if (clickedCageIndex !== undefined) onRemoveCage(clickedCageIndex);
  };

  const getCellFillClass = (cellKey) => {
    if (selectedCellKeys.has(cellKey)) return "fill-yellow-200";
    if (conflictCellKeys.has(cellKey)) return "fill-red-200";
    const cageIndex = cageIndexByCellKey.get(cellKey);
    return cageIndex === undefined ? "fill-slate-200" : cageFillClasses[cageIndex];
  };

  const getDigitColorClass = (cellKey) => {
    if (conflictCellKeys.has(cellKey)) return "fill-red-700";
    return isSolvedCorrectly ? "fill-indigo-800" : "fill-slate-400";
  };

  // thick line on every cell side whose neighbour belongs to another cage (or is outside the board)
  const cageBorderLines = [];
  for (let rowIndex = 0; rowIndex < gridSize; rowIndex++) {
    for (let columnIndex = 0; columnIndex < gridSize; columnIndex++) {
      const ownCage = cageAt(rowIndex, columnIndex);
      const left = BOARD_PADDING + columnIndex * CELL_SIZE;
      const top = BOARD_PADDING + rowIndex * CELL_SIZE;
      const right = left + CELL_SIZE;
      const bottom = top + CELL_SIZE;
      const cellSides = [
        { rowStep: -1, columnStep: 0, x1: left, y1: top, x2: right, y2: top }, // top side
        { rowStep: 1, columnStep: 0, x1: left, y1: bottom, x2: right, y2: bottom }, // bottom side
        { rowStep: 0, columnStep: -1, x1: left, y1: top, x2: left, y2: bottom }, // left side
        { rowStep: 0, columnStep: 1, x1: right, y1: top, x2: right, y2: bottom }, // right side
      ];
      cellSides.forEach(({ rowStep, columnStep, x1, y1, x2, y2 }) => {
        if (cageAt(rowIndex + rowStep, columnIndex + columnStep) !== ownCage) {
          cageBorderLines.push(
            <line
              key={`${rowIndex}-${columnIndex}-${rowStep}-${columnStep}`}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              strokeLinecap="square"
              className="stroke-slate-900 stroke-[5]"
            />
          );
        }
      });
    }
  }

  return (
    <svg
      ref={svgReference}
      viewBox={`0 0 ${boardSize} ${boardSize}`}
      className="block h-auto w-full cursor-crosshair touch-none select-none drop-shadow-lg"
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onContextMenu={handleContextMenu}
      role="img"
      aria-label={`${gridSize} by ${gridSize} KenKen board`}
    >
      <rect x="0" y="0" width={boardSize} height={boardSize} rx="18" className="fill-white" />

      {Array.from({ length: gridSize * gridSize }, (unusedValue, cellNumber) => {
        const rowIndex = Math.floor(cellNumber / gridSize);
        const columnIndex = cellNumber % gridSize;
        const cellKey = buildCellKey(rowIndex, columnIndex);
        return (
          <rect
            key={cellKey}
            x={BOARD_PADDING + columnIndex * CELL_SIZE}
            y={BOARD_PADDING + rowIndex * CELL_SIZE}
            width={CELL_SIZE}
            height={CELL_SIZE}
            className={`${getCellFillClass(cellKey)} stroke-slate-300 stroke-1 transition-colors`}
          />
        );
      })}

      {cageBorderLines}

      {cages.map((cage, cageIndex) => {
        const [labelRow, labelColumn] = sortCellsTopLeftFirst(cage.cells)[0];
        return (
          <text
            key={`label-${cageIndex}`}
            x={BOARD_PADDING + labelColumn * CELL_SIZE + 8}
            y={BOARD_PADDING + labelRow * CELL_SIZE + 26}
            className="pointer-events-none fill-slate-800 text-[22px] font-bold"
          >
            {buildCageLabel(cage)}
          </text>
        );
      })}

      {digitGrid &&
        digitGrid.map((digitRow, rowIndex) =>
          digitRow.map((digit, columnIndex) =>
            digit ? (
              <text
                key={`digit-${rowIndex}-${columnIndex}`}
                x={BOARD_PADDING + columnIndex * CELL_SIZE + CELL_SIZE / 2}
                y={BOARD_PADDING + rowIndex * CELL_SIZE + CELL_SIZE / 2 + 22}
                textAnchor="middle"
                className={`pointer-events-none text-[54px] font-bold ${getDigitColorClass(buildCellKey(rowIndex, columnIndex))}`}
              >
                {digit}
              </text>
            ) : null
          )
        )}
    </svg>
  );
}
