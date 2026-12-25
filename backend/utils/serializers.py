from datetime import date, datetime, timedelta
from decimal import Decimal


def _convert(value):
    """Turn DB types into JSON-safe values. datetime must be checked before date."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, timedelta):  # MySQL TIME columns
        total = int(value.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"
    return value


def json_row(row):
    return {k: _convert(v) for k, v in (row or {}).items()}


def json_rows(rows):
    return [json_row(r) for r in rows]
