"""Due dates of invoices."""

from datetime import date, timedelta


def format_due_date(issued: date, days: int = 30) -> str:
    """The due date, days after the issue date, as YYYY-MM-DD."""
    return (issued + timedelta(days=days)).isoformat()
