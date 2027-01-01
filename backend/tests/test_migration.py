"""Upgrading a populated database from the previous head must lose nothing."""
import os
import secrets

import pytest
from alembic import op
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from conftest import MIGRATIONS
from scripts import safe_upgrade

OLD, NEW = safe_upgrade.BEFORE, safe_upgrade.TARGET
TABLES = ["users", "hospitals", "teacher_profiles", "child_profiles", "revoked_sessions"]
PASSWORD = "test-only-password"


@pytest.fixture
def old_app(tmp_path):
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'old.db'}"
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": url,
                      "JWT_SECRET_KEY": secrets.token_hex(32)})
    with app.app_context():
        if inspect(db.engine).get_table_names() not in ([], ["alembic_version"]):
            pytest.fail("TEST_DATABASE_URL must point to an empty database")
        upgrade(directory=MIGRATIONS, revision=OLD)
        seed()
        yield app
        db.session.rollback()
        for table in reversed(TABLES):
            db.session.execute(text(f"DELETE FROM {table}"))
        db.session.commit()
        db.session.remove()
        downgrade(directory=MIGRATIONS, revision="base")
        db.engine.dispose()


def seed():
    """Rows written with the old schema (no username column)."""
    hashed = generate_password_hash(PASSWORD)
    for user_id, role in enumerate(["ADMIN", "ADMIN", "HOSPITAL", "TEACHER", "CHILD", "CHILD"], 1):
        db.session.execute(text(
            "INSERT INTO users (id, full_name, email, password_hash, role, is_active) "
            "VALUES (:id, 'Test', :email, :hash, :role, :active)"),
            {"id": user_id, "email": f"u{user_id}@example.test", "hash": hashed,
             "role": role, "active": user_id != 6})
    for statement in [
        "INSERT INTO hospitals (id, user_id, role, institution_name) VALUES (1, 3, 'HOSPITAL', 'H')",
        "INSERT INTO teacher_profiles (id, user_id, role) VALUES (1, 4, 'TEACHER')",
        "INSERT INTO child_profiles (id, user_id, role, hospital_id, school_grade) "
        "VALUES (1, 5, 'CHILD', 1, 2), (2, 6, 'CHILD', 1, 4)",
        "INSERT INTO revoked_sessions (session_id, user_id, expires_at) "
        "VALUES ('s1', 1, '2030-01-01 00:00:00'), ('s2', 5, '2030-01-01 00:00:00')",
    ]:
        db.session.execute(text(statement))
    db.session.commit()


def rows():
    keys = {"revoked_sessions": "session_id"}
    result = {t: [dict(r) for r in db.session.execute(
        text(f"SELECT * FROM {t} ORDER BY {keys.get(t, 'id')}")).mappings()] for t in TABLES}
    db.session.remove()  # release locks before migrating
    return result


def revision():
    value = db.session.scalar(text("SELECT version_num FROM alembic_version"))
    db.session.remove()
    return value


def without_username(data):
    """Drops the columns that upgrades add (children already had hospital_id)."""
    added = {"username", "school_cycle", "guardian_consent_at", "group_id"}
    return {t: [{k: v for k, v in r.items()
                 if k not in added and (t, k) != ("teacher_profiles", "hospital_id")} for r in rs]
            for t, rs in data.items()}


TEACHING = ("teaching_cycle", "teacher_category", "teaching_subject_id")


def without_teaching(data):
    """Drops the teaching columns, checking that the upgrade left them empty."""
    for row in data["teacher_profiles"]:
        assert all(row.get(column) is None for column in TEACHING)
    return {**data, "teacher_profiles": [
        {k: v for k, v in row.items() if k not in TEACHING} for row in data["teacher_profiles"]]}


def test_upgrade_preserves_everything(old_app):
    before = rows()
    upgrade(directory=MIGRATIONS)
    after = rows()
    assert revision() == NEW
    assert without_username(without_teaching(after)) == before
    assert [u["username"] for u in after["users"]] == [None, None, None, None, "child5", "child6"]
    if db.engine.dialect.name == "sqlite":
        assert db.session.execute(text("PRAGMA foreign_key_check")).all() == []
        assert db.session.scalar(text("PRAGMA foreign_keys")) == 1
        db.session.remove()

    client = old_app.test_client()

    def login(**body):
        return client.post("/api/v1/auth/login", json={**body, "password": PASSWORD}).status_code

    assert login(email="u1@example.test") == 200  # admins keep working
    assert login(username="child5") == 200  # old password hash still valid
    assert login(email="u5@example.test") == 401
    assert login(username="child6") == 401  # still inactive


