from decimal import Decimal

import pytest


def _set_user(client, role, user_id=9):
    with client.session_transaction() as session:
        session["user_id"] = user_id
        session["role"] = role


def test_receptionist_can_create_checkup(client, monkeypatch):
    from routes import operations

    called = {}

    def create(data, role, user_id, ip):
        called.update(data=data, role=role, user_id=user_id, ip=ip)
        return 17

    monkeypatch.setattr(operations.ops, "create_patient_checkup", create)
    _set_user(client, "receptionist")

    response = client.post(
        "/api/checkups",
        json={"patient_id": 3, "doctor_id": 4, "complaint": "Fever"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 201
    assert response.get_json()["data"]["id"] == 17
    assert called["role"] == "receptionist"
    assert called["user_id"] == 9


def test_only_doctors_can_update_checkup_status(client, monkeypatch):
    from routes import operations

    with client.session_transaction() as session:
        session["user_id"] = 4
        session["role"] = "doctor"
    monkeypatch.setattr(operations.ops, "update_patient_checkup", lambda *args: None)

    response = client.patch(
        "/api/checkups/17",
        json={"status": "In Consultation"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 200


@pytest.mark.parametrize("role", ["admin", "patient"])
def test_unapproved_roles_cannot_view_checkup_queue(client, role):
    _set_user(client, role)

    response = client.get("/api/checkups")

    assert response.status_code == 403


def test_receptionist_cannot_update_checkup_status(client):
    _set_user(client, "receptionist")

    response = client.patch(
        "/api/checkups/17",
        json={"status": "Completed"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 403


def test_checkup_requires_both_blood_pressure_values(monkeypatch):
    from services import operations_service
    from services.auth_service import ServiceError

    with pytest.raises(ServiceError, match="both systolic and diastolic"):
        operations_service.create_patient_checkup(
            {
                "patient_id": 3,
                "doctor_id": 4,
                "systolic_bp": 120,
                "complaint": "Fever",
            },
            "receptionist",
            9,
        )


def test_receptionist_checkup_is_saved_for_selected_doctor(monkeypatch):
    from services import operations_service

    saved = {}
    monkeypatch.setattr(operations_service, "query_one", lambda sql, params=(): {"id": 8})
    monkeypatch.setattr(
        operations_service,
        "execute",
        lambda sql, params=(): saved.update(sql=sql, params=params) or 31,
    )
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    checkup_id = operations_service.create_patient_checkup(
        {
            "patient_id": 3,
            "doctor_id": 4,
            "temperature_c": "37.2",
            "systolic_bp": "120",
            "diastolic_bp": "80",
            "pulse_bpm": "72",
            "weight_kg": "61.5",
            "complaint": "Fever",
        },
        "receptionist",
        9,
    )

    assert checkup_id == 31
    assert "INSERT INTO patient_checkups" in saved["sql"]
    assert saved["params"][:4] == (3, 4, 9, None)
    assert saved["params"][4:9] == (Decimal("37.20"), 120, 80, 72, Decimal("61.50"))


def test_receptionist_gets_clear_error_for_mismatched_appointment(monkeypatch):
    from services import operations_service
    from services.auth_service import ServiceError

    def query_one(sql, params=()):
        if "FROM patients" in sql:
            return {"id": 3}
        if "FROM doctors" in sql:
            return {"id": 4}
        if "FROM appointments" in sql:
            return None
        raise AssertionError(f"Unexpected query: {sql}")

    monkeypatch.setattr(operations_service, "query_one", query_one)
    with pytest.raises(ServiceError, match="matching appointment or leave it blank"):
        operations_service.create_patient_checkup(
            {
                "patient_id": 3,
                "doctor_id": 4,
                "appointment_id": 1,
                "complaint": "Fever",
            },
            "receptionist",
            9,
        )


def test_manual_walk_in_cannot_link_existing_appointment(monkeypatch):
    from services import operations_service
    from services.auth_service import ServiceError

    monkeypatch.setattr(
        operations_service,
        "query_one",
        lambda sql, params=(): {"id": 4} if "FROM doctors" in sql else None,
    )
    with pytest.raises(ServiceError, match="manual walk-in patient cannot be linked"):
        operations_service.create_patient_checkup(
            {
                "manual_patient_name": "Amir",
                "manual_patient_phone": "8989565482",
                "doctor_id": 4,
                "appointment_id": 1,
                "complaint": "Fever",
            },
            "receptionist",
            9,
        )


def test_assigned_doctor_can_advance_checkup_status(monkeypatch):
    from services import operations_service

    calls = []
    monkeypatch.setattr(
        operations_service,
        "query_one",
        lambda sql, params=(): {"id": 8} if "FROM doctors" in sql else {"doctor_id": 8, "status": "Waiting"},
    )
    monkeypatch.setattr(operations_service, "execute", lambda sql, params=(): calls.append((sql, params)))
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    operations_service.update_patient_checkup(17, "In Consultation", "doctor", 9)

    assert calls == [
        ("UPDATE patient_checkups SET status = %s WHERE id = %s", ("In Consultation", 17))
    ]


def test_doctor_can_reopen_completed_checkup(monkeypatch):
    from services import operations_service

    calls = []

    def query_one(sql, params=()):
        if "FROM doctors" in sql:
            return {"id": 8}
        return {"doctor_id": 8, "status": "Completed"}

    monkeypatch.setattr(operations_service, "query_one", query_one)
    monkeypatch.setattr(operations_service, "execute", lambda sql, params=(): calls.append((sql, params)))
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    operations_service.update_patient_checkup(17, "In Consultation", "doctor", 9)

    assert calls == [
        ("UPDATE patient_checkups SET status = %s WHERE id = %s", ("In Consultation", 17))
    ]


def test_doctor_can_edit_own_medical_record(monkeypatch):
    from services import operations_service

    calls = []

    def query_one(sql, params=()):
        if "FROM doctors" in sql:
            return {"id": 8}
        return {"id": 21}

    monkeypatch.setattr(operations_service, "query_one", query_one)
    monkeypatch.setattr(operations_service, "execute", lambda sql, params=(): calls.append((sql, params)))
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    operations_service.update_medical_record(
        21,
        {"diagnosis": "Follow-up", "treatment": "Continue care", "notes": "Reviewed"},
        "doctor",
        9,
    )

    assert calls == [(
        """UPDATE medical_records
           SET diagnosis = %s, treatment = %s, notes = %s
           WHERE id = %s AND doctor_id = %s""",
        ("Follow-up", "Continue care", "Reviewed", 21, 8),
    )]


def test_doctor_cannot_update_another_doctors_checkup(monkeypatch):
    from services import operations_service
    from services.auth_service import ServiceError

    monkeypatch.setattr(
        operations_service,
        "query_one",
        lambda sql, params=(): {"id": 8} if "FROM doctors" in sql else {"doctor_id": 7, "status": "Waiting"},
    )

    with pytest.raises(ServiceError, match="assigned to you"):
        operations_service.update_patient_checkup(17, "In Consultation", "doctor", 9)


def test_doctor_prescription_links_to_matching_medical_record(monkeypatch):
    from contextlib import contextmanager
    from services import operations_service

    queries = []
    inserts = []

    def query_one(sql, params=()):
        queries.append((sql, params))
        if "FROM doctors" in sql:
            return {"id": 8}
        if "FROM patients" in sql:
            return {"id": 3}
        if "FROM medical_records" in sql:
            return {"id": 21}
        if "FROM medicines" in sql:
            return {"id": 5, "name": "Demo medicine", "unit_price": Decimal("12.50")}
        if "FROM medicine_inventory" in sql:
            return {"stock": 10}
        raise AssertionError(f"Unexpected query: {sql}")

    class Cursor:
        lastrowid = 41

        def execute(self, sql, params=()):
            inserts.append((sql, params))

        def executemany(self, sql, params):
            inserts.append((sql, params))

    @contextmanager
    def transaction():
        yield Cursor()

    monkeypatch.setattr(operations_service, "query_one", query_one)
    monkeypatch.setattr(operations_service, "transaction", transaction)
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    prescription_id = operations_service.create_prescription(
        {
            "patient_id": 3,
            "medical_record_id": 21,
            "issued_date": "2099-01-01",
            "medicines": [{
                "medicine_id": 5,
                "dosage": "1 tablet",
                "frequency": "Twice daily",
                "duration_days": 5,
                "quantity": 10,
            }],
        },
        "doctor",
        9,
    )

    prescription_insert = inserts[0]
    assert prescription_id == 41
    assert "medical_record_id" in prescription_insert[0]
    assert prescription_insert[1][3] == 21


def test_doctor_checkup_queue_includes_patient_and_linked_prescription_names(monkeypatch):
    from services import operations_service

    class Collection:
        def __init__(self, rows):
            self.rows = rows

        def find(self, query=None):
            query = query or {}
            return [
                row for row in self.rows
                if all(row.get(key) == value for key, value in query.items())
            ]

        def find_one(self, query):
            return next(iter(self.find(query)), None)

    class Database:
        doctors = Collection([{"id": 8, "user_id": 9}])
        patient_checkups = Collection([{
            "id": 17, "patient_id": 3, "doctor_id": 8,
            "complaint": "Fever", "status": "Waiting", "created_at": "2026-12-27",
        }])
        patients = Collection([{"id": 3, "patient_code": "PAT-000003", "full_name": "Test Patient"}])
        users = Collection([{"id": 9, "full_name": "Test Doctor"}])
        medical_records = Collection([{
            "id": 21, "checkup_id": 17, "diagnosis": "Flu",
            "treatment": "Rest", "notes": "Follow up",
        }])
        prescriptions = Collection([{"id": 31, "medical_record_id": 21}])
        prescription_medicines = Collection([{
            "prescription_id": 31, "medicine_id": 5, "dosage": "1 tablet",
            "frequency": "Daily", "duration_days": 5,
        }])
        medicines = Collection([{"id": 5, "name": "Medicine A"}])

    monkeypatch.setattr(operations_service, "get_db", lambda: Database())
    monkeypatch.setattr(operations_service, "query_one", lambda sql, params=(): {"id": 8})
    row = operations_service.list_patient_checkups("doctor", 9)[0]

    assert row["patient_name"] == "Test Patient"
    assert row["doctor_name"] == "Test Doctor"
    assert row["complaint"] == "Fever"
    assert row["medical_record_id"] == 21
    assert row["diagnosis"] == "Flu"
    assert row["prescribed_medicines"] == "Medicine A (1 tablet, Daily, 5 days)"


@pytest.mark.parametrize(
    ("role", "user_id", "profile_id", "filter_sql"),
    [
        ("doctor", 9, 8, "WHERE m.doctor_id = %s"),
        ("patient", 10, 3, "WHERE m.patient_id = %s"),
    ],
)
def test_medical_records_include_prescriptions_for_doctor_and_patient(
    monkeypatch, role, user_id, profile_id, filter_sql
):
    from services import operations_service

    captured = {}
    monkeypatch.setattr(
        operations_service,
        "query_one",
        lambda sql, params=(): {"id": profile_id},
    )
    monkeypatch.setattr(
        operations_service,
        "query_all",
        lambda sql, params=(): captured.update(sql=sql, params=params) or [],
    )

    assert operations_service.list_medical_records(role, user_id) == []
    assert "AS prescribed_medicines" in captured["sql"]
    assert "rx.medical_record_id = m.id" in captured["sql"]
    assert filter_sql in captured["sql"]
    assert captured["params"] == (profile_id,)
