from datetime import date, timedelta


def test_pharmacy_returns_every_medicine_with_current_stock(monkeypatch):
    from services import operations_service

    class Cursor(list):
        def sort(self, key, direction):
            super().sort(key=lambda row: row.get(key), reverse=direction < 0)
            return self

    class Collection:
        def __init__(self, rows):
            self.rows = rows

        def find(self, query=None):
            query = query or {}
            return Cursor([
                row.copy() for row in self.rows
                if all(row.get(key) == value for key, value in query.items())
            ])

    class Database:
        medicines = Collection([
            {"id": 1, "name": "Medicine B", "category": "B", "unit_price": "10.00"},
            {"id": 2, "name": "Medicine A", "category": "A", "unit_price": "5.00"},
        ])
        medicine_inventory = Collection([
            {"medicine_id": 1, "quantity": 4, "expiry_date": (date.today() + timedelta(days=10)).isoformat()},
            {"medicine_id": 1, "quantity": 6, "expiry_date": (date.today() - timedelta(days=1)).isoformat()},
            {"medicine_id": 2, "quantity": 0, "expiry_date": (date.today() + timedelta(days=3)).isoformat()},
        ])

    monkeypatch.setattr(operations_service, "get_db", lambda: Database())

    medicines = operations_service.list_pharmacy()

    assert [medicine["name"] for medicine in medicines] == ["Medicine A", "Medicine B"]
    assert medicines[0]["stock"] == 0
    assert medicines[0]["next_expiry"] is None
    assert medicines[1]["stock"] == 4
    assert medicines[1]["next_expiry"] == (date.today() + timedelta(days=10)).isoformat()
