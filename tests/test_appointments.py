def test_patient_can_book_appointment(client, monkeypatch):
    from routes import operations

    called = {}

    def create(data, role, user_id, ip):
        called.update(data=data, role=role, user_id=user_id, ip=ip)
        return 17

    monkeypatch.setattr(operations.ops, "create_appointment", create)
    with client.session_transaction() as session:
        session["user_id"] = 9
        session["role"] = "patient"

    response = client.post(
        "/api/appointments",
        json={"doctor_id": 3, "appointment_date": "2027-01-15", "appointment_time": "10:30"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 201
    assert response.get_json()["data"]["id"] == 17
    assert called["role"] == "patient"
    assert called["user_id"] == 9


def test_doctor_cannot_create_appointment(client):
    with client.session_transaction() as session:
        session["user_id"] = 4
        session["role"] = "doctor"

    response = client.post(
        "/api/appointments",
        json={},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 403


def test_past_appointment_date_is_rejected():
    from datetime import date, timedelta
    from services import operations_service
    from services.auth_service import ServiceError

    try:
        operations_service.create_appointment(
            {
                "doctor_id": 1,
                "appointment_date": (date.today() - timedelta(days=1)).isoformat(),
                "appointment_time": "10:30",
            },
            "patient",
            9,
        )
        assert False, "Past appointment date should be rejected"
    except ServiceError as error:
        assert str(error) == "Appointment date cannot be in the past."


def test_past_appointment_time_is_rejected():
    from datetime import date, datetime, timedelta
    from services import operations_service
    from services.auth_service import ServiceError

    past_time = (datetime.now() - timedelta(minutes=1)).strftime("%H:%M")

    try:
        operations_service.create_appointment(
            {
                "doctor_id": 1,
                "appointment_date": date.today().isoformat(),
                "appointment_time": past_time,
            },
            "patient",
            9,
        )
        assert False, "Past appointment time should be rejected"
    except ServiceError as error:
        assert str(error) == "Appointment time cannot be in the past."


def test_available_slots_accept_mysql_time_timedelta(monkeypatch):
    from datetime import timedelta
    from services import operations_service

    monkeypatch.setattr(
        operations_service,
        "query_one",
        lambda sql, params=(): {"id": 4},
    )

    def query_all(sql, params=()):
        if "FROM doctor_schedules" in sql:
            return [{
                "start_time": timedelta(hours=9),
                "end_time": timedelta(hours=10),
                "slot_minutes": 30,
            }]
        return []

    monkeypatch.setattr(operations_service, "query_all", query_all)

    slots = operations_service.list_available_appointment_slots("4", "2099-01-01")

    assert [slot["value"] for slot in slots] == ["09:00", "09:30"]


def test_time_conversion_supports_mysql_time_values():
    from datetime import time, timedelta
    from services.operations_service import _as_time

    assert _as_time(timedelta(hours=9, minutes=30)) == time(9, 30)