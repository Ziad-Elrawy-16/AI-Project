import React, { useState } from "react";
import { Button, Chip, Input } from "@heroui/react";
import { buildCageLabel } from "../puzzleHelpers.js";

const OPERATION_BUTTONS = [
  { code: "+", symbol: "+", name: "Add" },
  { code: "-", symbol: "−", name: "Subtract" },
  { code: "x", symbol: "×", name: "Multiply" },
  { code: "/", symbol: "÷", name: "Divide" },
];

export default function CageEditor({
  selectedCells,
  cages,
  isLocked,
  onAddCage,
  onUndoLastCage,
  onRemoveAllCages,
  onRemoveCage,
}) {
  const [chosenOperation, setChosenOperation] = useState("+");
  const [targetText, setTargetText] = useState("");

  const selectedCellCount = selectedCells.length;
  const isSingleCellCage = selectedCellCount === 1;
  const activeOperation = isSingleCellCage ? "=" : chosenOperation;
  const targetNumber = Number(targetText);
  const isTargetValid = Number.isInteger(targetNumber) && targetNumber >= 1;

  const isOperationAllowed = (operationCode) => {
    if (selectedCellCount === 0) return true;
    if (isSingleCellCage) return false;
    if (operationCode === "-" || operationCode === "/") return selectedCellCount === 2;
    return true;
  };

  const canAddCage =
    selectedCellCount > 0 && isTargetValid && (isSingleCellCage || isOperationAllowed(chosenOperation)) && !isLocked;

  const addSelectedCage = () => {
    if (!canAddCage) return;
    onAddCage({ operation: activeOperation, target: targetNumber });
    setTargetText("");
  };

  return (
    <div className="card bg-base-100 shadow-md">
      <div className="card-body gap-3 p-4">
        <div className="flex items-center gap-2 text-base font-bold">
          <span className="badge badge-primary badge-sm">2</span>
          <span>Cage editor</span>
        </div>

        <div className="text-sm text-base-content/60">
          Drag over free cells on the board to select a cage, pick an operation, type the target and add it.
          Right-click a cage on the board to delete it.
        </div>

        <div className="text-sm">
          {selectedCellCount === 0
            ? "No cells selected"
            : `${selectedCellCount} cell${selectedCellCount > 1 ? "s" : ""} selected`}
          {isSingleCellCage && <span className="text-base-content/60"> · single-cell cage, no operation needed</span>}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {OPERATION_BUTTONS.map((operationButton) => (
            <Button
              key={operationButton.code}
              isIconOnly
              size="md"
              color={activeOperation === operationButton.code ? "secondary" : "default"}
              variant={activeOperation === operationButton.code ? "solid" : "flat"}
              isDisabled={isLocked || isSingleCellCage || !isOperationAllowed(operationButton.code)}
              onPress={() => setChosenOperation(operationButton.code)}
              aria-label={operationButton.name}
            >
              <span className="text-xl font-bold">{operationButton.symbol}</span>
            </Button>
          ))}
          <Input
            className="w-28"
            size="sm"
            placeholder="Target"
            inputMode="numeric"
            value={targetText}
            isDisabled={isLocked}
            onValueChange={(newText) => setTargetText(newText.replace(/[^0-9]/g, ""))}
            onKeyDown={(keyboardEvent) => keyboardEvent.key === "Enter" && addSelectedCage()}
          />
          <Button color="primary" isDisabled={!canAddCage} onPress={addSelectedCage}>
            Add cage
          </Button>
        </div>

        <div className="flex gap-2">
          <Button size="sm" variant="flat" isDisabled={isLocked || cages.length === 0} onPress={onUndoLastCage}>
            Undo last
          </Button>
          <Button size="sm" variant="flat" isDisabled={isLocked || cages.length === 0} onPress={onRemoveAllCages}>
            Remove all
          </Button>
        </div>

        {cages.length > 0 && (
          <div className="flex max-h-28 flex-wrap gap-2 overflow-auto">
            {cages.map((cage, cageIndex) => (
              <Chip
                key={cageIndex}
                size="sm"
                variant="flat"
                onClose={isLocked ? undefined : () => onRemoveCage(cageIndex)}
              >
                {buildCageLabel(cage)}
              </Chip>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
