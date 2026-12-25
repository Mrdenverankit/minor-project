from flask import Blueprint, session

from middleware.auth import api_response, login_required
from services.dashboard_service import (
    admin_summary, doctor_summary, patient_summary, receptionist_summary,
)

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@dashboard_bp.get("/summary")
@login_required
def summary():
    role = session["role"]
    user_id = session["user_id"]

    if role == "admin":
        data = admin_summary()
    elif role == "doctor":
        data = doctor_summary(user_id)
    elif role == "patient":
        data = patient_summary(user_id)
    elif role == "receptionist":
        data = receptionist_summary()
    else:
        return api_response(False, error="Unknown role.", status=403)

    if data is None:
        return api_response(False, error="No profile is linked to this account.", status=404)

    data["role"] = role
    return api_response(True, data)
