from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import Config
from database import check_connection
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.patients import patients_bp
from routes.doctors import doctors_bp
from routes.departments import departments_bp
from routes.operations import operations_bp


def create_app():
    app = Flask(
        __name__,
        static_folder=Config.FRONTEND_FOLDER,
        static_url_path="",
    )
    app.config.from_object(Config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set. Add it to the project-root .env file (see .env.example).")

    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=Config.SESSION_COOKIE_SECURE,
        PERMANENT_SESSION_LIFETIME=Config.SESSION_LIFETIME,
        MAX_CONTENT_LENGTH=Config.MAX_CONTENT_LENGTH,
    )

    import os
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

    CORS(
        app,
        resources={r"/api/*": {"origins": [Config.FRONTEND_ORIGIN]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "X-Requested-With"],
    )

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
        return response

    @app.get("/")
    def frontend_home():
        return send_from_directory(Config.FRONTEND_FOLDER, "index.html")

    @app.get("/api/health")
    def health():
        db_ok = check_connection()
        return jsonify({
            "status": "ok" if db_ok else "error",
            "database": "connected" if db_ok else "unreachable",
        }), (200 if db_ok else 503)

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(patients_bp)
    app.register_blueprint(doctors_bp)
    app.register_blueprint(departments_bp)
    app.register_blueprint(operations_bp)

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        return jsonify({"success": False, "error": err.description, "code": err.code}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        app.logger.exception("Unhandled error")
        return jsonify({"success": False, "error": "Internal server error", "code": 500}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=Config.DEBUG)
