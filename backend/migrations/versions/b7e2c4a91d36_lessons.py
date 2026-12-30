"""lessons

Only creates one new, empty table; existing tables and rows are not touched.

Revision ID: b7e2c4a91d36
Revises: a9d3e5f17c84
"""
import sqlalchemy as sa
from alembic import op

revision = "b7e2c4a91d36"
down_revision = "a9d3e5f17c84"
branch_labels = None
depends_on = None

TABLE = "lessons"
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
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("description", sa.String(2000)),
        sa.Column("status", sa.String(10), nullable=False, server_default="draft"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lessons")),
        sa.ForeignKeyConstraint(["teacher_id"], ["teacher_profiles.id"],
                                name=op.f("fk_lessons_teacher_id_teacher_profiles")),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"],
                                name=op.f("fk_lessons_subject_id_subjects")),
        sa.CheckConstraint(LEVEL_CHECK, name=op.f("ck_lessons_school_grade")),
        sa.CheckConstraint("status IN ('draft','published','archived')",
                           name=op.f("ck_lessons_status")),
        sa.CheckConstraint("display_order >= 0", name=op.f("ck_lessons_display_order")),
    )
    op.create_index("ix_lessons_teacher_target", TABLE,
                    ["teacher_id", "subject_id", "school_cycle", "school_grade"])
    op.create_index(op.f("ix_lessons_subject_id"), TABLE, ["subject_id"])


def downgrade():
    # The old schema cannot hold lessons: refuse rather than lose them.
    lost = op.get_bind().scalar(sa.text(f"SELECT count(*) FROM {TABLE}"))
    if lost:
        raise RuntimeError(f"Cannot downgrade: {lost} lesson(s) would be lost")
    op.drop_table(TABLE)
