from database import query_one, query_all, transaction, execute
from utils.security import audit, hash_password, validate_password
from utils import validators as v
from utils.serializers import json_row, json_rows
from services.auth_service import ServiceError

BASE_SELECT = """
    SELECT d.id, d.department_id, dep.name AS department, u.id AS user_id,
           u.full_name, u.email, u.phone, u.is_active AS account_active,
           d.specialization, d.qualifications, d.experience_years,
           d.consultation_fee, d.is_available
    FROM doctors d
    JOIN users u ON u.id = d.user_id
    JOIN departments dep ON dep.id = d.department_id
"""


def _is_public(row):
    return bool(row["account_active"]) and bool(row["is_available"])


def _clean_doctor(data, creating):
    """Validate doctor fields. Creating also needs email and password (checked by caller)."""
    return {
        "full_name": v.text(data, "full_name", 100, True, "Full name"),
        "phone": v.phone(data, "phone", True, "Phone"),
        "department_id": v.parse_int(data, "department_id", 1, 10**9, True, "Department"),
        "specialization": v.text(data, "specialization", 100, True, "Specialization"),
        "qualifications": v.text(data, "qualifications", 255, True, "Qualifications"),
        "experience_years": v.parse_int(data, "experience_years", 0, 60, True, "Experience"),
        "consultation_fee": v.parse_decimal(data, "consultation_fee", 0, 100000, True, "Consultation fee"),
        "is_available": v.parse_bool(data, "is_available", True),
    }


def _check_department(department_id):
    dept = query_one(
        "SELECT id FROM departments WHERE id = %s AND is_active = 1", (department_id,)
    )
    if not dept:
        raise ServiceError("Selected department does not exist.", status=400)


def list_doctors(q=None, department_id=None, public_only=False):
    conditions, params = [], []
    if q:
        like = f"%{q}%"
        conditions.append("(u.full_name LIKE %s OR d.specialization LIKE %s)")
        params += [like, like]
    if department_id:
        conditions.append("d.department_id = %s")
        params.append(department_id)
    if public_only:
        conditions.append("u.is_active = 1 AND d.is_available = 1")
    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    rows = query_all(BASE_SELECT + where + " ORDER BY u.full_name", tuple(params))
    return json_rows(rows)


def get_doctor(did, public_only=False):
    row = query_one(BASE_SELECT + " WHERE d.id = %s", (did,))
    if not row or (public_only and not _is_public(row)):
        raise ServiceError("Doctor not found.", status=404)
    row.pop("user_id", None)
    return json_row(row)


def create_doctor(data, actor_id):
    c = _clean_doctor(data, creating=True)
    email = v.email(data, "email", True, "Email")
    password = data.get("password") or ""
    err = validate_password(password)
    if err:
        raise ServiceError(err)
    _check_department(c["department_id"])
    if query_one("SELECT id FROM users WHERE email = %s", (email,)):
        raise ServiceError("An account with this email already exists.", status=409)

    with transaction() as cur:
        cur.execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (%s, %s, %s, %s, 'doctor')",
            (email, hash_password(password), c["full_name"], c["phone"]),
        )
        user_id = cur.lastrowid
        cur.execute(
            """INSERT INTO doctors (user_id, department_id, specialization, qualifications,
                                    experience_years, consultation_fee, is_available)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (user_id, c["department_id"], c["specialization"], c["qualifications"],
             c["experience_years"], c["consultation_fee"], c["is_available"]),
        )
        doctor_id = cur.lastrowid
    audit(actor_id, "CREATE_DOCTOR", "doctors", doctor_id)
    return doctor_id


def update_doctor(did, data, actor_id):
    row = query_one("SELECT user_id FROM doctors WHERE id = %s", (did,))
    if not row:
        raise ServiceError("Doctor not found.", status=404)
    c = _clean_doctor(data, creating=False)
    _check_department(c["department_id"])
    with transaction() as cur:
        cur.execute(
            "UPDATE users SET full_name = %s, phone = %s WHERE id = %s",
            (c["full_name"], c["phone"], row["user_id"]),
        )
        cur.execute(
            """UPDATE doctors SET department_id = %s, specialization = %s, qualifications = %s,
                                  experience_years = %s, consultation_fee = %s, is_available = %s
               WHERE id = %s""",
            (c["department_id"], c["specialization"], c["qualifications"],
             c["experience_years"], c["consultation_fee"], c["is_available"], did),
        )
    audit(actor_id, "UPDATE_DOCTOR", "doctors", did)


def deactivate_doctor(did, actor_id):
    row = query_one("SELECT user_id FROM doctors WHERE id = %s", (did,))
    if not row:
        raise ServiceError("Doctor not found.", status=404)
    with transaction() as cur:
        cur.execute("UPDATE users SET is_active = 0 WHERE id = %s", (row["user_id"],))
        cur.execute("UPDATE doctors SET is_available = 0 WHERE id = %s", (did,))
    audit(actor_id, "DELETE_DOCTOR", "doctors", did, details="deactivated")
