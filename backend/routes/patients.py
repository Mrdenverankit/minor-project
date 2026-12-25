from flask import Blueprint, request, session

from middleware.auth import api_response, login_required, role_required, csrf_guard
from services import patient_service as ps
from services.auth_service import ServiceError

patients_bp = Blueprint("patients", __name__, url_prefix="/api/patients")

STAFF = ("admin", "receptionist")
CLINICAL = ("admin", "receptionist", "doctor")


def _json():
    return request.get_json(silent=True) or {}


def _page():
    try:
        return max(int(request.args.get("page", 1)), 1)
    except ValueError:
        return 1


@patients_bp.get("")
@login_required
@role_required(*CLINICAL)
def list_all():
    q = (request.args.get("q") or "").strip()[:100]
    if session["role"] == "doctor":
        return api_response(True, ps.list_patients_for_doctor(session["user_id"], q, _page()))
    return api_response(True, ps.list_patients(q, _page()))


@patients_bp.get("/admin")
@login_required
@role_required("admin")
def admin_list():
    q = (request.args.get("q") or "").strip()[:100]
    status = request.args.get("status", "all")
    if status not in ("all", "active", "inactive"):
        return api_response(False, error="Status must be all, active, or inactive.", status=400)
    return api_response(True, ps.list_patients_for_admin(q, _page(), status))


@patients_bp.get("/me")
@login_required
@role_required("patient")
def my_profile():
    pid = ps.get_patient_id_for_user(session["user_id"])
    if not pid:
        return api_response(False, error="No patient profile is linked to this account.", status=404)
    return api_response(True, ps.get_patient(pid))


@patients_bp.get("/<int:pid>")
@login_required
def get_one(pid):
    role = session["role"]
    if role == "patient":
        if ps.get_patient_id_for_user(session["user_id"]) != pid:
            return api_response(False, error="You can only view your own record.", status=403)
    elif role not in CLINICAL:
        return api_response(False, error="You do not have permission for this action.", status=403)
    try:
        return api_response(True, ps.get_patient(pid, include_inactive=(role == "admin")))
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@patients_bp.post("")
@csrf_guard
@login_required
@role_required(*STAFF)
def create():
    try:
        pid = ps.create_patient(_json(), session["user_id"])
        return api_response(True, {"id": pid, "message": "Patient registered."}, status=201)
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@patients_bp.put("/<int:pid>")
@csrf_guard
@login_required
@role_required(*STAFF)
def update(pid):
    try:
        ps.update_patient(pid, _json(), session["user_id"])
        return api_response(True, {"message": "Patient updated."})
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@patients_bp.delete("/<int:pid>")
@csrf_guard
@login_required
@role_required("admin")
def delete(pid):
    try:
        ps.deactivate_patient(pid, session["user_id"])
        return api_response(True, {"message": "Patient removed from active records."})
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)


@patients_bp.post("/<int:pid>/restore")
@csrf_guard
@login_required
@role_required("admin")
def restore(pid):
    try:
        ps.restore_patient(pid, session["user_id"])
        return api_response(True, {"message": "Patient restored to active records."})
    except ServiceError as e:
        return api_response(False, error=str(e), status=e.status)
