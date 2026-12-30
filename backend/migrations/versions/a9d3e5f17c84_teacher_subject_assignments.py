"""teacher subject assignments

Only creates one new, empty table; existing tables and rows are not touched.

Revision ID: a9d3e5f17c84
Revises: c4e9b7a15d32
"""
import sqlalchemy as sa
from alembic import op

revision = "a9d3e5f17c84"
down_revision = "c4e9b7a15d32"
branch_labels = None
depends_on = None

TABLE = "teacher_subject_assignments"
LEVEL_CHECK = ("(school_cycle = 'PRIMAIRE' AND school_grade BETWEEN 1 AND 5) OR "
               "(school_cycle = 'CEM' AND school_grade BETWEEN 1 AND 4) OR "
               "(school_cycle = 'LYCEE' AND school_grade BETWEEN 1 AND 3)")


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("school_cycle", sa.String(10), nullable=False),
        sa.Column("school_grade", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_teacher_subject_assignments")),
        sa.ForeignKeyConstraint(
            ["teacher_id"], ["teacher_profiles.id"],
            name=op.f("fk_teacher_subject_assignments_teacher_id_teacher_profiles")),
        sa.ForeignKeyConstraint(
            ["subject_id"], ["subjects.id"],
            name=op.f("fk_teacher_subject_assignments_subject_id_subjects")),
        # Also serves as the index for lookups by teacher.
        sa.UniqueConstraint("teacher_id", "subject_id", "school_cycle", "school_grade",
                            name="uq_teacher_subject_assignments_target"),
        sa.CheckConstraint(LEVEL_CHECK,
                           name=op.f("ck_teacher_subject_assignments_school_grade")),
    )
    op.create_index(op.f("ix_teacher_subject_assignments_subject_id"), TABLE, ["subject_id"])


def downgrade():
    # The old schema cannot hold assignments: refuse rather than lose them.
    lost = op.get_bind().scalar(sa.text(f"SELECT count(*) FROM {TABLE}"))
    if lost:
        raise RuntimeError(f"Cannot downgrade: {lost} subject assignment(s) would be lost")
    op.drop_table(TABLE)
