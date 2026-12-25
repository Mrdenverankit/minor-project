from werkzeug.security import generate_password_hash, check_password_hash
import re
import secrets
import hashlib
from datetime import datetime, timedelta

from database import execute

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{7,15}$")
ROLES = ("admin", "doctor", "patient", "receptionist")


def hash_password(password):
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password_hash, password):
    return check_password_hash(password_hash, password)


def validate_password(password):
    """At least 8 chars, with a letter and a digit."""
    if not isinstance(password, str) or len(password) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one digit."
    return None


def validate_email(email):
    return bool(isinstance(email, str) and len(email) <= 120 and EMAIL_RE.match(email))


def validate_phone(phone):
    return bool(isinstance(phone, str) and PHONE_RE.match(phone))


def make_reset_token():
    """Return (raw_token, token_hash, expires_at). Only the hash is stored."""
    raw = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    expires = datetime.now() + timedelta(minutes=30)
    return raw, token_hash, expires


def hash_reset_token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def audit(user_id, action, table_name=None, record_id=None, ip=None, details=None):
    """Write one row to audit_logs. Never raises, so it cannot break a request."""
    try:
        execute(
            "INSERT INTO audit_logs (user_id, action, table_name, record_id, ip_address, details) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (user_id, action, table_name, record_id, ip, (details or "")[:500]),
        )
    except Exception:
        pass
