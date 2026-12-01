"""The fictional bank statement (data only): statement.csv, 199 transactions from 2026-08-01 to 2026-10-31.

The same file as fundamentals/tool-calling/statement.csv. Amounts are in US
dollars, negative for money out. Each transaction gets an id (tx001 to tx199,
in file order), so a tool can point to one of them.
"""

import csv
from pathlib import Path

TRANSACTIONS = [
    {"id": f"tx{n:03d}", **row}
    for n, row in enumerate(csv.DictReader(open(Path(__file__).parent / "statement.csv")), 1)
]
CATEGORIES = sorted({t["category"] for t in TRANSACTIONS})
FIRST_DAY = min(t["date"] for t in TRANSACTIONS)
LAST_DAY = max(t["date"] for t in TRANSACTIONS)
