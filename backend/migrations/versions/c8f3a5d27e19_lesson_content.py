"""lesson content and resources

Adds one nullable column to lessons and one new table; no existing value changes.

Revision ID: c8f3a5d27e19
Revises: b7e2c4a91d36
"""
import sqlalchemy as sa
from alembic import op

revision = "c8f3a5d27e19"
down_revision = "b7e2c4a91d36"
branch_labels = None
depends_on = None

TABLE = "lesson_resources"


def upgrade():
    op.add_column("lessons", sa.Column("content", sa.JSON(), nullable=True))
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("url", sa.String(2000)),
        sa.Column("mime_type", sa.String(50)),
        sa.Column("size", sa.Integer()),
        sa.Column("data", sa.LargeBinary()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lesson_resources")),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"],
                                name=op.f("fk_lesson_resources_lesson_id_lessons")),
        sa.CheckConstraint(
            "(kind IN ('pdf','image') AND url IS NULL AND data IS NOT NULL "
            "AND mime_type IS NOT NULL AND size IS NOT NULL) OR "
            "(kind IN ('video','link') AND url IS NOT NULL AND data IS NULL "
            "AND mime_type IS NULL AND size IS NULL)",
            name=op.f("ck_lesson_resources_source")),
    )
    op.create_index(op.f("ix_lesson_resources_lesson_id"), TABLE, ["lesson_id"])


def downgrade():
    # The old schema cannot hold content or resources: refuse rather than lose them.
    bind = op.get_bind()
    lost = (bind.scalar(sa.text(f"SELECT count(*) FROM {TABLE}"))
            + bind.scalar(sa.text("SELECT count(*) FROM lessons WHERE content IS NOT NULL")))
    if lost:
        raise RuntimeError(f"Cannot downgrade: {lost} lesson content item(s) would be lost")
    op.drop_table(TABLE)
    op.drop_column("lessons", "content")
