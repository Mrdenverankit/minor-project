from datetime import date, datetime, timedelta
from decimal import Decimal

from database import query_one, query_all


def _clean(value):
    """Convert DB types to JSON-friendly values."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, timedelta):  # MySQL TIME columns
        total = int(value.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}"
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y, %H:%M")
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    return value


def _clean_row(row):
    return {k: _clean(v) for k, v in (row or {}).items()}


def _clean_rows(rows):
    return [_clean_row(r) for r in rows]


def admin_summary():
    stats = query_one("""
        SELECT
          (SELECT COUNT(*) FROM patients WHERE is_active = 1) AS total_patients,
          (SELECT COUNT(*) FROM doctors) AS total_doctors,
          (SELECT COUNT(*) FROM appointments) AS total_appointments,
          (SELECT COUNT(*) FROM appointments WHERE appointment_date = CURDATE()) AS today_appointments,
          (SELECT COUNT(*) FROM appointments WHERE status = 'Pending') AS pending_appointments,
          (SELECT COALESCE(SUM(amount), 0) FROM payments WHERE status = 'Success') AS total_revenue
    """)
    activity = query_all("""
        SELECT a.created_at, u.full_name, a.action, a.details
        FROM audit_logs a
        LEFT JOIN users u ON u.id = a.user_id
        ORDER BY a.created_at DESC
        LIMIT 8
    """)
    return {
        "stats": _clean_row(stats),
        "lists": {"recent_activity": _clean_rows(activity)},
    }


def doctor_summary(user_id):
    doc = query_one("SELECT id FROM doctors WHERE user_id = %s", (user_id,))
    if not doc:
        return None
    d = doc["id"]
    stats = query_one("""
        SELECT
          (SELECT COUNT(*) FROM appointments WHERE doctor_id = %s AND appointment_date = CURDATE()) AS today_appointments,
          (SELECT COUNT(DISTINCT patient_id) FROM appointments WHERE doctor_id = %s) AS total_patients,
          (SELECT COUNT(*) FROM appointments WHERE doctor_id = %s AND status = 'Pending') AS pending_appointments,
          (SELECT COUNT(*) FROM appointments WHERE doctor_id = %s AND status = 'Completed') AS completed_appointments
    """, (d, d, d, d))
    today = query_all("""
        SELECT a.appointment_time, a.appointment_code, p.full_name AS patient_name, a.status, a.reason
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        WHERE a.doctor_id = %s AND a.appointment_date = CURDATE()
        ORDER BY a.appointment_time
        LIMIT 20
    """, (d,))
    return {
        "stats": _clean_row(stats),
        "lists": {"today_appointments": _clean_rows(today)},
    }


def patient_summary(user_id):
    pat = query_one("SELECT id FROM patients WHERE user_id = %s", (user_id,))
    if not pat:
        return None
    p = pat["id"]
    stats = query_one("""
        SELECT
          (SELECT COUNT(*) FROM appointments
             WHERE patient_id = %s AND appointment_date >= CURDATE() AND status IN ('Pending', 'Approved')) AS upcoming_appointments,
          (SELECT COUNT(*) FROM appointments WHERE patient_id = %s) AS total_appointments,
          (SELECT COALESCE(SUM(total_amount), 0) FROM bills
             WHERE patient_id = %s AND status IN ('Unpaid', 'Partially Paid')) AS unpaid_amount,
          (SELECT COUNT(*) FROM prescriptions WHERE patient_id = %s) AS prescriptions
    """, (p, p, p, p))
    upcoming = query_all("""
        SELECT a.appointment_date, a.appointment_time, a.status, u.full_name AS doctor_name
        FROM appointments a
        JOIN doctors d ON d.id = a.doctor_id
        JOIN users u ON u.id = d.user_id
        WHERE a.patient_id = %s AND a.appointment_date >= CURDATE() AND a.status IN ('Pending', 'Approved')
        ORDER BY a.appointment_date, a.appointment_time
        LIMIT 10
    """, (p,))
    return {
        "stats": _clean_row(stats),
        "lists": {"upcoming_appointments": _clean_rows(upcoming)},
    }


def receptionist_summary():
    stats = query_one("""
        SELECT
          (SELECT COUNT(*) FROM appointments WHERE appointment_date = CURDATE()) AS today_appointments,
          (SELECT COUNT(*) FROM appointments WHERE status = 'Pending') AS pending_appointments,
          (SELECT COUNT(*) FROM patients WHERE DATE(created_at) = CURDATE()) AS patients_registered_today,
          (SELECT COUNT(*) FROM bills WHERE status IN ('Unpaid', 'Partially Paid')) AS unpaid_bills
    """)
    queue = query_all("""
        SELECT a.appointment_time, a.appointment_code, p.full_name AS patient_name,
               u.full_name AS doctor_name, a.status, a.reason AS complaint
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        JOIN users u ON u.id = d.user_id
        WHERE a.appointment_date = CURDATE()
        ORDER BY a.appointment_time
        LIMIT 25
    """)
    return {
        "stats": _clean_row(stats),
        "lists": {"today_queue": _clean_rows(queue)},
    }
