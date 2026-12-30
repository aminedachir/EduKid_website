"""teachers belong to a hospital

Adds teacher_profiles.hospital_id. It stays empty for existing teachers: the
administrator chooses their hospital. No row is deleted and no value changes.

Revision ID: e7b2c94a1f58
Revises: d4a91f6b2c35
Create Date: 2026-12-29

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "e7b2c94a1f58"
down_revision = "d4a91f6b2c35"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("teacher_profiles") as batch_op:
        batch_op.add_column(sa.Column("hospital_id", sa.Integer()))
        batch_op.create_foreign_key(batch_op.f("fk_teacher_profiles_hospital_id_hospitals"),
                                    "hospitals", ["hospital_id"], ["id"])
        batch_op.create_index(batch_op.f("ix_teacher_profiles_hospital_id"), ["hospital_id"])


def downgrade():
    # The old schema cannot hold assignments: refuse rather than lose them.
    lost = op.get_bind().scalar(sa.text(
        "SELECT count(*) FROM teacher_profiles WHERE hospital_id IS NOT NULL"))
    if lost:
        raise RuntimeError(
            f"Cannot downgrade: {lost} teacher(s) have a hospital that would be lost")

    with op.batch_alter_table("teacher_profiles") as batch_op:
        batch_op.drop_index(batch_op.f("ix_teacher_profiles_hospital_id"))
        batch_op.drop_constraint(batch_op.f("fk_teacher_profiles_hospital_id_hospitals"),
                                 type_="foreignkey")
        batch_op.drop_column("hospital_id")
