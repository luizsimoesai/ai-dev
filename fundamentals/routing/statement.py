"""The fictional bank statement (data only): statement.csv, 199 transactions from 2026-08-01 to 2026-10-31.

The same file as fundamentals/tool-calling/statement.csv. Amounts are in US
dollars, negative for money out.
"""

import csv
from pathlib import Path

TRANSACTIONS = list(csv.DictReader(open(Path(__file__).parent / "statement.csv")))
CATEGORIES = sorted({t["category"] for t in TRANSACTIONS})
MONTHS = sorted({t["date"][:7] for t in TRANSACTIONS})  # ["2026-08", "2026-09", "2026-10"]
