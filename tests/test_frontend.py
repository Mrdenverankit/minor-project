from config import Config
from app import create_app


def test_flask_serves_frontend_from_same_origin(client):
    home = client.get("/")
    admin_login = client.get("/admin-login.html")
    api_script = client.get("/js/api.js")

    assert home.status_code == 200
    assert b"Healthcare Management System" in home.data
    assert admin_login.status_code == 200
    assert api_script.status_code == 200
    assert b'const API_BASE = "";' in api_script.data


def test_app_uses_secure_session_cookie_setting(monkeypatch):
    monkeypatch.setattr(Config, "SESSION_COOKIE_SECURE", True)

    app = create_app()

    assert app.config["SESSION_COOKIE_SECURE"] is True


def test_role_portal_pages_are_served(client):
    for path in (
        "/doctor-login.html",
        "/doctor-register.html",
        "/receptionist-login.html",
        "/receptionist-register.html",
    ):
        response = client.get(path)
        assert response.status_code == 200
