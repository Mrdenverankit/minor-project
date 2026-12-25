from flask import Blueprint, request, session

from middleware.auth import api_response, login_required, role_required, csrf_guard
from services.auth_service import (
    ServiceError, register_patient, register_admin, authenticate,
    register_doctor, register_receptionist, request_password_reset, reset_password,
)
from utils.security import audit

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _json():
    return request.get_json(silent=True) or {}


@auth_bp.post("/register")
@csrf_guard
def register():
    try:
        user_id = register_patient(_json(), ip=request.remote_addr)
        return api_response(True, {"user_id": user_id, "message": "Registration successful. Please log in."}, status=201)
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@auth_bp.post("/login")
@csrf_guard
def login():
    data = _json()
    try:
        user = authenticate(
            data.get("email"),
            data.get("password"),
            ip=request.remote_addr,
            allowed_roles=("doctor", "patient", "receptionist"),
        )
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)

    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    return api_response(True, user)


@auth_bp.post("/admin/login")
@csrf_guard
def admin_login():
    data = _json()
    try:
        user = authenticate(
            data.get("email"),
            data.get("password"),
            ip=request.remote_addr,
            allowed_roles=("admin",),
        )
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)

    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    return api_response(True, user)


@auth_bp.post("/admin/register")
@csrf_guard
@login_required
@role_required("admin")
def register_admin_account():
    try:
        user_id = register_admin(_json(), session["user_id"], ip=request.remote_addr)
        return api_response(
            True,
            {"user_id": user_id, "message": "Admin account created successfully."},
            status=201,
        )
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@auth_bp.post("/doctor/register")
@csrf_guard
def register_doctor_account():
    try:
        user_id = register_doctor(_json(), ip=request.remote_addr)
        return api_response(True, {"user_id": user_id, "message": "Doctor account created successfully."}, status=201)
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@auth_bp.post("/doctor/login")
@csrf_guard
def doctor_login():
    data = _json()
    try:
        user = authenticate(
            data.get("email"), data.get("password"), ip=request.remote_addr,
            allowed_roles=("doctor",),
        )
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    return api_response(True, user)


@auth_bp.post("/receptionist/register")
@csrf_guard
def register_receptionist_account():
    try:
        user_id = register_receptionist(_json(), ip=request.remote_addr)
        return api_response(True, {"user_id": user_id, "message": "Receptionist account created successfully."}, status=201)
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@auth_bp.post("/receptionist/login")
@csrf_guard
def receptionist_login():
    data = _json()
    try:
        user = authenticate(
            data.get("email"), data.get("password"), ip=request.remote_addr,
            allowed_roles=("receptionist",),
        )
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    return api_response(True, user)


@auth_bp.post("/logout")
@csrf_guard
@login_required
def logout():
    audit(session.get("user_id"), "LOGOUT", "users", session.get("user_id"), request.remote_addr)
    session.clear()
    return api_response(True, {"message": "Logged out."})


@auth_bp.get("/me")
@login_required
def me():
    return api_response(True, {
        "id": session["user_id"],
        "role": session["role"],
        "full_name": session["full_name"],
    })


@auth_bp.post("/forgot-password")
@csrf_guard
def forgot_password():
    raw = request_password_reset(_json().get("email"), ip=request.remote_addr)
    # Same message whether or not the email exists, to avoid account enumeration.
    payload = {"message": "If the email exists, a reset token has been generated."}
    if raw:
        # Demo mode: no email service, so the token is returned directly.
        payload["demo_reset_token"] = raw
    return api_response(True, payload)


@auth_bp.post("/reset-password")
@csrf_guard
def reset():
    data = _json()
    try:
        reset_password(data.get("token"), data.get("new_password"), ip=request.remote_addr)
        return api_response(True, {"message": "Password updated. Please log in."})
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)
