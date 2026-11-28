"""Create friendships, user bans and dialog pairs."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "friendships",
        sa.Column(
            "user_low", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "user_high", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.PrimaryKeyConstraint("user_low", "user_high", name="pk_friendships"),
        sa.CheckConstraint("user_low < user_high", name="ck_friendships_order"),
    )
    op.create_index("ix_friendships_user_high", "friendships", ["user_high"])
    op.create_table(
        "user_bans",
        sa.Column(
            "banner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "banned_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("banner_id", "banned_id", name="pk_user_bans"),
        sa.CheckConstraint("banner_id <> banned_id", name="ck_user_bans_not_self"),
    )
    op.create_index("ix_user_bans_banned_id", "user_bans", ["banned_id"])
    op.create_table(
        "dm_pairs",
        sa.Column(
            "user_low", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "user_high", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "chat_id", sa.Integer(), sa.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
        ),
        sa.PrimaryKeyConstraint("user_low", "user_high", name="pk_dm_pairs"),
        sa.UniqueConstraint("chat_id", name="uq_dm_pairs_chat_id"),
        sa.CheckConstraint("user_low < user_high", name="ck_dm_pairs_order"),
    )
    op.create_index("ix_dm_pairs_user_high", "dm_pairs", ["user_high"])


def downgrade() -> None:
    op.drop_index("ix_dm_pairs_user_high", table_name="dm_pairs")
    op.drop_table("dm_pairs")
    op.drop_index("ix_user_bans_banned_id", table_name="user_bans")
    op.drop_table("user_bans")
    op.drop_index("ix_friendships_user_high", table_name="friendships")
    op.drop_table("friendships")
