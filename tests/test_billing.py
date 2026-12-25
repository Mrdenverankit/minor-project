from contextlib import contextmanager
from decimal import Decimal


def _mock_payment_transaction(monkeypatch, *, total, paid, items, batches):
    from services import operations_service

    calls = []

    class Cursor:
        current_sql = ""

        def execute(self, sql, params=()):
            self.current_sql = sql
            calls.append((sql, params))

        def fetchone(self):
            if "FROM bills" in self.current_sql:
                return {
                    "id": 14,
                    "patient_id": 3,
                    "total_amount": Decimal(str(total)),
                    "status": "Unpaid",
                }
            if "SUM(amount)" in self.current_sql:
                return {"paid": Decimal(str(paid))}
            raise AssertionError(f"Unexpected fetchone: {self.current_sql}")

        def fetchall(self):
            if "FROM bill_items" in self.current_sql:
                return items
            if "FROM medicine_inventory" in self.current_sql:
                return batches
            raise AssertionError(f"Unexpected fetchall: {self.current_sql}")

    cursor = Cursor()
    rolled_back = []

    @contextmanager
    def transaction():
        try:
            yield cursor
        except Exception:
            rolled_back.append(True)
            raise

    monkeypatch.setattr(operations_service, "transaction", transaction)
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)
    return calls, rolled_back


def test_receptionist_can_dispense_billed_medicine_from_stock(monkeypatch):
    from services import operations_service

    calls = []

    class Cursor:
        def execute(self, sql, params=()):
            calls.append((sql, params))

        def fetchone(self):
            return {
                "id": 14,
                "medicine_id": 8,
                "description": "Amoxicillin 500 mg",
                "quantity": 3,
                "dispensing_status": "Pending",
            }

        def fetchall(self):
            return [{"id": 22, "quantity": 2}, {"id": 23, "quantity": 4}]

    @contextmanager
    def transaction():
        yield Cursor()

    monkeypatch.setattr(operations_service, "transaction", transaction)
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    operations_service.dispense_bill_item(14, 9)

    assert ("UPDATE medicine_inventory SET quantity = quantity - %s WHERE id = %s", (2, 22)) in calls
    assert ("UPDATE medicine_inventory SET quantity = quantity - %s WHERE id = %s", (1, 23)) in calls
    assert ("UPDATE bill_items SET dispensing_status = 'Dispensed' WHERE id = %s", (14,)) in calls


def test_full_payment_auto_dispenses_medicine_and_deducts_stock(monkeypatch):
    from services import operations_service

    calls, _ = _mock_payment_transaction(
        monkeypatch,
        total="10.00",
        paid="0.00",
        items=[{
            "id": 28,
            "medicine_id": 8,
            "description": "Demo medicine",
            "quantity": 3,
        }],
        batches=[{"id": 22, "quantity": 2}, {"id": 23, "quantity": 4}],
    )

    operations_service.record_payment(
        14, {"amount": "10.00", "payment_method": "Cash"}, "receptionist", 9
    )

    assert ("UPDATE medicine_inventory SET quantity = quantity - %s WHERE id = %s", (2, 22)) in calls
    assert ("UPDATE medicine_inventory SET quantity = quantity - %s WHERE id = %s", (1, 23)) in calls
    assert ("UPDATE bill_items SET dispensing_status = 'Dispensed' WHERE id = %s", (28,)) in calls


def test_partial_payment_does_not_dispense_medicine(monkeypatch):
    from services import operations_service

    calls, _ = _mock_payment_transaction(
        monkeypatch,
        total="10.00",
        paid="0.00",
        items=[{
            "id": 28,
            "medicine_id": 8,
            "description": "Demo medicine",
            "quantity": 3,
        }],
        batches=[{"id": 22, "quantity": 4}],
    )

    operations_service.record_payment(
        14, {"amount": "5.00", "payment_method": "Cash"}, "receptionist", 9
    )

    assert ("UPDATE bills SET status = %s WHERE id = %s", ("Partially Paid", 14)) in calls
    assert not any("FROM bill_items" in sql for sql, _ in calls)
    assert not any("FROM medicine_inventory" in sql for sql, _ in calls)


def test_full_payment_rolls_back_if_stock_is_insufficient(monkeypatch):
    from services import operations_service
    from services.auth_service import ServiceError
    import pytest

    calls, rolled_back = _mock_payment_transaction(
        monkeypatch,
        total="10.00",
        paid="0.00",
        items=[{
            "id": 28,
            "medicine_id": 8,
            "description": "Demo medicine",
            "quantity": 3,
        }],
        batches=[{"id": 22, "quantity": 1}],
    )

    with pytest.raises(ServiceError, match="Insufficient stock"):
        operations_service.record_payment(
            14, {"amount": "10.00", "payment_method": "Cash"}, "receptionist", 9
        )

    assert rolled_back == [True]
    assert not any("UPDATE bill_items SET dispensing_status" in sql for sql, _ in calls)


def test_payment_method_can_be_updated_for_successful_payment(monkeypatch):
    from services import operations_service

    calls = []

    class Cursor:
        def execute(self, sql, params=()):
            calls.append((sql, params))

        def fetchone(self):
            return {"id": 27, "status": "Success", "bill_status": "Partially Paid"}

    @contextmanager
    def transaction():
        yield Cursor()

    monkeypatch.setattr(operations_service, "transaction", transaction)
    monkeypatch.setattr(operations_service, "audit", lambda *args: None)

    operations_service.update_payment_method(27, {"payment_method": "Cash"}, 9)

    assert ("UPDATE payments SET payment_method = %s WHERE id = %s", ("Cash", 27)) in calls


def test_payment_method_cannot_be_updated_after_bill_is_paid(monkeypatch):
    from services import operations_service
    from services.auth_service import ServiceError

    class Cursor:
        def execute(self, sql, params=()):
            pass

        def fetchone(self):
            return {"id": 27, "status": "Success", "bill_status": "Paid"}

    @contextmanager
    def transaction():
        yield Cursor()

    monkeypatch.setattr(operations_service, "transaction", transaction)

    try:
        operations_service.update_payment_method(27, {"payment_method": "Cash"}, 9)
        assert False, "Paid bill payment mode should be locked"
    except ServiceError as error:
        assert str(error) == "Payment mode cannot be changed after the bill is paid."


def test_patient_cannot_record_bill_payment(client):
    with client.session_transaction() as session:
        session["user_id"] = 9
        session["role"] = "patient"

    response = client.post(
        "/api/billing/14/payments",
        json={"amount": "100", "payment_method": "UPI"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 403


def test_receptionist_can_record_bill_payment(client, monkeypatch):
    from routes import operations

    called = {}

    def record(bill_id, data, role, user_id, ip):
        called.update(bill_id=bill_id, data=data, role=role, user_id=user_id)
        return "SIM-TEST"

    monkeypatch.setattr(operations.ops, "record_payment", record)
    with client.session_transaction() as session:
        session["user_id"] = 3
        session["role"] = "receptionist"

    response = client.post(
        "/api/billing/14/payments",
        json={"amount": "100", "payment_method": "UPI"},
        headers={"X-Requested-With": "HMS-Frontend"},
    )

    assert response.status_code == 201
    assert called["role"] == "receptionist"
