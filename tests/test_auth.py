from contextlib import contextmanager

import pytest


def test_login_sets_authenticated_session(client, monkeypatch):
    from routes import auth

    calls = []

    def fake_authenticate(email, password, ip=None, allowed_roles=None):
        calls.append(allowed_roles)
        return {
            "id": 8, "email": email, "full_name": "Test Patient", "role": "patient"
        }

    monkeypatch.setattr(auth, "authenticate", fake_authenticate)

    response = client.post(
        "/api/auth/login",
        json={"email": "patient@example.test", "password": "Secret123"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert calls == [("doctor", "patient", "receptionist")]
    assert client.get("/api/auth/me").get_json()["data"]["role"] == "patient"


def test_admin_login_sets_admin_session_and_uses_admin_role(client, monkeypatch):
    from routes import auth

    calls = []

    def fake_authenticate(email, password, ip=None, allowed_roles=None):
        calls.append(allowed_roles)
        return {
            "id": 9, "email": email, "full_name": "Test Admin", "role": "admin"
        }

    monkeypatch.setattr(auth, "authenticate", fake_authenticate)
    response = client.post(
        "/api/auth/admin/login",
        json={"email": "admin@example.test", "password": "Secret123"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 200
    assert calls == [("admin",)]
    assert client.get("/api/auth/me").get_json()["data"]["role"] == "admin"


@pytest.mark.parametrize(
    ("endpoint", "role"),
    [
        ("/api/auth/doctor/login", "doctor"),
        ("/api/auth/receptionist/login", "receptionist"),
    ],
)
def test_role_specific_login_sets_session(client, monkeypatch, endpoint, role):
    from routes import auth

    expected_roles = (role,)

    def fake_authenticate(email, password, ip=None, allowed_roles=None):
        assert allowed_roles == expected_roles
        return {
            "id": 30,
            "email": email,
            "full_name": f"Test {role.title()}",
            "role": role,
        }

    monkeypatch.setattr(auth, "authenticate", fake_authenticate)
    response = client.post(
        endpoint,
        json={"email": f"{role}@example.test", "password": "Secret123"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 200
    assert client.get("/api/auth/me").get_json()["data"]["role"] == role


def test_role_specific_registration_routes(client, monkeypatch):
    from routes import auth

    calls = []
    monkeypatch.setattr(
        auth,
        "register_doctor",
        lambda data, ip=None: calls.append(("doctor", data)) or 31,
    )
    monkeypatch.setattr(
        auth,
        "register_receptionist",
        lambda data, ip=None: calls.append(("receptionist", data)) or 32,
    )
    headers = {"X-Requested-With": "HMS-Frontend"}

    doctor_response = client.post(
        "/api/auth/doctor/register",
        json={"full_name": "Dr. Test", "email": "dr@example.test", "password": "Secret123"},
        headers=headers,
    )
    receptionist_response = client.post(
        "/api/auth/receptionist/register",
        json={"full_name": "Desk Test", "email": "desk@example.test", "password": "Secret123"},
        headers=headers,
    )

    assert doctor_response.status_code == 201
    assert receptionist_response.status_code == 201
    assert [item[0] for item in calls] == ["doctor", "receptionist"]


def test_admin_registration_requires_admin_session(client, monkeypatch):
    from routes import auth

    monkeypatch.setattr(
        auth,
        "register_admin",
        lambda data, actor_id, ip=None: 13,
    )
    anonymous_response = client.post(
        "/api/auth/admin/register",
        json={"full_name": "New Admin", "email": "admin2@example.test", "password": "Secret123"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )
    assert anonymous_response.status_code == 401

    with client.session_transaction() as session:
        session["user_id"] = 8
        session["role"] = "patient"

    response = client.post(
        "/api/auth/admin/register",
        json={"full_name": "New Admin", "email": "admin2@example.test", "password": "Secret123"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )
    assert response.status_code == 403


def test_admin_registration_creates_account_from_admin_session(client, monkeypatch):
    from routes import auth

    calls = []
    monkeypatch.setattr(
        auth,
        "register_admin",
        lambda data, actor_id, ip=None: calls.append((data, actor_id)) or 13,
    )
    with client.session_transaction() as session:
        session["user_id"] = 8
        session["role"] = "admin"

    response = client.post(
        "/api/auth/admin/register",
        json={"full_name": "New Admin", "email": "admin2@example.test", "password": "Secret123"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )
    assert response.status_code == 201
    assert calls == [(
        {"full_name": "New Admin", "email": "admin2@example.test", "password": "Secret123"},
        8,
    )]


def test_authentication_rejects_accounts_from_wrong_portal(monkeypatch):
    from services import auth_service

    monkeypatch.setattr(
        auth_service,
        "query_one",
        lambda query, params: {
            "id": 9,
            "email": "admin@example.test",
            "password_hash": "hash",
            "full_name": "Test Admin",
            "role": "admin",
            "is_active": 1,
        },
    )
    monkeypatch.setattr(auth_service, "verify_password", lambda hashed, password: True)
    monkeypatch.setattr(auth_service, "audit", lambda *args, **kwargs: None)

    with pytest.raises(auth_service.ServiceError) as error:
        auth_service.authenticate(
            "admin@example.test",
            "Secret123",
            allowed_roles=("patient", "doctor", "receptionist"),
        )
    assert error.value.status == 401


def test_admin_registration_creates_admin_user(monkeypatch):
    from services import auth_service

    statements = []

    class Cursor:
        lastrowid = 41

        def execute(self, query, params):
            statements.append((query, params))

    @contextmanager
    def fake_transaction():
        yield Cursor()

    monkeypatch.setattr(auth_service, "query_one", lambda query, params: None)
    monkeypatch.setattr(auth_service, "transaction", fake_transaction)
    monkeypatch.setattr(auth_service, "hash_password", lambda password: "hashed-password")
    monkeypatch.setattr(auth_service, "audit", lambda *args, **kwargs: None)

    user_id = auth_service.register_admin(
        {
            "full_name": "New Admin",
            "email": "ADMIN2@example.test",
            "phone": "",
            "password": "Secret123",
            "role": "patient",
        },
        actor_id=8,
    )

    assert user_id == 41
    query, params = statements[0]
    assert "'admin'" in query
    assert params == ("admin2@example.test", "hashed-password", "New Admin", None)


def test_login_requires_custom_request_header(client):
    response = client.post("/api/auth/login", json={"email": "x", "password": "x"})
    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_private_endpoint_requires_login(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401