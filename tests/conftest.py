import os
import tempfile
from pathlib import Path

# Make sure nothing imported during collection can resolve config.DB_PATH to the real DB.
os.environ["SCREENER_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="screener-tests-")) / "never-used.db")

import pytest

from db import DatabaseService
from tools.seed_demo import seed


@pytest.fixture
def db(tmp_path):
    service = DatabaseService(tmp_path / "test.db")
    service.initialize()
    yield service


@pytest.fixture
def seeded_db(db):
    seed(db)
    return db
