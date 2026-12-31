"""Upgrade the local SQLite database without risking it.

    python scripts/safe_upgrade.py            rehearse on a copy; the database is only read
    python scripts/safe_upgrade.py --apply    rehearse, then upgrade the real database

Stop the backend server first. A backup is written to instance/backups/.
"""
import argparse
import secrets
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from flask_migrate import upgrade  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402

MIGRATIONS = str(BACKEND / "migrations")
BEFORE = "36f7c75634d9"  # before child usernames
PREVIOUS = "8a4f2c91d7b3"  # before admin settings
SETTINGS = "b1e7d4a9c2f6"  # before school cycles and parental consent
CONSENT = "d4a91f6b2c35"  # before teachers belong to a hospital
HOSPITAL_TEACHERS = "e7b2c94a1f58"  # before study groups
GROUPS = "a3f8c61d9e24"  # before subjects
SUBJECTS = "f2c6a8d14b97"  # before the French subject
FRENCH = "c4e9b7a15d32"  # before teacher subject assignments
ASSIGNMENTS = "a9d3e5f17c84"  # before lessons
LESSONS = "b7e2c4a91d36"  # before lesson content and resources
LESSON_CONTENT = "c8f3a5d27e19"  # before lesson progress
PROGRESS = "d2a7f4c91b36"  # before the Algerian teaching system
TARGET = "e5b9d1f7a320"
NEW_TABLES = {"platform_settings", "user_preferences", "study_groups",
              "subjects", "subject_levels",
              "teacher_subject_assignments", "lessons", "lesson_resources",
              "lesson_progress"}  # may be added
# The only rows an upgrade may write: the French subject and its levels.
SEEDED_TABLES = {"subjects", "subject_levels"}
FRENCH_KEYS = ("french", "francais")
FRENCH_LEVELS = {(cycle, grade) for cycle, grades in (
    ("PRIMAIRE", (3, 4, 5)), ("CEM", (1, 2, 3, 4)), ("LYCEE", (1, 2, 3))) for grade in grades}


class Failed(Exception):
    pass


def open_readonly(path):
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def copy_database(source, destination):
    """A consistent copy through SQLite's backup API (safe with WAL files)."""
    reader, writer = open_readonly(source), sqlite3.connect(destination)
    try:
        reader.backup(writer)
    finally:
        reader.close()
        writer.close()


def revision(path):
    connection = open_readonly(path)
    try:
        return connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    finally:
        connection.close()


