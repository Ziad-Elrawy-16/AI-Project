"""Quick self-test:  python test_solvers.py      (also collected by pytest)

The full automated suite lives in backend/tests/ (run:  python -m pytest).
"""
from backtracking import BacktrackingSolver
from presets import PDF_6x6_SOLUTION, pdf_example_6x6


def test_pdf_puzzle_is_unique_and_matches_pdf():
    p = pdf_example_6x6()
    assert p.validate() == [], p.validate()
    sols = BacktrackingSolver(p).count_solutions(limit=5)
    print("PDF puzzle solutions:", len(sols))
    assert len(sols) == 1 and sols[0] == PDF_6x6_SOLUTION, "does not match the PDF solution"


if __name__ == "__main__":
    test_pdf_puzzle_is_unique_and_matches_pdf()
    print("OK - unique and identical to the solution printed in the PDF")
