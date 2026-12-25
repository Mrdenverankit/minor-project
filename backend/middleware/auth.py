from functools import wraps

from flask import session, jsonify, request


def api_response(success, data=None, error=None, status=200):
    body = {"success": success}
    if success:
        body["data"] = data
    else:
        body["error"] = error
    return jsonify(body), status


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return api_response(False, error="Please log in first.", status=401)
        return view(*args, **kwargs)
    return wrapper


def role_required(*allowed_roles):
    """Use after @login_required. Allows only users whose role is in allowed_roles."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if session.get("role") not in allowed_roles:
                return api_response(False, error="You do not have permission for this action.", status=403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


def csrf_guard(view):
    """Require a custom header on state-changing requests. Browsers block cross-site
    custom headers without a CORS preflight, which our CORS config does not allow."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if request.headers.get("X-Requested-With") != "HMS-Frontend":
                return api_response(False, error="Missing or invalid request header.", status=400)
        return view(*args, **kwargs)
    return wrapper
