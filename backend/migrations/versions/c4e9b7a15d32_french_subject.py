"""configure the first subject: French

Data only, no schema change. Creates French with its school levels, or, if a
subject named French (or Français) exists, adds only the levels it is missing:
its name, description, status and other levels are left as they are. Running it
again changes nothing.

It runs once per database, so whatever the administrator changes afterwards
(name, levels, status) is never put back by a later start or upgrade.

Revision ID: c4e9b7a15d32
Revises: f2c6a8d14b97
"""
import sqlalchemy as sa
from alembic import op

revision = "c4e9b7a15d32"
down_revision = "f2c6a8d14b97"
branch_labels = None
depends_on = None

# Written out here: a migration must not change when the application code does.
NAME, KEY = "French", "french"
EXISTING_KEYS = (KEY, "francais")  # normalized names, in order of preference
LEVELS = ([("PRIMAIRE", grade) for grade in (3, 4, 5)]
          + [("CEM", grade) for grade in (1, 2, 3, 4)]
          + [("LYCEE", grade) for grade in (1, 2, 3)])


def find(bind, key):
    return bind.scalar(sa.text("SELECT id FROM subjects WHERE name_key = :key"), {"key": key})


def levels_of(bind, subject_id):
    return {tuple(row) for row in bind.execute(sa.text(
        "SELECT school_cycle, school_grade FROM subject_levels WHERE subject_id = :id"),
        {"id": subject_id})}


def upgrade():
    bind = op.get_bind()
    subject_id = next(filter(None, (find(bind, key) for key in EXISTING_KEYS)), None)
    created = subject_id is None
    if created:
        # created_at and updated_at take the same server default.
        bind.execute(sa.text("INSERT INTO subjects (name, name_key) VALUES (:name, :key)"),
                     {"name": NAME, "key": KEY})
        subject_id = find(bind, KEY)

    present = levels_of(bind, subject_id)
    missing = [level for level in LEVELS if level not in present]
    for cycle, grade in missing:
        bind.execute(sa.text(
            "INSERT INTO subject_levels (subject_id, school_cycle, school_grade) "
            "VALUES (:id, :cycle, :grade)"), {"id": subject_id, "cycle": cycle, "grade": grade})
    if missing and not created:
        bind.execute(sa.text("UPDATE subjects SET updated_at = CURRENT_TIMESTAMP WHERE id = :id"),
                     {"id": subject_id})


def downgrade():
    """Remove French only if it is exactly as this migration created it.

    An edited French subject stays, and the previous migration's downgrade then
    refuses to drop the tables, so nothing the administrator did can be lost.
    """
    bind = op.get_bind()
    subject_id = bind.scalar(sa.text(
        "SELECT id FROM subjects WHERE name = :name AND name_key = :key "
        "AND description IS NULL AND is_active AND updated_at = created_at"),
        {"name": NAME, "key": KEY})
    if subject_id is None or levels_of(bind, subject_id) != set(LEVELS):
        return
    for table, column in (("subject_levels", "subject_id"), ("subjects", "id")):
        bind.execute(sa.text(f"DELETE FROM {table} WHERE {column} = :id"), {"id": subject_id})