def test_foreign_keys_still_enforced_after_upgrade(old_app):
    upgrade(directory=MIGRATIONS)
    for statement in ["DELETE FROM hospitals", "DELETE FROM users WHERE id = 5"]:
        with pytest.raises(IntegrityError):
            db.session.execute(text(statement))
        db.session.rollback()


def test_failed_upgrade_changes_nothing(old_app, monkeypatch):
    before = rows()

    def explode(*args, **kwargs):
        raise RuntimeError("injected failure")

    # Fails after the column was added and the children were renamed.
    monkeypatch.setattr(op, "batch_alter_table", explode)
    with pytest.raises(SystemExit):
        upgrade(directory=MIGRATIONS)
    assert rows() == before and revision() == OLD
    assert "username" not in [c["name"] for c in inspect(db.engine).get_columns("users")]


def test_downgrade_and_upgrade_again(old_app):
    before = rows()
    upgrade(directory=MIGRATIONS)
    downgrade(directory=MIGRATIONS, revision=OLD)
    assert rows() == before
    upgrade(directory=MIGRATIONS)
    db.session.execute(text("UPDATE users SET email = NULL WHERE id = 5"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=OLD)
    assert revision() == NEW


def test_safe_upgrade_from_the_previous_release(old_app):
    if db.engine.dialect.name != "sqlite":
        pytest.skip("SQLite only")
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.PREVIOUS)
    before = rows()
    path = safe_upgrade.Path(db.engine.url.database)
    db.engine.dispose()

    safe_upgrade.run(path, apply=True)
    assert safe_upgrade.revision(path) == NEW
    assert without_username(without_teaching(rows())) == without_username(before)
    assert safe_upgrade.snapshot(path)["platform_settings"] == []


def test_safe_upgrade_script(old_app, capsys):
    if db.engine.dialect.name != "sqlite":
        pytest.skip("SQLite only")
    path = safe_upgrade.Path(db.engine.url.database)
    db.engine.dispose()
    original = path.read_bytes()

    safe_upgrade.run(path, apply=False)
    assert path.read_bytes() == original
    safe_upgrade.run(path, apply=True)
    assert safe_upgrade.revision(path) == NEW
    backup = sorted((path.parent / "backups").glob("*.db"))[-1]
    assert safe_upgrade.revision(backup) == OLD
    safe_upgrade.verify(backup, path)
    assert "child user id 5 -> username child5" in capsys.readouterr().out


def test_downgrade_refuses_to_lose_cycle_or_consent(old_app):
    upgrade(directory=MIGRATIONS)
    db.session.execute(text("UPDATE child_profiles SET school_cycle = 'CEM' WHERE id = 1"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.SETTINGS)
    assert revision() == NEW
    assert db.session.scalar(text("SELECT school_cycle FROM child_profiles WHERE id = 1")) == "CEM"
    db.session.execute(text("UPDATE child_profiles SET school_cycle = 'PRIMAIRE'"))
    db.session.commit()
    db.session.remove()


def test_teacher_upgrade_assigns_nobody_and_downgrade_keeps_assignments(old_app):
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.CONSENT)
    before = rows()
    upgrade(directory=MIGRATIONS)
    assert [t["hospital_id"] for t in rows()["teacher_profiles"]] == [None]
    downgrade(directory=MIGRATIONS, revision=safe_upgrade.CONSENT)
    assert rows() == before

    upgrade(directory=MIGRATIONS)
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = 1"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.CONSENT)
    assert revision() == NEW
    assert rows()["teacher_profiles"][0]["hospital_id"] == 1
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = NULL"))
    db.session.commit()
    db.session.remove()


def test_safe_upgrade_from_phase_4(old_app, capsys):
    if db.engine.dialect.name != "sqlite":
        pytest.skip("SQLite only")
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.CONSENT)
    before = rows()
    path = safe_upgrade.Path(db.engine.url.database)
    db.engine.dispose()

    safe_upgrade.run(path, apply=True)
    assert safe_upgrade.revision(path) == NEW
    assert without_username(without_teaching(rows())) == without_username(before)
    assert "1 teacher(s) without a hospital" in capsys.readouterr().out


