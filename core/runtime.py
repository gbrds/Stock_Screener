"""The one DatabaseService the service layer, scan control and Flask routes share.

DatabaseService opens a fresh connection per call, so sharing one instance is safe.
Tests call set_db() with a temp-path instance; production builds it lazily from config.DB_PATH.
"""

import config
from db import DatabaseService

_db: DatabaseService | None = None


def get_db() -> DatabaseService:
    global _db
    if _db is None:
        _db = DatabaseService(config.DB_PATH)
    return _db


def set_db(db: DatabaseService | None) -> None:
    global _db
    _db = db
