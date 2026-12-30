"""school subjects and their levels

Only creates two new, empty tables; existing tables and rows are not touched.

Revision ID: f2c6a8d14b97
Revises: a3f8c61d9e24
"""
import sqlalchemy as sa
from alembic import op

revision = "f2c6a8d14b97"
down_revision = "a3f8c61d9e24"
branch_labels = None
depends_on = None

LEVEL_CHECK = ("(school_cycle = 'PRIMAIRE' AND school_grade BETWEEN 1 AND 5) OR "
               "(school_cycle = 'CEM' AND school_grade BETWEEN 1 AND 4) OR "
               "(school_cycle = 'LYCEE' AND school_grade BETWEEN 1 AND 3)")


def upgrade():
    op.create_table(
        "subjects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("description", sa.String(500)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subjects")),
        sa.UniqueConstraint("name_key", name=op.f("uq_subjects_name_key")),
    )
    op.create_table(
        "subject_levels",
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("school_cycle", sa.String(10), nullable=False),
        sa.Column("school_grade", sa.Integer(), autoincrement=False, nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"],
                                name=op.f("fk_subject_levels_subject_id_subjects")),
        sa.PrimaryKeyConstraint("subject_id", "school_cycle", "school_grade",
                                name=op.f("pk_subject_levels")),
        sa.CheckConstraint(LEVEL_CHECK, name=op.f("ck_subject_levels_school_grade")),
    )


def downgrade():
    # The old schema cannot hold subjects: refuse rather than lose them.
    lost = op.get_bind().scalar(sa.text("SELECT count(*) FROM subjects"))
    if lost:
        raise RuntimeError(f"Cannot downgrade: {lost} subject(s) would be lost")

    op.drop_table("subject_levels")
    op.drop_table("subjects")
