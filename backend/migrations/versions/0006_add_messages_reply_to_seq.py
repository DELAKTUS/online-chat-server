"""Add reply_to_seq to messages."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("reply_to_seq", sa.BigInteger(), nullable=True))
    op.create_check_constraint(
        "ck_messages_reply_to_seq",
        "messages",
        "reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_messages_reply_to_seq", "messages", type_="check")
    op.drop_column("messages", "reply_to_seq")
