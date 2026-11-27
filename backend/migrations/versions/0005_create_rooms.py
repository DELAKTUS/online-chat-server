"""Create rooms and room bans."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rooms",
        sa.Column(
            "chat_id", sa.Integer(), sa.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.String(32), nullable=False),
        sa.Column("description", sa.String(200), server_default="", nullable=False),
        sa.Column("visibility", sa.String(8), nullable=False),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.PrimaryKeyConstraint("chat_id"),
        sa.UniqueConstraint("name", name="uq_rooms_name"),
        sa.CheckConstraint("name ~ '^[a-z0-9._-]{3,32}$'", name="ck_rooms_name_format"),
        sa.CheckConstraint("char_length(description) <= 200", name="ck_rooms_description_length"),
        sa.CheckConstraint("visibility IN ('public', 'private')", name="ck_rooms_visibility"),
        sa.ForeignKeyConstraint(
            ["chat_id", "owner_id"],
            ["chat_members.chat_id", "chat_members.user_id"],
            name="fk_rooms_owner_member",
        ),
    )
    op.create_index("ix_rooms_owner_id", "rooms", ["owner_id"])
    op.create_table(
        "room_bans",
        sa.Column(
            "chat_id",
            sa.Integer(),
            sa.ForeignKey("rooms.chat_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "banned_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id", name="pk_room_bans"),
    )
    op.create_index("ix_room_bans_user_id", "room_bans", ["user_id"])
    op.create_index("ix_room_bans_banned_by", "room_bans", ["banned_by"])


def downgrade() -> None:
    op.drop_index("ix_room_bans_banned_by", table_name="room_bans")
    op.drop_index("ix_room_bans_user_id", table_name="room_bans")
    op.drop_table("room_bans")
    op.drop_index("ix_rooms_owner_id", table_name="rooms")
    op.drop_table("rooms")
