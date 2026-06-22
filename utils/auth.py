"""
Authentication — thin wrapper that delegates to the SQLite layer (db.py).
Kept for backward-compatibility with existing import in app.py.
"""
from utils.db import login, register  # noqa: F401 — re-exported
