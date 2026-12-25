import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from services.auth_service import ServiceError

PHONE_RE = re.compile(r"^[0-9+\-\s]{7,15}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _label(key, label):
    return label or key.replace("_", " ").capitalize()


def text(data, key, max_len, required=False, label=None):
    label = _label(key, label)
    raw = data.get(key)
    value = "" if raw is None else str(raw).strip()
    if required and not value:
        raise ServiceError(f"{label} is required.")
    if len(value) > max_len:
        raise ServiceError(f"{label} must be at most {max_len} characters.")
    return value or None


def phone(data, key, required=True, label=None):
    value = text(data, key, 15, required, label)
    if value is None:
        return None
    if not PHONE_RE.match(value):
        raise ServiceError(f"{_label(key, label)} is not a valid phone number.")
    return value


def email(data, key, required=False, label=None):
    value = text(data, key, 120, required, label)
    if value is None:
        return None
    if not EMAIL_RE.match(value):
        raise ServiceError(f"{_label(key, label)} is not a valid email address.")
    return value.lower()


def choice(data, key, options, required=False, label=None):
    value = text(data, key, 30, required, label)
    if value is None:
        return None
    if value not in options:
        raise ServiceError(f"{_label(key, label)} must be one of: {', '.join(options)}.")
    return value


def parse_date(data, key, required=True, label=None, min_year=1900):
    value = text(data, key, 10, required, label)
    if value is None:
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ServiceError(f"{_label(key, label)} must be a valid date (YYYY-MM-DD).")
    if parsed.year < min_year or parsed > date.today():
        raise ServiceError(f"{_label(key, label)} is out of range.")
    return parsed


def parse_date_allow_future(data, key, required=True, label=None, min_year=1900):
    value = text(data, key, 10, required, label)
    if value is None:
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ServiceError(f"{_label(key, label)} must be a valid date (YYYY-MM-DD).")
    if parsed.year < min_year:
        raise ServiceError(f"{_label(key, label)} is out of range.")
    return parsed


def parse_date_not_in_past(data, key, required=True, label=None, min_year=1900):
    parsed = parse_date_allow_future(data, key, required, label, min_year)
    if parsed is not None and parsed < date.today():
        raise ServiceError(f"{_label(key, label)} cannot be in the past.")
    return parsed


def parse_int(data, key, min_value, max_value, required=True, label=None):
    raw = data.get(key)
    if raw is None or raw == "":
        if required:
            raise ServiceError(f"{_label(key, label)} is required.")
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ServiceError(f"{_label(key, label)} must be a whole number.")
    if not min_value <= value <= max_value:
        raise ServiceError(f"{_label(key, label)} must be between {min_value} and {max_value}.")
    return value


def parse_decimal(data, key, min_value, max_value, required=True, label=None):
    raw = data.get(key)
    if raw is None or raw == "":
        if required:
            raise ServiceError(f"{_label(key, label)} is required.")
        return None
    try:
        value = Decimal(str(raw)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ServiceError(f"{_label(key, label)} must be a number.")
    if not value.is_finite():
        raise ServiceError(f"{_label(key, label)} must be a finite number.")
    if not Decimal(str(min_value)) <= value <= Decimal(str(max_value)):
        raise ServiceError(f"{_label(key, label)} must be between {min_value} and {max_value}.")
    return value


def parse_bool(data, key, default=True):
    raw = data.get(key)
    if raw is None:
        return default
    return bool(raw)
