"""
presets.py - ready-made KenKen puzzles.

PDF_6x6 is the exact puzzle printed in the project description (cells are 0-indexed (row, col)).
The other presets are generated with a fixed seed (so they are always the same) and are
guaranteed to have exactly one solution.
"""
from kenken_core import Cage, KenKenPuzzle, generate_puzzle


def pdf_example_6x6():
    cages = [
        Cage([(0, 0), (1, 0)], "+", 11),
        Cage([(0, 1), (0, 2)], "/", 2),
        Cage([(0, 3), (1, 3)], "x", 20),
        Cage([(0, 4), (0, 5), (1, 5), (2, 5)], "x", 6),
        Cage([(1, 1), (1, 2)], "-", 3),
        Cage([(1, 4), (2, 4)], "/", 3),
        Cage([(2, 0), (2, 1), (3, 0), (3, 1)], "x", 240),
        Cage([(2, 2), (2, 3)], "x", 6),
        Cage([(3, 2), (4, 2)], "x", 6),
        Cage([(3, 3), (4, 3), (4, 4)], "+", 7),
        Cage([(3, 4), (3, 5)], "x", 30),
        Cage([(4, 0), (4, 1)], "x", 6),
        Cage([(4, 5), (5, 5)], "+", 9),
        Cage([(5, 0), (5, 1), (5, 2)], "+", 8),
        Cage([(5, 3), (5, 4)], "/", 2),
    ]
    return KenKenPuzzle(6, cages, "PDF example 6x6")


# the solution printed next to the puzzle in the PDF (used by the tests)
PDF_6x6_SOLUTION = [
    [5, 6, 3, 4, 1, 2],
    [6, 1, 4, 5, 2, 3],
    [4, 5, 2, 3, 6, 1],
    [3, 4, 1, 2, 5, 6],
    [2, 3, 6, 1, 4, 5],
    [1, 2, 5, 6, 3, 4],
]

GENERATED_PRESETS = {
    "Generated 3x3": (3, 11),
    "Generated 4x4 (easy)": (4, 7),
    "Generated 4x4 (b)": (4, 21),
    "Generated 5x5": (5, 5),
    "Generated 6x6": (6, 3),
    "Generated 6x6 (b)": (6, 8),
    "Generated 7x7": (7, 2),
    "Generated 9x9 (large)": (9, 4),
}

PRESET_NAMES = ["PDF example 6x6"] + list(GENERATED_PRESETS)


def get_preset(name):
    if name == "PDF example 6x6":
        return pdf_example_6x6()
    N, seed = GENERATED_PRESETS[name]
    p, _ = generate_puzzle(N, seed=seed, unique=(N <= 7))
    p.name = name
    return p
