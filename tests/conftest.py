import os
import shutil
import tempfile
from pathlib import Path

# Make sure nothing imported during collection can resolve config.DB_PATH to the real DB.
os.environ["SCREENER_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="screener-tests-")) / "never-used.db")

import pytest

from core import runtime
from db import DatabaseService
from tools.seed_demo import seed


@pytest.fixture
def db(tmp_path):
    """A fresh migrated DB on tmp_path, also installed as the shared DB the service layer uses."""
    service = DatabaseService(tmp_path / "test.db")
    service.initialize()
    runtime.set_db(service)
    yield service
    runtime.set_db(None)


@pytest.fixture(scope="session")
def _seed_template(tmp_path_factory):
    """Seed once per session; each test gets a file copy (opening connections is slow on Windows)."""
    path = tmp_path_factory.mktemp("seed") / "template.db"
    service = DatabaseService(path)
    service.initialize()
    seed(service)
    return path


@pytest.fixture
def seeded_db(tmp_path, _seed_template):
    path = tmp_path / "seeded.db"
    shutil.copy(_seed_template, path)
    service = DatabaseService(path)
    runtime.set_db(service)
    yield service
    runtime.set_db(None)


@pytest.fixture
def client(seeded_db):
    """A Flask test client that sends the X-Screener header on every request, as the dashboard does."""
    import dashboard
    c = dashboard.app.test_client()
    c.environ_base["HTTP_X_SCREENER"] = "1"
    return c


@pytest.fixture
def bare_client(seeded_db):
    """A Flask test client that does not send the header, like a cross-site form post."""
    import dashboard
    return dashboard.app.test_client()
