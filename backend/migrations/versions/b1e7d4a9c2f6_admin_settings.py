"""admin settings: platform information and display preferences

Only creates two new tables; existing tables and rows are not touched.

Revision ID: b1e7d4a9c2f6
Revises: 8a4f2c91d7b3
"""
import sqlalchemy as sa
from alembic import op

revision = "b1e7d4a9c2f6"
down_revision = "8a4f2c91d7b3"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "platform_settings",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("platform_name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500)),
        sa.Column("contact_email", sa.String(length=254)),
        sa.Column("contact_phone", sa.String(length=30)),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_platform_settings_single_row")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_platform_settings")),
    )
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("reduce_motion", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE",
                                name=op.f("fk_user_preferences_user_id_users")),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_preferences")),
    )


def downgrade():
    op.drop_table("user_preferences")
    op.drop_table("platform_settings")
