"""Pin the room owner's membership row to admin."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "rooms", sa.Column("owner_role", sa.String(8), server_default="admin", nullable=False)
    )
    op.create_check_constraint("ck_rooms_owner_role_admin", "rooms", "owner_role = 'admin'")
    op.create_unique_constraint(
        "uq_chat_members_chat_user_role", "chat_members", ["chat_id", "user_id", "role"]
    )
    op.drop_constraint("fk_rooms_owner_member", "rooms", type_="foreignkey")
    op.create_foreign_key(
        "fk_rooms_owner_admin",
        "rooms",
        "chat_members",
        ["chat_id", "owner_id", "owner_role"],
        ["chat_id", "user_id", "role"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_rooms_owner_admin", "rooms", type_="foreignkey")
    op.create_foreign_key(
        "fk_rooms_owner_member",
        "rooms",
        "chat_members",
        ["chat_id", "owner_id"],
        ["chat_id", "user_id"],
    )
    op.drop_constraint("uq_chat_members_chat_user_role", "chat_members", type_="unique")
    op.drop_constraint("ck_rooms_owner_role_admin", "rooms", type_="check")
    op.drop_column("rooms", "owner_role")
