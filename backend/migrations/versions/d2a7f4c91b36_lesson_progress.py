"""lesson progress

Adds one new table; no existing table or value changes.

Revision ID: d2a7f4c91b36
Revises: c8f3a5d27e19
"""
import sqlalchemy as sa
from alembic import op

revision = "d2a7f4c91b36"
down_revision = "c8f3a5d27e19"
branch_labels = None
depends_on = None

TABLE = "lesson_progress"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("child_id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(11), nullable=False),
        sa.Column("first_opened_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lesson_progress")),
        sa.UniqueConstraint("child_id", "lesson_id",
                            name=op.f("uq_lesson_progress_child_id_lesson_id")),
        sa.ForeignKeyConstraint(["child_id"], ["child_profiles.id"],
                                name=op.f("fk_lesson_progress_child_id_child_profiles")),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"],
                                name=op.f("fk_lesson_progress_lesson_id_lessons")),
        sa.CheckConstraint(
            "(status = 'IN_PROGRESS' AND completed_at IS NULL) OR "
            "(status = 'COMPLETED' AND completed_at IS NOT NULL)",
            name=op.f("ck_lesson_progress_state")),
    )


def downgrade():
    # The old schema cannot hold progress: refuse rather than lose it.
    if op.get_bind().scalar(sa.text(f"SELECT count(*) FROM {TABLE}")):
        raise RuntimeError("Cannot downgrade: children's lesson progress would be lost")
    op.drop_table(TABLE)