def test_groups_upgrade_assigns_nobody_and_downgrade_keeps_groups(old_app):
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.HOSPITAL_TEACHERS)
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = 1"))
    db.session.commit()
    before = rows()
    upgrade(directory=MIGRATIONS)
    assert [c["group_id"] for c in rows()["child_profiles"]] == [None, None]
    downgrade(directory=MIGRATIONS, revision=safe_upgrade.HOSPITAL_TEACHERS)
    assert rows() == before

    upgrade(directory=MIGRATIONS)
    db.session.execute(text(
        "INSERT INTO study_groups (id, hospital_id, teacher_id, name, name_key, "
        "school_cycle, school_grade) VALUES (1, 1, 1, 'G', 'g', 'PRIMAIRE', 2)"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.HOSPITAL_TEACHERS)
    assert revision() == NEW
    db.session.execute(text("DELETE FROM study_groups"))
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = NULL"))
    db.session.commit()
    db.session.remove()


def test_safe_upgrade_from_phase_5_2(old_app):
    if db.engine.dialect.name != "sqlite":
        pytest.skip("SQLite only")
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.HOSPITAL_TEACHERS)
    before = rows()
    path = safe_upgrade.Path(db.engine.url.database)
    db.engine.dispose()

    safe_upgrade.run(path, apply=True)
    assert safe_upgrade.revision(path) == NEW
    after = rows()
    assert without_username(without_teaching(after)) == without_username(before)
    assert [c["group_id"] for c in after["child_profiles"]] == [None, None]
    assert safe_upgrade.snapshot(path)["study_groups"] == []


def test_subjects_upgrade_keeps_data_seeds_nothing_and_downgrade_keeps_subjects(old_app):
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.GROUPS)
    before = rows()
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    assert rows() == before
    assert db.session.scalar(text("SELECT count(*) FROM subjects")) == 0
    assert db.session.scalar(text("SELECT count(*) FROM subject_levels")) == 0
    db.session.commit()
    db.session.remove()
    downgrade(directory=MIGRATIONS, revision=safe_upgrade.GROUPS)
    assert rows() == before

    upgrade(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    db.session.execute(text("INSERT INTO subjects (id, name, name_key) VALUES (1, 'S', 's')"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.GROUPS)
    assert revision() == safe_upgrade.SUBJECTS
    db.session.execute(text("DELETE FROM subject_levels"))
    db.session.execute(text("DELETE FROM subjects"))
    db.session.commit()
    db.session.remove()


def test_safe_upgrade_from_phase_5_3(old_app):
    if db.engine.dialect.name != "sqlite":
        pytest.skip("SQLite only")
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.GROUPS)
    before = rows()
    path = safe_upgrade.Path(db.engine.url.database)
    db.engine.dispose()

    safe_upgrade.run(path, apply=True)
    assert safe_upgrade.revision(path) == NEW
    assert without_teaching(rows()) == before
    assert_only_french(path)


def assert_only_french(path):
    after = safe_upgrade.snapshot(path)
    assert [s["name"] for s in after["subjects"]] == ["French"]
    assert {(x["school_cycle"], x["school_grade"])
            for x in after["subject_levels"]} == safe_upgrade.FRENCH_LEVELS


def test_french_upgrade_of_a_populated_database(old_app):
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    db.session.execute(text("INSERT INTO subjects (id, name, name_key) VALUES (50, 'S', 's')"))
    db.session.execute(text("INSERT INTO subject_levels VALUES (50, 'CEM', 1)"))
    db.session.commit()
    before = rows()
    db.session.commit()
    path = db.engine.url.database
    db.session.remove()

    if db.engine.dialect.name == "sqlite":  # through the upgrade script
        db.engine.dispose()
        safe_upgrade.run(safe_upgrade.Path(path), apply=True)
    else:
        upgrade(directory=MIGRATIONS)
    assert revision() == NEW
    assert without_teaching(rows()) == before
    assert db.session.execute(text(
        "SELECT name FROM subjects ORDER BY name")).scalars().all() == ["French", "S"]
    assert db.session.execute(text(
        "SELECT school_cycle, school_grade FROM subject_levels WHERE subject_id = 50"
    )).all() == [("CEM", 1)]
    db.session.execute(text("DELETE FROM subject_levels"))
    db.session.execute(text("DELETE FROM subjects"))
    db.session.commit()
    db.session.remove()


def test_safe_upgrade_accepts_completing_an_existing_french(old_app):
    if db.engine.dialect.name != "sqlite":
        pytest.skip("SQLite only")
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.SUBJECTS)
    db.session.execute(text(
        "INSERT INTO subjects (id, name, name_key, description, updated_at) "
        "VALUES (7, 'Français', 'francais', 'Mienne', '2020-01-01 00:00:00')"))
    db.session.execute(text("INSERT INTO subject_levels VALUES (7, 'PRIMAIRE', 1)"))
    db.session.commit()
    path = safe_upgrade.Path(db.engine.url.database)
    db.session.remove()
    db.engine.dispose()

    safe_upgrade.run(path, apply=True)
    after = safe_upgrade.snapshot(path)
    assert [(s["id"], s["name"], s["description"]) for s in after["subjects"]] == [
        (7, "Français", "Mienne")]
    assert {(x["school_cycle"], x["school_grade"]) for x in after["subject_levels"]} == (
        safe_upgrade.FRENCH_LEVELS | {("PRIMAIRE", 1)})
    db.session.execute(text("DELETE FROM subject_levels"))
    db.session.execute(text("DELETE FROM subjects"))
    db.session.commit()
    db.session.remove()


