from flask import Blueprint, request, session

from middleware.auth import api_response, login_required, role_required, csrf_guard
from services import doctor_service as ds
from services.auth_service import ServiceError

doctors_bp = Blueprint("doctors", __name__, url_prefix="/api/doctors")


def _json():
    return request.get_json(silent=True) or {}


def _is_patient():
    return session.get("role") == "patient"


@doctors_bp.get("")
@login_required
def list_all():
    q = (request.args.get("q") or "").strip()[:100] or None
    dept_raw = request.args.get("department_id")
    try:
        dept = int(dept_raw) if dept_raw else None
    except ValueError:
        return api_response(False, error="Invalid department filter.", status=400)
    # Patients only see active, available doctors
    rows = ds.list_doctors(q=q, department_id=dept, public_only=_is_patient())
    return api_response(True, rows)


@doctors_bp.get("/<int:did>")
@login_required
def get_one(did):
    try:
        return api_response(True, ds.get_doctor(did, public_only=_is_patient()))
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@doctors_bp.post("")
@csrf_guard
@login_required
@role_required("admin")
def create():
    try:
        did = ds.create_doctor(_json(), session["user_id"])
        return api_response(True, {"id": did, "message": "Doctor added."}, status=201)
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@doctors_bp.put("/<int:did>")
@csrf_guard
@login_required
@role_required("admin")
def update(did):
    try:
        ds.update_doctor(did, _json(), session["user_id"])
        return api_response(True, {"message": "Doctor updated."})
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@doctors_bp.delete("/<int:did>")
@csrf_guard
@login_required
@role_required("admin")
def delete(did):
    try:
        ds.deactivate_doctor(did, session["user_id"])
        return api_response(True, {"message": "Doctor deactivated."})
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)
