from datetime import date

from invoices.dates import format_due_date


def test_due_in_30_days():
    assert format_due_date(date(2026, 12, 1)) == "2026-12-31"
