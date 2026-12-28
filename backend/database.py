from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
import re

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import Config


_client = None
_db = None


def _serialize(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, timedelta):
        total = int(value.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"
    return value


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(Config.MONGODB_URI, serverSelectionTimeoutMS=5000)
        _db = _client[Config.DB_NAME]
    return _db


def get_connection():
    return get_db()


def _next_id(collection):
    db = get_db()
    row = db.counters.find_one_and_update(
        {"_id": collection},
        {"$inc": {"value": 1}},
        upsert=True,
        return_document=True,
    )
    return int(row["value"])


def _quote(value):
    if value is None:
        return "NULL"
    if isinstance(value, (date, datetime)):
        return "'" + value.isoformat() + "'"
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def _normalize_sql(sql, params):
    sql = re.sub(r"\s+", " ", sql.strip())
    values = list(params or ())
    for value in values:
        sql = sql.replace("%s", _quote(_serialize(value)), 1)
    sql = re.sub(r"\bNOW\(\)", "'" + datetime.now().isoformat(sep=" ") + "'", sql, flags=re.I)
    sql = re.sub(r"\bCURDATE\(\)", "'" + date.today().isoformat() + "'", sql, flags=re.I)
    sql = re.sub(r"\bCOALESCE\(([^,]+),\s*([^)]+)\)", r"\1", sql, flags=re.I)
    return sql


def _resolve(row, field):
    field = field.strip().strip("`")
    aliases = row.get("_aliases", {})
    if "." in field:
        alias, key = field.split(".", 1)
        source = aliases.get(alias, {})
        if key in source:
            return source[key]
    if field in row:
        return row[field]
    return None


def _table_aliases(sql):
    found = []
    main = re.search(r"\bFROM\s+([a-zA-Z_][\w]*)\s+(?:AS\s+)?([a-zA-Z_][\w]*)", sql, re.I)
    if main:
        found.append((main.group(1), main.group(2)))
    for match in re.finditer(r"\bJOIN\s+([a-zA-Z_][\w]*)\s+(?:AS\s+)?([a-zA-Z_][\w]*)", sql, re.I):
        found.append((match.group(1), match.group(2)))
    if not found:
        main = re.search(r"\bFROM\s+([a-zA-Z_][\w]*)", sql, re.I)
        if main:
            found.append((main.group(1), main.group(1)))
    return found


def _match_join(row, join_alias, table, on_clause):
    aliases = row["_aliases"]
    for left, right in re.findall(r"([a-zA-Z_]\w*\.[a-zA-Z_]\w*)\s*=\s*([a-zA-Z_]\w*\.[a-zA-Z_]\w*)", on_clause):
        lv = _resolve(row, left)
        rv = _resolve(row, right)
        if lv is not None and rv is not None and lv == rv:
            continue
    match = re.search(r"([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\s*=\s*([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)", on_clause)
    if not match:
        return None
    a_alias, a_field, b_alias, b_field = match.groups()
    if a_alias == join_alias:
        local_alias, local_field, foreign_alias, foreign_field = b_alias, b_field, join_alias, a_field
    else:
        local_alias, local_field, foreign_alias, foreign_field = a_alias, a_field, join_alias, b_field
    local_value = _resolve(row, f"{local_alias}.{local_field}")
    if local_value is None:
        return None
    candidates = list(get_db()[table].find({foreign_field: local_value}))
    return candidates[0] if candidates else None


def _literal(text):
    text = text.strip()
    if text.upper() == "NULL":
        return None
    if text.startswith("'") and text.endswith("'"):
        return text[1:-1].replace("''", "'")
    if re.match(r"^-?\d+$", text):
        return int(text)
    if re.match(r"^-?\d+\.\d+$", text):
        return float(text)
    return text


def _where_match(row, where):
    if not where:
        return True
    where = re.sub(r"\s+FOR\s+UPDATE\s*$", "", where, flags=re.I)
    if re.search(r"\b1\s*=\s*1\b", where, re.I):
        return True
    clauses = re.split(r"\s+AND\s+", where, flags=re.I)
    for clause in clauses:
        clause = clause.strip().rstrip(";")
        if not clause or clause.upper() == "FOR UPDATE":
            continue
        null_match = re.match(r"(.+?)\s+IS\s+(NOT\s+)?NULL$", clause, re.I)
        if null_match:
            value = _resolve(row, null_match.group(1))
            is_null = value is None
            if (null_match.group(2) is not None) == is_null:
                return False
            continue
        in_match = re.match(r"(.+?)\s+IN\s*\((.*)\)$", clause, re.I)
        if in_match:
            field = in_match.group(1)
            values = [_literal(v) for v in re.split(r",", in_match.group(2))]
            if _resolve(row, field) not in values:
                return False
            continue
        like_match = re.match(r"(.+?)\s+LIKE\s+(.+)$", clause, re.I)
        if like_match:
            value = str(_resolve(row, like_match.group(1)) or "")
            needle = str(_literal(like_match.group(2))).strip("%").lower()
            if needle not in value.lower():
                return False
            continue
        comp_match = re.match(r"(.+?)\s*(>=|<=|<>|!=|=|>|<)\s*(.+)$", clause)
        if comp_match:
            field, op, value_text = comp_match.groups()
            actual = _resolve(row, field)
            expected = _literal(value_text)
            if op == "=" and actual != expected:
                return False
            if op in ("<>", "!=") and actual == expected:
                return False
            if op == ">" and not (actual is not None and actual > expected):
                return False
            if op == "<" and not (actual is not None and actual < expected):
                return False
            if op == ">=" and not (actual is not None and actual >= expected):
                return False
            if op == "<=" and not (actual is not None and actual <= expected):
                return False
            continue
        if re.match(r"^SELECT\b", clause, re.I):
            continue
    return True


def _strip_alias(field):
    field = field.strip()
    field = re.sub(r"^(?:[\w]+\.)", "", field)
    return field.strip("`")


def _aggregate_value(expression, rows):
    expression = expression.strip()
    count_match = re.match(r"COUNT\(\*\)", expression, re.I)
    if count_match:
        return len(rows)
    group_concat_match = re.match(r"GROUP_CONCAT\((.*)\s+SEPARATOR\s+'; '\)", expression, re.I)
    if group_concat_match:
        concat_expression = group_concat_match.group(1)
        values = []
        for row in rows:
            parts = re.findall(r"(?:CONCAT\()\s*([^)]*)", concat_expression)
            if parts:
                text = ""
                for field_expr in parts:
                    for field in re.split(r",\s*", field_expr):
                        if field.startswith("'") and field.endswith("'"):
                            text += field[1:-1]
                        else:
                            value = _resolve(row, field)
                            text += "" if value is None else str(value)
                values.append(text)
        return "; ".join(dict.fromkeys(values))
    count_distinct = re.match(r"COUNT\(DISTINCT\s+(.+)\)", expression, re.I)
    if count_distinct:
        field = count_distinct.group(1)
        return len({_resolve(row, field) for row in rows if _resolve(row, field) is not None})
    sum_match = re.match(r"SUM\((.+)\)", expression, re.I)
    if sum_match:
        field = sum_match.group(1)
        total = 0
        for row in rows:
            value = _resolve(row, field)
            if isinstance(value, str):
                try:
                    value = float(value)
                except ValueError:
                    continue
            if isinstance(value, (int, float)):
                total += value
        return total
    max_match = re.match(r"(?:COALESCE\()?MAX\((.+)\)?", expression, re.I)
    if max_match:
        values = [_resolve(row, max_match.group(1)) for row in rows]
        values = [v for v in values if v is not None]
        return max(values) if values else 0
    return None


def _parse_projection(expression):
    expression = expression.strip()
    alias_match = re.match(r"(.+?)\s+AS\s+([a-zA-Z_][\w]*)$", expression, re.I)
    if alias_match:
        return alias_match.group(1).strip(), alias_match.group(2)
    return expression, _strip_alias(expression)


def _split_projection_parts(projection):
    parts = []
    start = 0
    depth = 0
    quote = None
    for index, char in enumerate(projection):
        if quote:
            if char == quote and (index == 0 or projection[index - 1] != "\\"):
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(depth - 1, 0)
        elif char == "," and depth == 0:
            parts.append(projection[start:index].strip())
            start = index + 1
    parts.append(projection[start:].strip())
    return [part for part in parts if part]


def _find_outer_from(sql):
    depth = 0
    quote = None
    for index in range(len(sql)):
        char = sql[index]
        if quote:
            if char == quote and (index == 0 or sql[index - 1] != "\\"):
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(depth - 1, 0)
        elif depth == 0 and sql[index:index + 5].upper() == " FROM":
            return index + 1
    return -1


def _select_projection(sql):
    select_match = re.match(r"SELECT\s+", sql, re.I)
    if not select_match:
        return None
    from_index = _find_outer_from(sql)
    if from_index < 0:
        return None
    return sql[select_match.end():from_index].strip()


def _find_outer_keyword(sql, keyword):
    depth = 0
    quote = None
    upper = sql.upper()
    for index, char in enumerate(sql):
        if quote:
            if char == quote and (index == 0 or sql[index - 1] != "\\"):
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(depth - 1, 0)
        elif depth == 0:
            segment = upper[index:index + len(keyword) + 2]
            if re.match(r"^\s+" + re.escape(keyword) + r"\b", segment, re.I):
                return index
    return -1


def _apply_projection(sql, rows):
    projection = _select_projection(sql)
    if projection is None:
        return rows
    if projection.strip() == "*":
        return rows
    parts = _split_projection_parts(projection)
    result = []
    for row in rows:
        output = {}
        for part in parts:
            expr, alias = _parse_projection(part)
            if re.search(r"\b(?:COUNT|SUM|MAX|GROUP_CONCAT)\s*\(", expr, re.I):
                value = row[alias] if alias in row else _aggregate_value(expr, rows)
            elif expr.startswith("(SELECT"):
                value = None
                # Common bill subqueries are handled with linked collections.
                row_aliases = row.get("_aliases", {})
                bill_alias = row_aliases.get("b") or row_aliases.get("pay") or row
                bill_id = bill_alias.get("id")
                if "payments" in expr and bill_id is not None:
                    payments = list(get_db()["payments"].find({"bill_id": bill_id, "status": "Success"}))
                    if "SUM" in expr.upper():
                        value = sum(float(p.get("amount", 0) or 0) for p in payments)
                    elif "GROUP_CONCAT" in expr.upper():
                        modes = list(dict.fromkeys(p.get("payment_method") for p in payments if p.get("payment_method")))
                        value = ", ".join(modes)
                elif "bill_items" in expr and bill_id is not None:
                    items = list(get_db()["bill_items"].find({"bill_id": bill_id}))
                    value = "; ".join(
                        f"{i.get('description', '')} x{i.get('quantity', 0)}"
                        for i in items
                    )
                elif "prescriptions" in expr:
                    record_alias = row_aliases.get("m") or row
                    record_id = record_alias.get("id")
                    if record_id is not None:
                        names = []
                        for prescription in get_db()["prescriptions"].find(
                            {"medical_record_id": record_id}
                        ):
                            for item in get_db()["prescription_medicines"].find(
                                {"prescription_id": prescription.get("id")}
                            ):
                                medicine = get_db()["medicines"].find_one(
                                    {"id": item.get("medicine_id")}
                                ) or {}
                                if medicine.get("name"):
                                    names.append(
                                        f"{medicine['name']} ({item.get('dosage', '')}, "
                                        f"{item.get('frequency', '')}, "
                                        f"{item.get('duration_days', '')} days)"
                                    )
                        value = "; ".join(dict.fromkeys(names))
            elif expr.lower() in ("date_format(appointment_date, '%y-%m')", "date_format(paid_at, '%y-%m')"):
                source = "appointment_date" if "appointment" in expr else "paid_at"
                raw = _resolve(row, source)
                value = str(raw)[:7] if raw else None
            else:
                value = _resolve(row, expr)
            output[alias] = value
        result.append(output)
    return result


def _select(sql):
    db = get_db()
    from_index = _find_outer_from(sql)
    if from_index < 0:
        return []
    from_match = re.match(
        r"\s*([a-zA-Z_][\w]*)\s*(?:AS\s+)?([a-zA-Z_][\w]*)?",
        sql[from_index + 4:],
        re.I,
    )
    if not from_match:
        return []
    table = from_match.group(1)
    default_alias = from_match.group(2) if from_match.group(2) and from_match.group(2).lower() not in ("where", "join", "left", "order", "group") else table
    rows = []
    for doc in db[table].find({}):
        clean = dict(doc)
        clean.pop("_id", None)
        row = {"_aliases": {default_alias: clean}}
        row.update(clean)

        join_matches = list(re.finditer(
            r"\b(LEFT\s+)?JOIN\s+([a-zA-Z_][\w]*)\s+(?:AS\s+)?([a-zA-Z_][\w]*)\s+ON\s+(.+?)"
            r"(?=\b(?:LEFT\s+)?JOIN\b|\bWHERE\b|\bGROUP\s+BY\b|\bORDER\s+BY\b|\bLIMIT\b|$)",
            sql,
            re.I,
        ))
        for join in join_matches:
            joined_table = join.group(2)
            joined_alias = join.group(3)
            on_clause = join.group(4).strip()
            joined_doc = _match_join(row, joined_alias, joined_table, on_clause)
            if joined_doc is not None:
                joined_clean = dict(joined_doc)
                joined_clean.pop("_id", None)
                row["_aliases"][joined_alias] = joined_clean
            elif join.group(1):
                row["_aliases"][joined_alias] = {}

        where_match = re.search(r"\bWHERE\b(.*?)(?=\bGROUP\s+BY\b|\bORDER\s+BY\b|\bLIMIT\b|$)", sql, re.I)
        if where_match and not _where_match(row, where_match.group(1)):
            continue
        rows.append(row)

    group_match = re.search(r"\bGROUP\s+BY\s+(.+?) (?=\bORDER\s+BY\b|\bLIMIT\b|$)", sql, re.I)
    if group_match:
        group_field = group_match.group(1).strip()
        grouped = {}
        for row in rows:
            key = _resolve(row, group_field)
            grouped.setdefault(key, []).append(row)
        rows = []
        projection_text = _select_projection(sql)
        for key, members in grouped.items():
            out = {"_aliases": {}}
            for member in members:
                out["_aliases"].update(member["_aliases"])
            projection = projection_text or ""
            for part in _split_projection_parts(projection):
                expr, alias = _parse_projection(part)
                if re.search(r"\b(?:COUNT|SUM|MAX|GROUP_CONCAT)\s*\(", expr, re.I):
                    out[alias] = _aggregate_value(expr, members)
                elif "." not in expr:
                    out[alias] = key
            rows.append(out)
    elif not rows:
        projection = _select_projection(sql) or ""
        empty_aggregate = {}
        for part in _split_projection_parts(projection):
            expr, alias = _parse_projection(part)
            if re.search(r"\b(?:COUNT|SUM|MAX|GROUP_CONCAT)\s*\(", expr, re.I):
                if "GROUP_CONCAT" in expr.upper():
                    empty_aggregate[alias] = ""
                else:
                    empty_aggregate[alias] = _aggregate_value(expr, [])
        if empty_aggregate:
            rows = [empty_aggregate]

    order_match = re.search(r"\bORDER\s+BY\s+(.+?) (?=\bLIMIT\b|$)", sql, re.I)
    if not order_match:
        order_match = re.search(r"\bORDER\s+BY\s+(.+)$", sql, re.I)
    if order_match:
        for order_clause in reversed([x.strip() for x in order_match.group(1).split(",")]):
            desc = bool(re.search(r"\bDESC$", order_clause, re.I))
            field = re.sub(r"\s+(ASC|DESC)$", "", order_clause, flags=re.I).strip()
            field = field.strip("`")
            rows.sort(key=lambda r: (_resolve(r, field) if _resolve(r, field) is not None else ""), reverse=desc)

    limit_match = re.search(r"\bLIMIT\s+(\d+)(?:\s+OFFSET\s+(\d+))?", sql, re.I)
    if limit_match:
        limit = int(limit_match.group(1))
        offset = int(limit_match.group(2) or 0)
        rows = rows[offset:offset + limit]

    projected = _apply_projection(sql, rows)
    return projected


def _update(sql):
    db = get_db()
    match = re.match(r"UPDATE\s+([a-zA-Z_][\w]*)\s+SET\s+(.*?)(?:\s+WHERE\s+(.*))?$", sql, re.I)
    if not match:
        raise ValueError("Unsupported Mongo SQL UPDATE")
    table, set_clause, where = match.groups()
    collection = db[table]
    where_match = re.search(r"(.+?)\s*=\s*(.+)", where or "", re.I)
    targets = list(collection.find({}))
    if where_match:
        field = where_match.group(1).strip()
        expected = _literal(where_match.group(2).strip())
        targets = [doc for doc in targets if doc.get(field) == expected]
    for doc in targets:
        updates = {}
        for assignment in set_clause.split(","):
            left, right = assignment.split("=", 1)
            field = left.strip()
            right = right.strip()
            if field == "completed_at" and re.match(r"CASE\s+WHEN\s+'Completed'", right, re.I):
                updates[field] = datetime.now().isoformat(sep=" ")
            elif re.match(r"^.*\bquantity\s*\-\s*\d+", right, re.I):
                decrement = int(re.search(r"-\s*(\d+)", right).group(1))
                updates[field] = int(doc.get(field, 0)) - decrement
            elif right.upper() == "NULL":
                updates[field] = None
            else:
                updates[field] = _literal(right)
        if updates:
            collection.update_one({"_id": doc["_id"]}, {"$set": updates})
    return len(targets)


class MongoCursor:
    def __init__(self):
        self.lastrowid = None
        self._rows = []

    def execute(self, sql, params=None):
        sql = _normalize_sql(sql, params)
        if re.match(r"\s*SELECT\b", sql, re.I):
            self._rows = _select(sql)
            return self
        if re.match(r"\s*INSERT\s+(?:IGNORE\s+)?INTO\b", sql, re.I):
            self.lastrowid = self._insert(sql)
            return self
        if re.match(r"\s*UPDATE\b", sql, re.I):
            _update(sql)
            return self
        if re.match(r"\s*DELETE\s+FROM\b", sql, re.I):
            match = re.match(r"DELETE\s+FROM\s+([a-zA-Z_][\w]*)(?:\s+WHERE\s+(.*))?$", sql, re.I)
            if match:
                table, where = match.groups()
                get_db()[table].delete_many({})
            return self
        raise ValueError("Unsupported Mongo SQL statement")

    def _insert(self, sql):
        db = get_db()
        ignore = bool(re.search(r"\bINSERT\s+IGNORE\s+INTO\b", sql, re.I))
        match = re.match(
            r"INSERT\s+(?:IGNORE\s+)?INTO\s+([a-zA-Z_][\w]*)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)",
            sql,
            re.I,
        )
        if not match:
            raise ValueError("Unsupported Mongo SQL INSERT")
        table, columns, values = match.groups()
        cols = [c.strip() for c in columns.split(",")]
        vals = [v.strip() for v in re.split(r",(?=(?:[^']|'[^']*')*$)", values)]
        doc = {}
        for col, val in zip(cols, vals):
            doc[col] = _literal(val)
        defaults = {
            "appointments": {"status": "Pending", "is_active": True},
            "patients": {"is_active": True},
            "doctors": {"is_available": True},
            "payments": {"status": "Success"},
            "bills": {"status": "Unpaid"},
            "lab_reports": {"status": "Requested"},
            "patient_checkups": {"status": "Waiting"},
            "emergency_cases": {"status": "Open"},
            "users": {"is_active": True},
        }
        for key, value in defaults.get(table, {}).items():
            doc.setdefault(key, value)
        doc["created_at"] = doc.get("created_at", datetime.now().isoformat(sep=" "))
        doc["updated_at"] = datetime.now().isoformat(sep=" ")
        doc["id"] = _next_id(table)
        collection = db[table]
        if ignore:
            unique_fields = [c for c in ("name", "test_name", "batch_number", "email", "medicine_id") if c in doc]
            query = {c: doc[c] for c in unique_fields}
            if query and collection.find_one(query):
                existing = collection.find_one(query)
                return int(existing["id"])
        if "ON DUPLICATE KEY UPDATE" in sql.upper():
            batch = doc.get("batch_number")
            medicine_id = doc.get("medicine_id")
            existing = collection.find_one({"medicine_id": medicine_id, "batch_number": batch})
            if existing:
                collection.update_one(
                    {"_id": existing["_id"]},
                    {"$inc": {"quantity": int(doc.get("quantity", 0))},
                     "$set": {"expiry_date": doc.get("expiry_date")}},
                )
                return int(existing["id"])
        collection.insert_one(doc)
        return int(doc["id"])

    def executemany(self, sql, params_list):
        last_id = None
        for params in params_list:
            last_id = self.execute(sql, params)
            last_id = self.lastrowid
        return last_id

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def close(self):
        pass


@contextmanager
def transaction():
    cursor = MongoCursor()
    try:
        yield cursor
    except Exception:
        raise
    finally:
        cursor.close()


def query_all(sql, params=None):
    with transaction() as cursor:
        cursor.execute(sql, params or ())
        return cursor.fetchall()


def query_one(sql, params=None):
    with transaction() as cursor:
        cursor.execute(sql, params or ())
        return cursor.fetchone()


def execute(sql, params=None):
    with transaction() as cursor:
        cursor.execute(sql, params or ())
        return cursor.lastrowid


def check_connection():
    try:
        get_db().command("ping")
        return True
    except PyMongoError:
        return False
