from database import query_all
from utils.serializers import json_rows


def list_departments():
    rows = query_all(
        "SELECT id, name, description FROM departments WHERE is_active = 1 ORDER BY name"
    )
    return json_rows(rows)
