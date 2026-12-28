from datetime import date, datetime, timedelta
from decimal import Decimal

from database import get_db


def _clean(value):
    """Convert DB types to JSON-friendly values."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, timedelta):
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
    db = get_db()
    today = date.today().isoformat()
    stats = {
        "total_patients": db.patients.count_documents({"is_active": True}),
        "total_doctors": db.doctors.count_documents({}),
        "total_appointments": db.appointments.count_documents({}),
        "today_appointments": db.appointments.count_documents({"appointment_date": today}),
        "pending_appointments": db.appointments.count_documents({"status": "Pending"}),
        "total_revenue": sum(float(p.get("amount", 0) or 0) for p in db.payments.find({"status": "Success"})),
    }
    activity = []
    for log in db.audit_logs.find().sort("created_at", -1).limit(8):
        user = db.users.find_one({"id": log.get("user_id")}) if log.get("user_id") is not None else None
        activity.append({
            "created_at": log.get("created_at"),
            "full_name": user.get("full_name") if user else None,
            "action": log.get("action"),
            "details": log.get("details"),
        })
    return {
        "stats": _clean_row(stats),
        "lists": {"recent_activity": _clean_rows(activity)},
    }


def doctor_summary(user_id):
    db = get_db()
    doc = db.doctors.find_one({"user_id": user_id})
    if not doc:
        return None
    d = doc["id"]
    today = date.today().isoformat()
    today_rows = list(db.appointments.find({"doctor_id": d, "appointment_date": today}).sort("appointment_time", 1).limit(20))
    stats = {
        "today_appointments": len(today_rows),
        "total_patients": len(set(a.get("patient_id") for a in db.appointments.find({"doctor_id": d}) if a.get("patient_id") is not None)),
        "pending_appointments": db.appointments.count_documents({"doctor_id": d, "status": "Pending"}),
        "completed_appointments": db.appointments.count_documents({"doctor_id": d, "status": "Completed"}),
    }
    today = []
    for appointment in today_rows:
        patient = db.patients.find_one({"id": appointment.get("patient_id")})
        today.append({
            "appointment_time": appointment.get("appointment_time"),
            "appointment_code": appointment.get("appointment_code"),
            "patient_name": patient.get("full_name") if patient else None,
            "status": appointment.get("status"),
            "reason": appointment.get("reason"),
        })
    return {
        "stats": _clean_row(stats),
        "lists": {"today_appointments": _clean_rows(today)},
    }


def patient_summary(user_id):
    db = get_db()
    pat = db.patients.find_one({"user_id": user_id})
    if not pat:
        return None
    p = pat["id"]
    today = date.today().isoformat()
    upcoming_rows = [
        a for a in db.appointments.find({
            "patient_id": p,
            "status": {"$in": ["Pending", "Approved"]},
        }) if str(a.get("appointment_date", "")) >= today
    ]
    upcoming_rows.sort(key=lambda a: (str(a.get("appointment_date", "")), str(a.get("appointment_time", ""))))
    stats = {
        "upcoming_appointments": len(upcoming_rows),
        "total_appointments": db.appointments.count_documents({"patient_id": p}),
        "unpaid_amount": sum(float(b.get("total_amount", 0) or 0) for b in db.bills.find({"patient_id": p, "status": {"$in": ["Unpaid", "Partially Paid"]}})),
        "prescriptions": db.prescriptions.count_documents({"patient_id": p}),
    }
    upcoming = []
    for appointment in upcoming_rows[:10]:
        doctor = db.doctors.find_one({"id": appointment.get("doctor_id")})
        user = db.users.find_one({"id": doctor.get("user_id")}) if doctor else None
        upcoming.append({
            "appointment_date": appointment.get("appointment_date"),
            "appointment_time": appointment.get("appointment_time"),
            "status": appointment.get("status"),
            "doctor_name": user.get("full_name") if user else None,
        })
    return {
        "stats": _clean_row(stats),
        "lists": {"upcoming_appointments": _clean_rows(upcoming)},
    }


def receptionist_summary():
    db = get_db()
    today = date.today().isoformat()
    today_appointments = list(db.appointments.find({"appointment_date": today}).sort("appointment_time", 1).limit(25))
    patients_today = sum(1 for p in db.patients.find({}) if str(p.get("created_at", ""))[:10] == today)
    stats = {
        "today_appointments": db.appointments.count_documents({"appointment_date": today}),
        "pending_appointments": db.appointments.count_documents({"status": "Pending"}),
        "patients_registered_today": patients_today,
        "unpaid_bills": db.bills.count_documents({"status": {"$in": ["Unpaid", "Partially Paid"]}}),
    }
    queue = []
    for appointment in today_appointments:
        patient = db.patients.find_one({"id": appointment.get("patient_id")})
        doctor = db.doctors.find_one({"id": appointment.get("doctor_id")})
        user = db.users.find_one({"id": doctor.get("user_id")}) if doctor else None
        queue.append({
            "appointment_time": appointment.get("appointment_time"),
            "appointment_code": appointment.get("appointment_code"),
            "patient_name": patient.get("full_name") if patient else None,
            "doctor_name": user.get("full_name") if user else None,
            "status": appointment.get("status"),
            "complaint": appointment.get("reason"),
        })
    return {
        "stats": _clean_row(stats),
        "lists": {"today_queue": _clean_rows(queue)},
    }
