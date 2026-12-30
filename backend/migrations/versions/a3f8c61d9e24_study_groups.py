"""study groups

Adds study_groups and child_profiles.group_id. Existing children stay
unassigned. No row is deleted and no value changes.

Revision ID: a3f8c61d9e24
Revises: e7b2c94a1f58
Create Date: 2026-12-29

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a3f8c61d9e24"
down_revision = "e7b2c94a1f58"
branch_labels = None
depends_on = None

LEVEL_CHECK = ("(school_cycle = 'PRIMAIRE' AND school_grade BETWEEN 1 AND 5) OR "
               "(school_cycle = 'CEM' AND school_grade BETWEEN 1 AND 4) OR "
               "(school_cycle = 'LYCEE' AND school_grade BETWEEN 1 AND 3)")


def upgrade():
    with op.batch_alter_table("teacher_profiles") as batch_op:
        batch_op.create_unique_constraint(
            batch_op.f("uq_teacher_profiles_id_hospital_id"), ["id", "hospital_id"])

    op.create_table(
        "study_groups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hospital_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("school_cycle", sa.String(10), nullable=False),
        sa.Column("school_grade", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_study_groups")),
        sa.UniqueConstraint("hospital_id", "name_key",
                            name=op.f("uq_study_groups_hospital_id_name_key")),
        sa.UniqueConstraint("id", "hospital_id", "school_cycle", "school_grade",
                            name=op.f("uq_study_groups_id_hospital_id_school_cycle_school_grade")),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"],
                                name=op.f("fk_study_groups_hospital_id_hospitals")),
        sa.ForeignKeyConstraint(
            ["teacher_id", "hospital_id"],
            ["teacher_profiles.id", "teacher_profiles.hospital_id"],
            name=op.f("fk_study_groups_teacher_id_teacher_profiles")),
        sa.CheckConstraint(LEVEL_CHECK, name=op.f("ck_study_groups_school_grade")),
    )
    op.create_index(op.f("ix_study_groups_teacher_id"), "study_groups", ["teacher_id"])

    with op.batch_alter_table("child_profiles") as batch_op:
        batch_op.add_column(sa.Column("group_id", sa.Integer()))
        batch_op.create_foreign_key(
            batch_op.f("fk_child_profiles_group_id_study_groups"), "study_groups",
            ["group_id", "hospital_id", "school_cycle", "school_grade"],
            ["id", "hospital_id", "school_cycle", "school_grade"])
        batch_op.create_index(batch_op.f("ix_child_profiles_group_id"), ["group_id"])


def downgrade():
    # The old schema cannot hold groups: refuse rather than lose them.
    lost = op.get_bind().scalar(sa.text("SELECT count(*) FROM study_groups"))
    if lost:
        raise RuntimeError(f"Cannot downgrade: {lost} group(s) would be lost")

    with op.batch_alter_table("child_profiles") as batch_op:
        batch_op.drop_index(batch_op.f("ix_child_profiles_group_id"))
        batch_op.drop_constraint(batch_op.f("fk_child_profiles_group_id_study_groups"),
                                 type_="foreignkey")
        batch_op.drop_column("group_id")
    op.drop_index(op.f("ix_study_groups_teacher_id"), table_name="study_groups")
    op.drop_table("study_groups")
    with op.batch_alter_table("teacher_profiles") as batch_op:
        batch_op.drop_constraint(batch_op.f("uq_teacher_profiles_id_hospital_id"),
                                 type_="unique")
