"""One-time migration utility: copy every table from MySQL to MongoDB.

MySQL settings come from MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD,
and MYSQL_DATABASE. MongoDB settings come from MONGODB_URI and DB_NAME.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from pymongo import MongoClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def normalize(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, timedelta):
        total = int(value.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def migrate():
    try:
        import mysql.connector
    except ImportError as error:
        raise RuntimeError(
            "Install mysql-connector-python before running this migration."
        ) from error

    mysql_config = {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "root"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "database": os.environ.get("MYSQL_DATABASE", "healthcare_db"),
    }

    mongo_uri = os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27017")
    mongo_db_name = os.environ.get("DB_NAME", "healthcare_db")

    mysql = mysql.connector.connect(**mysql_config)
    mongo_client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    mongo = mongo_client[mongo_db_name]

    try:
        mysql.command = None
        cursor = mysql.cursor(dictionary=True)
        cursor.execute("SHOW TABLES")
        tables = [next(iter(row.values())) for row in cursor.fetchall()]

        summary = {}
        for table in tables:
            cursor.execute(f"SELECT * FROM `{table}`")
            rows = []
            max_id = 0
            for row in cursor.fetchall():
                normalized = {key: normalize(value) for key, value in row.items()}
                if isinstance(normalized.get("id"), int):
                    max_id = max(max_id, normalized["id"])
                rows.append(normalized)

            mongo[table].drop()
            if rows:
                mongo[table].insert_many(rows)
            if max_id:
                mongo.counters.replace_one(
                    {"_id": table},
                    {"_id": table, "value": max_id},
                    upsert=True,
                )
            summary[table] = len(rows)

        existing_tables = set(mongo.list_collection_names())
        if "counters" in existing_tables:
            known = set(tables)
            mongo.counters.delete_many({"_id": {"$nin": list(known)}})

        cursor.close()
        return summary
    finally:
        mysql.close()
        mongo_client.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        os.environ["MYSQL_PASSWORD"] = sys.argv[1]
    try:
        result = migrate()
    except Exception as error:
        print(f"Migration failed: {error}")
        raise
    print("MongoDB migration complete.")
    for table, count in sorted(result.items()):
        print(f"{table}: {count}")
