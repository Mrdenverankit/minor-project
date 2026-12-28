def test_doctor_patient_search_suggests_only_assigned_matching_patients(monkeypatch):
    import re

    from services import patient_service

    def matches(document, query):
        if "$and" in query:
            return all(matches(document, item) for item in query["$and"])
        if "$or" in query:
            return any(matches(document, item) for item in query["$or"])
        for key, expected in query.items():
            value = document.get(key)
            if isinstance(expected, dict) and "$in" in expected:
                if value not in expected["$in"]:
                    return False
            elif isinstance(expected, dict) and "$regex" in expected:
                if not re.search(expected["$regex"], str(value or ""), re.I):
                    return False
            elif value != expected:
                return False
        return True

    class Cursor(list):
        def sort(self, key, direction):
            super().sort(key=lambda row: row.get(key), reverse=direction < 0)
            return self

        def skip(self, count):
            del self[:count]
            return self

        def limit(self, count):
            del self[count:]
            return self

    class Collection:
        def __init__(self, rows):
            self.rows = rows

        def find(self, query=None, projection=None):
            return Cursor([row.copy() for row in self.rows if matches(row, query or {})])

    class Database:
        appointments = Collection([
            {"doctor_id": 8, "patient_id": 2},
            {"doctor_id": 9, "patient_id": 3},
        ])
        patient_checkups = Collection([{"doctor_id": 8, "patient_id": 4}])
        prescriptions = Collection([{"doctor_id": 9, "patient_id": 5}])
        patients = Collection([
            {"id": 2, "is_active": 1, "full_name": "Asha Patient", "patient_code": "PAT-2"},
            {"id": 3, "is_active": 1, "full_name": "Asha Other", "patient_code": "PAT-3"},
            {"id": 4, "is_active": 1, "full_name": "Ravi Patient", "patient_code": "PAT-4"},
        ])

    monkeypatch.setattr(patient_service, "query_one", lambda sql, params=(): {"id": 8})
    monkeypatch.setattr(patient_service, "get_db", lambda: Database())

    results = patient_service.list_patients_for_doctor(12, "Asha")

    assert [row["id"] for row in results] == [2]
    assert results[0]["full_name"] == "Asha Patient"


def test_patient_list_requires_clinical_role(client):
    with client.session_transaction() as session:
        session["user_id"] = 3
        session["role"] = "patient"

    response = client.get("/api/patients")
    assert response.status_code == 403


def test_patient_cannot_read_another_patient_record(client, monkeypatch):
    from routes import patients

    monkeypatch.setattr(patients.ps, "get_patient_id_for_user", lambda user_id: 21)
    with client.session_transaction() as session:
        session["user_id"] = 3
        session["role"] = "patient"

    response = client.get("/api/patients/22")
    assert response.status_code == 403
    assert response.get_json()["success"] is False


def test_staff_patient_list_returns_service_data(client, monkeypatch):
    from routes import patients

    monkeypatch.setattr(patients.ps, "list_patients", lambda query, page: [{"id": 2}])
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["role"] = "admin"

    response = client.get("/api/patients?q=Sam")
    assert response.status_code == 200
    assert response.get_json()["data"] == [{"id": 2}]


def test_doctor_patient_list_is_scoped_to_assigned_patients(client, monkeypatch):
    from routes import patients

    calls = []
    monkeypatch.setattr(
        patients.ps,
        "list_patients_for_doctor",
        lambda user_id, query, page: calls.append((user_id, query, page)) or [{"id": 8}],
    )
    with client.session_transaction() as session:
        session["user_id"] = 4
        session["role"] = "doctor"

    response = client.get("/api/patients?q=Ravi")

    assert response.status_code == 200
    assert calls == [(4, "Ravi", 1)]
    assert response.get_json()["data"] == [{"id": 8}]


def test_admin_patient_list_supports_status_filter(client, monkeypatch):
    from routes import patients

    calls = []
    monkeypatch.setattr(
        patients.ps,
        "list_patients_for_admin",
        lambda query, page, status: calls.append((query, page, status)) or [{"id": 4}],
    )
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["role"] = "admin"

    response = client.get("/api/patients/admin?q=Sam&status=inactive")
    assert response.status_code == 200
    assert calls == [("Sam", 1, "inactive")]
    assert response.get_json()["data"] == [{"id": 4}]


def test_admin_patient_list_rejects_invalid_status(client):
    with client.session_transaction() as session:
        session["user_id"] = 2
        session["role"] = "admin"

    response = client.get("/api/patients/admin?status=deleted")
    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_non_admin_cannot_use_admin_patient_list(client):
    with client.session_transaction() as session:
        session["user_id"] = 3
        session["role"] = "receptionist"

    response = client.get("/api/patients/admin?status=all")
    assert response.status_code == 403


def test_admin_can_view_archived_patient_details(client, monkeypatch):
    from routes import patients

    calls = []
    monkeypatch.setattr(
        patients.ps,
        "get_patient",
        lambda patient_id, include_inactive=False: calls.append(
            (patient_id, include_inactive)
        ) or {"id": patient_id, "is_active": 0},
    )
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["role"] = "admin"

    response = client.get("/api/patients/22")
    assert response.status_code == 200
    assert calls == [(22, True)]


def test_admin_can_restore_patient(client, monkeypatch):
    from routes import patients

    calls = []
    monkeypatch.setattr(
        patients.ps,
        "restore_patient",
        lambda patient_id, actor_id: calls.append((patient_id, actor_id)),
    )
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["role"] = "admin"

    response = client.post(
        "/api/patients/22/restore",
        headers={"X-Requested-With": "HMS-Frontend"},
    )
    assert response.status_code == 200
    assert calls == [(22, 1)]
    assert response.get_json()["data"]["message"] == "Patient restored to active records."


def test_non_admin_cannot_restore_patient(client):
    with client.session_transaction() as session:
        session["user_id"] = 3
        session["role"] = "doctor"

    response = client.post(
        "/api/patients/22/restore",
        headers={"X-Requested-With": "HMS-Frontend"},
    )
    assert response.status_code == 403