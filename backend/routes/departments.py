from flask import Blueprint

from middleware.auth import api_response, login_required
from services.department_service import list_departments

departments_bp = Blueprint("departments", __name__, url_prefix="/api/departments")


@departments_bp.get("/public")
def list_public():
    return api_response(True, list_departments())

@departments_bp.get("")
@login_required
def list_all():
    return api_response(True, list_departments())