def test_assignments_upgrade_keeps_edited_french_and_downgrade_keeps_assignments(old_app):
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.FRENCH)
    # The administrator has changed French since it was created.
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = 1"))
    db.session.execute(text("DELETE FROM subject_levels WHERE school_cycle = 'LYCEE'"))
    db.session.execute(text("UPDATE subjects SET name = 'Langue', name_key = 'langue'"))
    db.session.commit()
    before = rows()
    path = db.engine.url.database
    db.session.remove()
    if db.engine.dialect.name == "sqlite":
        db.engine.dispose()
        safe_upgrade.run(safe_upgrade.Path(path), apply=True)
    else:
        upgrade(directory=MIGRATIONS)
    assert revision() == NEW
    assert without_teaching(rows()) == before
    assert db.session.scalar(text("SELECT name FROM subjects")) == "Langue"
    assert db.session.scalar(text("SELECT count(*) FROM subject_levels")) == 7
    assert db.session.scalar(text("SELECT count(*) FROM teacher_subject_assignments")) == 0
    db.session.execute(text(
        "INSERT INTO teacher_subject_assignments (teacher_id, subject_id, school_cycle, "
        "school_grade) SELECT 1, id, 'CEM', 1 FROM subjects"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.FRENCH)
    assert revision() == NEW
    for table in ("teacher_subject_assignments", "subject_levels", "subjects"):
        db.session.execute(text(f"DELETE FROM {table}"))
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = NULL"))
    db.session.commit()
    db.session.remove()


def test_upgrade_to_lessons_leaves_an_edited_french_alone(old_app):
    """The release before lessons: the administrator may have changed French since."""
    upgrade(directory=MIGRATIONS, revision=safe_upgrade.ASSIGNMENTS)
    db.session.execute(text("UPDATE subjects SET name = 'Langue', name_key = 'langue'"))
    db.session.execute(text("DELETE FROM subject_levels WHERE school_cycle = 'LYCEE'"))
    db.session.commit()
    before, path = rows(), db.engine.url.database
    db.session.remove()
    if db.engine.dialect.name == "sqlite":
        db.engine.dispose()
        safe_upgrade.run(safe_upgrade.Path(path), apply=True)
    else:
        upgrade(directory=MIGRATIONS)
    assert revision() == NEW
    assert without_teaching(rows()) == before
    assert db.session.scalar(text("SELECT name FROM subjects")) == "Langue"
    assert db.session.scalar(text("SELECT count(*) FROM subject_levels")) == 7
    assert db.session.scalar(text("SELECT count(*) FROM lessons")) == 0
    db.session.execute(text(
        "INSERT INTO lessons (teacher_id, subject_id, school_cycle, school_grade, title) "
        "SELECT 1, id, 'CEM', 1, 'x' FROM subjects"))
    db.session.commit()
    db.session.remove()
    with pytest.raises(SystemExit):
        downgrade(directory=MIGRATIONS, revision=safe_upgrade.ASSIGNMENTS)
    assert revision() == NEW
    for table in ("lessons", "subject_levels", "subjects"):
        db.session.execute(text(f"DELETE FROM {table}"))
    db.session.execute(text("UPDATE teacher_profiles SET hospital_id = NULL"))
    db.session.commit()
    db.session.remove()
