"""Create the usernames registry."""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "usernames",
        sa.Column("username", sa.String(32), nullable=False),
        sa.PrimaryKeyConstraint("username", name="pk_usernames"),
    )
    op.execute("INSERT INTO usernames (username) SELECT username FROM users")
    op.create_foreign_key("fk_users_username", "users", "usernames", ["username"], ["username"])


def downgrade() -> None:
    op.drop_constraint("fk_users_username", "users", type_="foreignkey")
    op.drop_table("usernames")