def snapshot(path):
    """Every row of every table, keyed by column name."""
    connection = open_readonly(path)
    connection.row_factory = sqlite3.Row
    try:
        tables = [r[0] for r in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%' AND name <> 'alembic_version'")]
        return {t: [dict(r) for r in connection.execute(f'SELECT * FROM "{t}" ORDER BY rowid')]
                for t in tables}
    finally:
        connection.close()


def verify_french(before, after):
    """Raise unless subjects changed only by gaining French or its missing levels."""
    old = {row["id"]: row for row in before.get("subjects", [])}
    new = {row["id"]: row for row in after["subjects"]}
    keys = {row["name_key"]: row["id"] for row in new.values()}
    french = next((keys[key] for key in FRENCH_KEYS if key in keys), None)

    def levels(data):
        return {(x["subject_id"], x["school_cycle"], x["school_grade"])
                for x in data.get("subject_levels", [])}

    gained = levels(after) - levels(before)
    if french is None or not {(french, *level) for level in FRENCH_LEVELS} <= levels(after):
        raise Failed("French or one of its levels is missing")
    if levels(before) - levels(after) or any(level[0] != french for level in gained):
        raise Failed("The levels of a subject changed")
    if set(new) - set(old) - {french} or set(old) - set(new):
        raise Failed("Subjects other than French were added or removed")
    for subject_id, row in old.items():
        allowed = {"updated_at"} if subject_id == french and gained else set()
        if any(new[subject_id][c] != value for c, value in row.items() if c not in allowed):
            raise Failed("A subject changed")


def verify(before_path, after_path):
    """Raise unless every old value is unchanged and the new rules hold."""
    before, after = snapshot(before_path), snapshot(after_path)
    added = set(after) - set(before)
    if set(before) - set(after) or added - NEW_TABLES or any(after[t] for t in added - SEEDED_TABLES):
        raise Failed(f"Tables differ: {sorted(set(before) ^ set(after))}")
    # French is written only when upgrading from before its migration. Later, the
    # administrator may have renamed it or changed its levels: nothing may change.
    seeding = revision(before_path) not in (
        FRENCH, ASSIGNMENTS, LESSONS, LESSON_CONTENT, PROGRESS)
    if seeding:
        verify_french(before, after)
    for table, rows in before.items():
        if seeding and table in SEEDED_TABLES:
            continue
        if len(rows) != len(after[table]):
            raise Failed(f"{table}: {len(rows)} rows before, {len(after[table])} after")
        for old, new in zip(rows, after[table]):
            if any(new.get(column) != value for column, value in old.items()):
                raise Failed(f"{table}: a row changed")

    for old, new in zip(before.get("teacher_profiles", []), after.get("teacher_profiles", [])):
        if "hospital_id" not in old and new["hospital_id"] is not None:
            raise Failed("A teacher was assigned to a hospital by the upgrade")

    for old, new in zip(before.get("child_profiles", []), after.get("child_profiles", [])):
        if "group_id" not in old and new["group_id"] is not None:
            raise Failed("A child was assigned to a group by the upgrade")

    usernames = [u["username"] for u in after["users"] if u["role"] == "CHILD"]
    if None in usernames or len(set(usernames)) != len(usernames):
        raise Failed("Child usernames are missing or duplicated")
    if any(u["username"] is not None for u in after["users"] if u["role"] != "CHILD"):
        raise Failed("A non-child account received a username")

    connection = open_readonly(after_path)
    try:
        if connection.execute("PRAGMA foreign_key_check").fetchall():
            raise Failed("Broken foreign keys")
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise Failed("SQLite integrity check failed")
    finally:
        connection.close()
    if revision(after_path) != TARGET:
        raise Failed("The database is not at the new revision")
    return before, after


def migrate(app_overrides):
    app = create_app(app_overrides)
    with app.app_context():
        try:
            upgrade(directory=MIGRATIONS, revision=TARGET)
        except SystemExit:  # Flask-Migrate exits on some errors, after logging them
            raise Failed("The migration failed (see the log above). "
                         "Its transaction was rolled back.") from None
        finally:
            db.session.remove()
            db.engine.dispose()


def database_path():
    app = create_app()
    with app.app_context():
        url = make_url(str(db.engine.url))
        db.engine.dispose()
    if url.get_backend_name() != "sqlite":
        raise Failed("This script is for SQLite. For PostgreSQL, back up with pg_dump, "
                     "then run: flask --app wsgi db upgrade")
    return Path(url.database)


def report(before, after):
    for table, rows in sorted(before.items()):
        print(f"  {table}: {len(rows)} row(s) preserved")
    for user in after["users"]:
        if user["role"] == "CHILD":
            print(f"  child user id {user['id']} -> username {user['username']}")
    unassigned = sum(t["hospital_id"] is None for t in after["teacher_profiles"])
    if unassigned:
        print(f"  {unassigned} teacher(s) without a hospital: "
              "assign one in the admin dashboard (Enseignants).")
    incomplete = sum(t["teaching_cycle"] is None for t in after["teacher_profiles"])
    if incomplete:
        print(f"  {incomplete} teacher(s) without a teaching cycle: complete them in "
              "the admin dashboard (Enseignants). Until then they cannot write lessons "
              "and children do not see theirs.")


def run(path, apply):
    if not path.is_file():
        raise Failed(f"No database at {path}")
    current = revision(path)
    if current == TARGET:
        print("Already up to date.")
        return
    accepted = (BEFORE, PREVIOUS, SETTINGS, CONSENT, HOSPITAL_TEACHERS, GROUPS, SUBJECTS,
                FRENCH, ASSIGNMENTS, LESSONS, LESSON_CONTENT, PROGRESS)
    if current not in accepted:
        raise Failed(f"Expected one of the revisions {', '.join(accepted)}, found {current}")

    backups = path.parent / "backups"
    backups.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = backups / f"{path.stem}-{stamp}.db"
    rehearsal = backups / f"{path.stem}-{stamp}-rehearsal.db"
    copy_database(path, backup)
    print(f"Backup: {backup}")

    secret = {"JWT_SECRET_KEY": secrets.token_hex(32)}
    shutil.copyfile(backup, rehearsal)
    migrate({**secret, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{rehearsal}"})
    before, after = verify(backup, rehearsal)
    rehearsal.unlink()
    print("Rehearsal on a copy passed:")
    report(before, after)

    if not apply:
        print("Your database was not modified. Run again with --apply to upgrade it.")
        return

    if snapshot(path) != before:
        raise Failed("The database changed during the rehearsal. Stop the server and retry.")
    migrate({**secret, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}"})
    try:
        verify(backup, path)
    except Failed:
        copy_database(backup, path)
        print("Verification failed: the backup was restored.", file=sys.stderr)
        raise
    print("Database upgraded and verified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="upgrade the real database")
    parser.add_argument("--database", type=Path, help="SQLite file (default: from the app config)")
    options = parser.parse_args()
    try:
        run((options.database or database_path()).resolve(), options.apply)
    except Failed as problem:
        sys.exit(f"STOPPED: {problem}")


if __name__ == "__main__":
    main()
