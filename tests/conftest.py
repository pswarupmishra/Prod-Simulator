import os
import tempfile
from datetime import date

import pytest

_test_db_fd, _test_db_path = tempfile.mkstemp(prefix="vizflow-test-", suffix=".db")
os.close(_test_db_fd)
_test_demo_db_fd, _test_demo_db_path = tempfile.mkstemp(prefix="vizflow-demo-test-", suffix=".db")
os.close(_test_demo_db_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db_path}"
os.environ["DEMO_DATABASE_URL"] = f"sqlite:///{_test_demo_db_path}"

from vizflow.cli.seed import seed
from vizflow.db import Base, engine


@pytest.fixture(scope="session", autouse=True)
def clean_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed(days=365, cutoff=date(2026, 12, 12))
    from vizflow.identity import initialize_identity
    initialize_identity()
    yield
    engine.dispose()
    os.unlink(_test_db_path)
    os.unlink(_test_demo_db_path)
