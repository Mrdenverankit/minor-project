import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("SECRET_KEY", "pytest-only-secret-key")

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True, SECRET_KEY="pytest-only-secret-key")
    with app.test_client() as test_client:
        yield test_client
