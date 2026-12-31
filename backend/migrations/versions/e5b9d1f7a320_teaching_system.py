"""Algerian teaching system: teacher qualification and lesson format

Adds empty columns, then fills teacher qualifications from the older assignments
when they point to exactly one answer. Other teachers stay empty until the
administrator completes them. No row is deleted and no existing value changes.

Revision ID: e5b9d1f7a320
Revises: d2a7f4c91b36
"""
import sqlalchemy as sa
from alembic import op

revision = "e5b9d1f7a320"
down_revision = "d2a7f4c91b36"
branch_labels = None
depends_on = None

# Written out here: a migration must not change when the application code does.
LANGUAGE_KEYS = {
    "FRENCH": ("french", "francais", "langue francaise", "الفرنسية", "اللغة الفرنسية"),
    "ENGLISH": ("english", "anglais", "langue anglaise", "الانجليزية", "اللغة الانجليزية"),
}


def qualification(rows):
    """(cycle, category, subject_id) from (cycle, subject_id, language) rows, or None."""
    cycles = {row[0] for row in rows}
    if len(cycles) != 1:
        return None
    cycle = cycles.pop()
    if cycle == "PRIMAIRE":
        categories = {row[2] or "GENERAL" for row in rows}
        return (cycle, categories.pop(), None) if len(categories) == 1 else None
    subjects = {row[1] for row in rows}
    return (cycle, None, subjects.pop()) if len(subjects) == 1 else None


def upgrade():
    op.add_column("subjects", sa.Column("language", sa.String(10)))
    op.add_column("lessons", sa.Column("content_format", sa.String(10)))
    with op.batch_alter_table("teacher_profiles") as batch_op:
        batch_op.add_column(sa.Column("teaching_cycle", sa.String(10)))
        batch_op.add_column(sa.Column("teacher_category", sa.String(10)))
        batch_op.add_column(sa.Column("teaching_subject_id", sa.Integer()))
        batch_op.create_foreign_key(
            batch_op.f("fk_teacher_profiles_teaching_subject_id_subjects"),
            "subjects", ["teaching_subject_id"], ["id"])

    bind = op.get_bind()
    mark = sa.text("UPDATE subjects SET language = :language WHERE name_key IN :keys"
                   ).bindparams(sa.bindparam("keys", expanding=True))
    for language, keys in LANGUAGE_KEYS.items():
        bind.execute(mark, {"language": language, "keys": list(keys)})

    assigned = {}
    for teacher_id, *row in bind.execute(sa.text(
            "SELECT a.teacher_id, a.school_cycle, a.subject_id, s.language "
            "FROM teacher_subject_assignments a JOIN subjects s ON s.id = a.subject_id")):
        assigned.setdefault(teacher_id, []).append(row)
    for teacher_id, rows in assigned.items():
        found = qualification(rows)
        if found:
            bind.execute(sa.text(
                "UPDATE teacher_profiles SET teaching_cycle = :cycle, "
                "teacher_category = :category, teaching_subject_id = :subject "
                "WHERE id = :id"),
                {"cycle": found[0], "category": found[1], "subject": found[2],
                 "id": teacher_id})


def downgrade():
    # The old schema cannot hold these choices: refuse rather than lose them.
    bind = op.get_bind()
    if (bind.scalar(sa.text("SELECT count(*) FROM teacher_profiles "
                            "WHERE teaching_cycle IS NOT NULL"))
            or bind.scalar(sa.text("SELECT count(*) FROM lessons "
                                   "WHERE content_format IS NOT NULL"))):
        raise RuntimeError("Cannot downgrade: teaching choices or lesson formats would be lost")
    with op.batch_alter_table("teacher_profiles") as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_teacher_profiles_teaching_subject_id_subjects"), type_="foreignkey")
        for column in ("teaching_subject_id", "teacher_category", "teaching_cycle"):
            batch_op.drop_column(column)
    op.drop_column("lessons", "content_format")
    op.drop_column("subjects", "language")
