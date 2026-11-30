"""
2. The checker on hand-written answers (no LLM call)
====================================================

score() in toolkit.py decides whether a reviewer found a planted problem: a
finding of the same type whose lines include the planted line, in a range of
at most 3 lines. These answers
are written by hand, as a reviewer could return them, for the upload file of
snippets.py (planted: line 10 wrong_comparison, line 12 path_traversal, line 13
resource_leak). This tests the checker before any paid call.

    uv run --with-requirements requirements.txt 2-checker.py   # no API key needed
"""

from snippets import SNIPPETS
from toolkit import score


def f(line_start: int, line_end: int, kind: str) -> dict:
    return {"line_start": line_start, "line_end": line_end, "type": kind, "issue": "..."}


PLANTED = SNIPPETS["upload"]["planted"]
CASES = [  # what the answer is, the findings, what score() should return: found, missed, extra
    (
        "all three, exact lines",
        [f(10, 10, "wrong_comparison"), f(12, 12, "path_traversal"), f(13, 13, "resource_leak")],
        (3, 0, 0),
    ),
    ("a range that covers the line", [f(12, 14, "path_traversal")], (1, 2, 0)),
    ("a range written backwards", [f(14, 12, "path_traversal")], (1, 2, 0)),
    ("the right line, the wrong type", [f(12, 12, "injection")], (0, 3, 1)),
    ("the right type, the wrong line", [f(8, 8, "path_traversal")], (0, 3, 1)),
    ("a range over the whole file", [f(1, 15, "path_traversal")], (0, 3, 1)),
    ("a range of 3 lines", [f(11, 13, "path_traversal")], (1, 2, 0)),
    ("one problem found twice", [f(13, 13, "resource_leak"), f(13, 14, "resource_leak")], (1, 2, 0)),
    ("one right, one extra", [f(10, 10, "wrong_comparison"), f(3, 3, "hardcoded_secret")], (1, 2, 1)),
    ("nothing found", [], (0, 3, 0)),
]


def main() -> None:
    ok = 0
    for label, findings, expected in CASES:
        found, missed, extra = score(findings, PLANTED)
        got = (len(found), len(missed), extra)
        ok += got == expected
        print(f"{'ok   ' if got == expected else 'WRONG'} {label}: found {got[0]}, missed {got[1]}, extra {got[2]}")
    print(f"\n{ok} of {len(CASES)} cases as expected")


if __name__ == "__main__":
    main()
