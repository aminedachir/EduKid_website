"""child usernames

Children sign in with a username and no longer need an email address.
No row is deleted. Existing child accounts receive the username child<user id>
and keep the email they already had (it can no longer be used to sign in).

Revision ID: 8a4f2c91d7b3
Revises: 36f7c75634d9
Create Date: 2026-12-27

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '8a4f2c91d7b3'
down_revision = '36f7c75634d9'
branch_labels = None
depends_on = None

IDENTITY = ("(role = 'CHILD' AND username IS NOT NULL) OR "
            "(role <> 'CHILD' AND username IS NULL AND email IS NOT NULL)")
USERNAME = "username = lower(username) AND length(username) BETWEEN 3 AND 32"


def upgrade():
    # Plain ADD COLUMN first, so existing children can be named before the
    # constraints that require a name are created.
    op.add_column('users', sa.Column('username', sa.String(length=32), nullable=True))
    op.execute("UPDATE users SET username = 'child' || CAST(id AS VARCHAR(20)) "
               "WHERE role = 'CHILD'")

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.alter_column('email', existing_type=sa.String(length=254), nullable=True)
        batch_op.create_unique_constraint(batch_op.f('uq_users_username'), ['username'])
        batch_op.create_check_constraint(batch_op.f('ck_users_identity'), IDENTITY)
        batch_op.create_check_constraint(batch_op.f('ck_users_username_format'), USERNAME)


def downgrade():
    without_email = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM users WHERE email IS NULL"))
    if without_email:
        raise RuntimeError(
            f"Cannot downgrade: {without_email} account(s) have no email address")

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_users_username_format'), type_='check')
        batch_op.drop_constraint(batch_op.f('ck_users_identity'), type_='check')
        batch_op.drop_constraint(batch_op.f('uq_users_username'), type_='unique')
        batch_op.drop_column('username')
        batch_op.alter_column('email', existing_type=sa.String(length=254), nullable=False)
