from database import query_one, execute, transaction
from utils.security import (
    hash_password, verify_password, validate_email, validate_phone,
    validate_password, make_reset_token, hash_reset_token, audit,
)
from datetime import datetime


class ServiceError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def register_patient(data, ip=None):
    """Public self-registration. Creates a users row and a linked patients row."""
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    gender = data.get("gender")
    dob = data.get("date_of_birth")

    if not full_name or len(full_name) > 100:
        raise ServiceError("Full name is required (max 100 characters).")
    if not validate_email(email):
        raise ServiceError("A valid email is required.")
    if not validate_phone(phone):
        raise ServiceError("A valid phone number is required.")
    err = validate_password(password)
    if err:
        raise ServiceError(err)
    if gender not in ("Male", "Female", "Other"):
        raise ServiceError("Gender must be Male, Female, or Other.")
    if not dob:
        raise ServiceError("Date of birth is required (YYYY-MM-DD).")

    if query_one("SELECT id FROM users WHERE email = %s", (email,)):
        raise ServiceError("An account with this email already exists.", status=409)

    with transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) "
            "VALUES (%s, %s, %s, %s, 'patient')",
            (email, hash_password(password), full_name, phone),
        )
        user_id = cur.lastrowid
        cur.execute("SELECT COUNT(*) AS n FROM patients")
        seq = cur.fetchone()["n"] + 1
        patient_code = f"PAT-{seq:06d}"
        cur.execute(
            "INSERT INTO patients (user_id, patient_code, full_name, gender, date_of_birth, phone, email) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (user_id, patient_code, full_name, gender, dob, phone, email),
        )

    audit(user_id, "REGISTER", "users", user_id, ip)
    return user_id


def authenticate(email, password, ip=None, allowed_roles=None):
    email = (email or "").strip().lower()
    user = query_one(
        "SELECT id, email, password_hash, full_name, role, is_active FROM users WHERE email = %s",
        (email,),
    )
    if not user or not verify_password(user["password_hash"], password or ""):
        audit(None, "LOGIN_FAILED", "users", None, ip, f"email={email}")
        raise ServiceError("Invalid email or password.", status=401)
    if allowed_roles is not None and user["role"] not in allowed_roles:
        audit(user["id"], "LOGIN_FAILED", "users", user["id"], ip, "Wrong sign-in portal")
        raise ServiceError("Invalid email or password.", status=401)
    if not user["is_active"]:
        raise ServiceError("This account is disabled. Contact the administrator.", status=403)

    execute("UPDATE users SET last_login_at = NOW() WHERE id = %s", (user["id"],))
    audit(user["id"], "LOGIN", "users", user["id"], ip)
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
    }


def register_admin(data, actor_id, ip=None):
    full_name = data.get("full_name")
    email = data.get("email")
    phone = data.get("phone")
    if not isinstance(full_name, str) or not isinstance(email, str):
        raise ServiceError("Full name and email are required.")
    if phone is not None and not isinstance(phone, str):
        raise ServiceError("Phone number must be text.")
    full_name = full_name.strip()
    email = email.strip().lower()
    phone = (phone or "").strip()
    password = data.get("password") or ""

    if len(full_name) < 2 or len(full_name) > 100:
        raise ServiceError("Full name must be between 2 and 100 characters.")
    if not validate_email(email):
        raise ServiceError("A valid email is required.")
    if phone and not validate_phone(phone):
        raise ServiceError("A valid phone number is required.")
    err = validate_password(password)
    if err:
        raise ServiceError(err)
    if query_one("SELECT id FROM users WHERE email = %s", (email,)):
        raise ServiceError("An account with this email already exists.", status=409)

    with transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) "
            "VALUES (%s, %s, %s, %s, 'admin')",
            (email, hash_password(password), full_name, phone or None),
        )
        user_id = cur.lastrowid

    audit(actor_id, "CREATE_ADMIN", "users", user_id, ip)
    return user_id


