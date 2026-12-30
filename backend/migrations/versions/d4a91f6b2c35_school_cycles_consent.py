"""school cycles and parental consent

Adds the school cycle (existing children are in primary school) and the date the
hospital confirmed parental consent (empty for existing children). No row is
deleted and no existing value changes.

Revision ID: d4a91f6b2c35
Revises: b1e7d4a9c2f6
Create Date: 2026-12-29

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "d4a91f6b2c35"
down_revision = "b1e7d4a9c2f6"
branch_labels = None
depends_on = None

LEVELS = ("(school_cycle = 'PRIMAIRE' AND school_grade BETWEEN 1 AND 5) OR "
          "(school_cycle = 'CEM' AND school_grade BETWEEN 1 AND 4) OR "
          "(school_cycle = 'LYCEE' AND school_grade BETWEEN 1 AND 3)")


def upgrade():
    with op.batch_alter_table("child_profiles") as batch_op:
        batch_op.add_column(sa.Column("school_cycle", sa.String(length=10),
                                      nullable=False, server_default="PRIMAIRE"))
        batch_op.add_column(sa.Column("guardian_consent_at", sa.DateTime(timezone=True)))
        batch_op.drop_constraint(batch_op.f("ck_child_profiles_school_grade"), type_="check")
        batch_op.create_check_constraint(batch_op.f("ck_child_profiles_school_grade"), LEVELS)


def downgrade():
    # The old schema cannot hold these values: refuse rather than lose them.
    lost = op.get_bind().scalar(sa.text(
        "SELECT count(*) FROM child_profiles "
        "WHERE school_cycle <> 'PRIMAIRE' OR guardian_consent_at IS NOT NULL"))
    if lost:
        raise RuntimeError(
            f"Cannot downgrade: {lost} child(ren) have a cycle or consent that would be lost")

    with op.batch_alter_table("child_profiles") as batch_op:
        batch_op.drop_constraint(batch_op.f("ck_child_profiles_school_grade"), type_="check")
        batch_op.create_check_constraint(batch_op.f("ck_child_profiles_school_grade"),
                                         "school_grade BETWEEN 1 AND 5")
        batch_op.drop_column("guardian_consent_at")
        batch_op.drop_column("school_cycle")
