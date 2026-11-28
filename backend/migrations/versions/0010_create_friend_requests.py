"""Create friend requests."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "friend_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "sender_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recipient_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_low",
            sa.Integer(),
            sa.Computed("least(sender_id, recipient_id)", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "user_high",
            sa.Integer(),
            sa.Computed("greatest(sender_id, recipient_id)", persisted=True),
            nullable=False,
        ),
        sa.Column("text", sa.String(500), nullable=True),
        sa.CheckConstraint("sender_id <> recipient_id", name="ck_friend_requests_not_self"),
        sa.UniqueConstraint("user_low", "user_high", name="uq_friend_requests_pair"),
    )
    op.create_index("ix_friend_requests_sender_id", "friend_requests", ["sender_id"])
    op.create_index("ix_friend_requests_recipient_id", "friend_requests", ["recipient_id"])


def downgrade() -> None:
    op.drop_index("ix_friend_requests_recipient_id", table_name="friend_requests")
    op.drop_index("ix_friend_requests_sender_id", table_name="friend_requests")
    op.drop_table("friend_requests")
