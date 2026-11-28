"""Create room invitations."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "room_invitations",
        sa.Column(
            "chat_id",
            sa.Integer(),
            sa.ForeignKey("rooms.chat_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "invitee_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "inviter_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("chat_id", "invitee_id", name="pk_room_invitations"),
    )
    op.create_index("ix_room_invitations_invitee_id", "room_invitations", ["invitee_id"])
    op.create_index("ix_room_invitations_inviter_id", "room_invitations", ["inviter_id"])


def downgrade() -> None:
    op.drop_index("ix_room_invitations_inviter_id", table_name="room_invitations")
    op.drop_index("ix_room_invitations_invitee_id", table_name="room_invitations")
    op.drop_table("room_invitations")
