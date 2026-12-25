from database import query_one, query_all, transaction, execute
from utils.security import audit
from utils import validators as v
from utils.serializers import json_row, json_rows
from services.auth_service import ServiceError

GENDERS = ("Male", "Female", "Other")
BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
PAGE_SIZE = 50


def _clean_patient(data):
    return {
        "full_name": v.text(data, "full_name", 100, True, "Full name"),
        "gender": v.choice(data, "gender", GENDERS, True, "Gender"),
        "date_of_birth": v.parse_date(data, "date_of_birth", True, "Date of birth"),
        "phone": v.phone(data, "phone", True, "Phone"),
        "email": v.email(data, "email", False, "Email"),
        "blood_group": v.choice(data, "blood_group", BLOOD_GROUPS, False, "Blood group"),
        "address": v.text(data, "address", 255, False, "Address"),
        "emergency_contact_name": v.text(data, "emergency_contact_name", 100, False, "Emergency contact name"),
        "emergency_contact_phone": v.phone(data, "emergency_contact_phone", False, "Emergency contact phone"),
        "medical_history": v.text(data, "medical_history", 5000, False, "Medical history"),
    }


def list_patients(q="", page=1):
    like = f"%{q}%"
    rows = query_all(
        """
        SELECT id, patient_code, full_name, gender, date_of_birth, phone, email, blood_group
        FROM patients
        WHERE is_active = 1
          AND (full_name LIKE %s OR patient_code LIKE %s OR phone LIKE %s)
        ORDER BY id DESC
        LIMIT %s OFFSET %s
        """,
        (like, like, like, PAGE_SIZE, (page - 1) * PAGE_SIZE),
    )
    return json_rows(rows)


def list_patients_for_doctor(user_id, q="", page=1):
    doctor = query_one("SELECT id FROM doctors WHERE user_id = %s", (user_id,))
    if not doctor:
        raise ServiceError("No doctor profile is linked to this account.", status=404)
    like = f"%{q}%"
    rows = query_all(
        """
        SELECT DISTINCT p.id, p.patient_code, p.full_name, p.gender,
               p.date_of_birth, p.phone, p.email, p.blood_group
        FROM patients p
        WHERE p.is_active = 1
          AND (p.full_name LIKE %s OR p.patient_code LIKE %s OR p.phone LIKE %s)
          AND (
              EXISTS (
                  SELECT 1 FROM appointments a
                  WHERE a.patient_id = p.id AND a.doctor_id = %s
              )
              OR EXISTS (
                  SELECT 1 FROM patient_checkups c
                  WHERE c.patient_id = p.id AND c.doctor_id = %s
              )
              OR EXISTS (
                  SELECT 1 FROM prescriptions r
                  WHERE r.patient_id = p.id AND r.doctor_id = %s
              )
          )
        ORDER BY p.id DESC
        LIMIT %s OFFSET %s
        """,
        (like, like, like, doctor["id"], doctor["id"], doctor["id"],
         PAGE_SIZE, (page - 1) * PAGE_SIZE),
    )
    return json_rows(rows)


def list_patients_for_admin(q="", page=1, status="all"):
    like = f"%{q}%"
    status_filter = {
        "all": "1 = 1",
        "active": "is_active = 1",
        "inactive": "is_active = 0",
    }[status]
    rows = query_all(
        f"""
        SELECT id, patient_code, full_name, gender, date_of_birth, phone, email,
               blood_group, is_active
        FROM patients
        WHERE {status_filter}
          AND (full_name LIKE %s OR patient_code LIKE %s OR phone LIKE %s)
        ORDER BY id DESC
        LIMIT %s OFFSET %s
        """,
        (like, like, like, PAGE_SIZE, (page - 1) * PAGE_SIZE),
    )
    return json_rows(rows)


def get_patient(pid, include_inactive=False):
    active_filter = "" if include_inactive else " AND is_active = 1"
    row = query_one(f"SELECT * FROM patients WHERE id = %s{active_filter}", (pid,))
    if not row:
        raise ServiceError("Patient not found.", status=404)
    row.pop("user_id", None)
    return json_row(row)


def get_patient_id_for_user(user_id):
    row = query_one("SELECT id FROM patients WHERE user_id = %s", (user_id,))
    return row["id"] if row else None


def create_patient(data, actor_id):
    c = _clean_patient(data)
    with transaction() as cur:
        # Keys in c are fixed names defined above, never user input.
        cur.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM patients")
        code = f"PAT-{cur.fetchone()['n']:06d}"
        cols = list(c.keys()) + ["patient_code", "created_by"]
        placeholders = ", ".join(["%s"] * len(cols))
        cur.execute(
            f"INSERT INTO patients ({', '.join(cols)}) VALUES ({placeholders})",
            list(c.values()) + [code, actor_id],
        )
        new_id = cur.lastrowid
    audit(actor_id, "CREATE_PATIENT", "patients", new_id)
    return new_id


def update_patient(pid, data, actor_id):
    get_patient(pid)  # raises 404 if missing
    c = _clean_patient(data)
    sets = ", ".join(f"{k} = %s" for k in c)
    execute(f"UPDATE patients SET {sets} WHERE id = %s", list(c.values()) + [pid])
    audit(actor_id, "UPDATE_PATIENT", "patients", pid)


def deactivate_patient(pid, actor_id):
    get_patient(pid)
    execute("UPDATE patients SET is_active = 0 WHERE id = %s", (pid,))
    audit(actor_id, "DELETE_PATIENT", "patients", pid, details="soft delete")


def restore_patient(pid, actor_id):
    get_patient(pid, include_inactive=True)
    execute("UPDATE patients SET is_active = 1 WHERE id = %s", (pid,))
    audit(actor_id, "RESTORE_PATIENT", "patients", pid)
