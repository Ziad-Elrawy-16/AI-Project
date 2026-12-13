import React, { useRef } from "react";
import { Button } from "@heroui/react";

const AVAILABLE_GRID_SIZES = [3, 4, 5, 6, 7, 8, 9];

export default function PuzzleSourcePanel({
  requestedGridSize,
  onChangeRequestedGridSize,
  presetNames,
  selectedPresetName,
  onChangeSelectedPresetName,
  hasCages,
  isLocked,
  onCreateEmptyGrid,
  onCreateRandomPuzzle,
  onLoadPreset,
  onSavePuzzle,
  onOpenPuzzleFile,
}) {
  const fileInputReference = useRef(null);

  return (
    <div className="card bg-base-100 shadow-md">
      <div className="card-body gap-3 p-4">
        <div className="flex items-center gap-2 text-base font-bold">
          <span className="badge badge-primary badge-sm">1</span>
          <span>Puzzle</span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            className="select select-bordered select-sm w-28"
            value={requestedGridSize}
            disabled={isLocked}
            onChange={(changeEvent) => onChangeRequestedGridSize(Number(changeEvent.target.value))}
          >
            {AVAILABLE_GRID_SIZES.map((gridSize) => (
              <option key={gridSize} value={gridSize}>
                {gridSize}×{gridSize}
              </option>
            ))}
          </select>
          <Button size="sm" variant="flat" isDisabled={isLocked} onPress={onCreateEmptyGrid}>
            Empty grid
          </Button>
          <Button size="sm" variant="flat" isDisabled={isLocked} onPress={onCreateRandomPuzzle}>
            Random
          </Button>
        </div>

        <div className="flex gap-2">
          <select
            className="select select-bordered select-sm min-w-0 flex-1"
            value={selectedPresetName}
            disabled={isLocked}
            onChange={(changeEvent) => onChangeSelectedPresetName(changeEvent.target.value)}
          >
            {presetNames.map((presetName) => (
              <option key={presetName} value={presetName}>
                {presetName}
              </option>
            ))}
          </select>
          <Button size="sm" variant="flat" isDisabled={isLocked} onPress={onLoadPreset}>
            Load preset
          </Button>
        </div>

        <div className="flex gap-2">
          <Button className="flex-1" size="sm" variant="bordered" isDisabled={!hasCages} onPress={onSavePuzzle}>
            Save .json
          </Button>
          <Button
            className="flex-1"
            size="sm"
            variant="bordered"
            isDisabled={isLocked}
            onPress={() => fileInputReference.current.click()}
          >
            Open .json
          </Button>
          <input
            ref={fileInputReference}
            type="file"
            accept=".json,application/json"
            className="hidden"
            onChange={onOpenPuzzleFile}
          />
        </div>
      </div>
    </div>
  );
}