def register_doctor(data, ip=None):
    """Public demo registration for doctors with a linked doctors profile."""
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    specialization = (data.get("specialization") or "").strip()
    qualifications = (data.get("qualifications") or "").strip()

    if len(full_name) < 2 or len(full_name) > 100:
        raise ServiceError("Full name must be between 2 and 100 characters.")
    if not validate_email(email):
        raise ServiceError("A valid email is required.")
    if not validate_phone(phone):
        raise ServiceError("A valid phone number is required.")
    err = validate_password(password)
    if err:
        raise ServiceError(err)
    if not specialization or len(specialization) > 100:
        raise ServiceError("Specialization is required (max 100 characters).")
    if not qualifications or len(qualifications) > 255:
        raise ServiceError("Qualifications are required (max 255 characters).")

    try:
        department_id = int(data.get("department_id"))
        experience_years = int(data.get("experience_years"))
        consultation_fee = float(data.get("consultation_fee"))
    except (TypeError, ValueError):
        raise ServiceError("Department, experience and consultation fee are required.")
    if department_id < 1:
        raise ServiceError("Select a valid department.")
    if experience_years < 0 or experience_years > 60:
        raise ServiceError("Experience must be between 0 and 60 years.")
    if consultation_fee < 0 or consultation_fee > 100000:
        raise ServiceError("Consultation fee must be between 0 and 100000.")
    department = query_one(
        "SELECT id FROM departments WHERE id = %s AND is_active = 1",
        (department_id,),
    )
    if not department:
        raise ServiceError("Selected department does not exist.")
    if query_one("SELECT id FROM users WHERE email = %s", (email,)):
        raise ServiceError("An account with this email already exists.", status=409)

    with transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) "
            "VALUES (%s, %s, %s, %s, 'doctor')",
            (email, hash_password(password), full_name, phone),
        )
        user_id = cur.lastrowid
        cur.execute(
            """INSERT INTO doctors
               (user_id, department_id, specialization, qualifications,
                experience_years, consultation_fee, is_available)
               VALUES (%s, %s, %s, %s, %s, %s, 1)""",
            (user_id, department_id, specialization, qualifications,
             experience_years, consultation_fee),
        )
        doctor_id = cur.lastrowid

    audit(user_id, "REGISTER_DOCTOR", "doctors", doctor_id, ip)
    return user_id


def register_receptionist(data, ip=None):
    """Public demo registration for receptionist staff accounts."""
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""

    if len(full_name) < 2 or len(full_name) > 100:
        raise ServiceError("Full name must be between 2 and 100 characters.")
    if not validate_email(email):
        raise ServiceError("A valid email is required.")
    if not validate_phone(phone):
        raise ServiceError("A valid phone number is required.")
    err = validate_password(password)
    if err:
        raise ServiceError(err)
    if query_one("SELECT id FROM users WHERE email = %s", (email,)):
        raise ServiceError("An account with this email already exists.", status=409)

    with transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) "
            "VALUES (%s, %s, %s, %s, 'receptionist')",
            (email, hash_password(password), full_name, phone),
        )
        user_id = cur.lastrowid

    audit(user_id, "REGISTER_RECEPTIONIST", "users", user_id, ip)
    return user_id


def request_password_reset(email, ip=None):
    """Creates a reset token. There is no email service in this demo, so the raw
    token is returned to the caller (shown on screen). Only its hash is stored."""
    email = (email or "").strip().lower()
    user = query_one("SELECT id FROM users WHERE email = %s AND is_active = 1", (email,))
    if not user:
        return None  # caller returns the same generic message either way
    raw, token_hash, expires = make_reset_token()
    execute(
        "UPDATE users SET reset_token_hash = %s, reset_token_expires = %s WHERE id = %s",
        (token_hash, expires, user["id"]),
    )
    audit(user["id"], "PASSWORD_RESET_REQUEST", "users", user["id"], ip)
    return raw


def reset_password(raw_token, new_password, ip=None):
    err = validate_password(new_password)
    if err:
        raise ServiceError(err)
    token_hash = hash_reset_token(raw_token or "")
    user = query_one(
        "SELECT id FROM users WHERE reset_token_hash = %s AND reset_token_expires > NOW()",
        (token_hash,),
    )
    if not user:
        raise ServiceError("Reset link is invalid or has expired.", status=400)
    execute(
        "UPDATE users SET password_hash = %s, reset_token_hash = NULL, reset_token_expires = NULL "
        "WHERE id = %s",
        (hash_password(new_password), user["id"]),
    )
    audit(user["id"], "PASSWORD_RESET", "users", user["id"], ip)
