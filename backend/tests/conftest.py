import os
import secrets
from pathlib import Path

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect

from app import create_app
from app.extensions import db

MIGRATIONS = str(Path(__file__).resolve().parent.parent / "migrations")


@pytest.fixture
def app(tmp_path):
    # Never uses DATABASE_URL: tests get a throwaway database.
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": url,
                      "JWT_SECRET_KEY": secrets.token_hex(32)})
    with app.app_context():
        if inspect(db.engine).get_table_names() not in ([], ["alembic_version"]):
            pytest.fail("TEST_DATABASE_URL must point to an empty database")
        upgrade(directory=MIGRATIONS)
        yield app
        db.session.rollback()
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()
        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="base")
        db.engine.dispose()
