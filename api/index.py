import os
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import config  # noqa: E402

if os.environ.get("VERCEL"):
    config.Config.UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "/tmp/uploads")

from app import app  # noqa: E402,F401
